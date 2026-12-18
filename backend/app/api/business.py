"""Customers, products, transactions, dashboard, reports."""
from datetime import date, timedelta
from decimal import Decimal
from typing import Literal
from urllib.parse import quote
from uuid import UUID
from fastapi import APIRouter, BackgroundTasks, Depends, File, Query, UploadFile
from fastapi.responses import Response
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload
from ..db import SessionLocal, get_db
from ..i18n import AppError
from ..models import Customer, Product, Transaction, User
from ..security import Office, Owner, Staff
from ..services import accounting as acc, importer, jobs, pdf, pipeline, reports
from ..util import normalize_phone, ser, today
from .core import patch
from .schemas import CommitIn, CustomerIn, CustomerPatch, ProductIn, ProductPatch, ReasonIn, TxIn

router = APIRouter()
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
Lang = Literal["bn", "en"]


def file(data: bytes, name: str, mime: str, inline=False):
    return Response(data, media_type=mime, headers={
        "Content-Disposition": f"{'inline' if inline else 'attachment'}; filename*=UTF-8''{quote(name)}", "X-Content-Type-Options": "nosniff"})


def tx_out(x: Transaction) -> dict:
    d = {c.name: getattr(x, c.name) for c in Transaction.__table__.columns if c.name not in ("tenant_id", "pdf_path")}
    return ser({**d, "customer_name": x.customer and x.customer.name, "customer_name_bn": x.customer and x.customer.name_bn,
                "product": x.product and x.product.label, "created_by_name": x.creator and x.creator.full_name})


def tx_query(tid):
    return select(Transaction).options(joinedload(Transaction.customer), joinedload(Transaction.product),
                                       joinedload(Transaction.creator)).where(Transaction.tenant_id == tid)


# ---------- dashboard ----------
def span(d1: date | None, d2: date | None) -> tuple[date, date]:
    d2 = d2 or today()
    return d1 or d2, d2


@router.get("/dashboard/summary")
def summary(date_from: date | None = None, date_to: date | None = None, u: User = Depends(Office), db: Session = Depends(get_db)):
    d1, d2 = span(date_from, date_to)
    sales, received = db.execute(select(
        func.coalesce(func.sum(Transaction.gross_amount).filter(Transaction.type.in_(acc.SALES)), 0),
        func.coalesce(func.sum(Transaction.paid_now_amount), 0)).where(
        Transaction.tenant_id == u.tenant_id, Transaction.status == "POSTED",
        Transaction.type.in_(acc.SALES + ("PAYMENT_RECEIVED",)), Transaction.entry_date.between(d1, d2))).one()
    cs = acc.customer_summaries(db, u.tenant_id)
    pending = db.scalar(select(func.count()).select_from(Transaction).where(Transaction.tenant_id == u.tenant_id,
                                                                            Transaction.status == "PENDING_OWNER_APPROVAL"))
    low = db.scalars(select(Product).where(Product.tenant_id == u.tenant_id, Product.is_active).order_by(Product.current_stock_units)).all()
    return ser({"sales": sales, "received": received, "remaining": sum((max(c["remaining"], 0) for c in cs), Decimal(0)),
                "overdue": sum((c["overdue"] for c in cs), Decimal(0)), "overdue_customers": sum(c["overdue"] > 0 for c in cs),
                "pending": pending, "stock": [{"id": p.id, "label": p.label, "units": p.current_stock_units,
                                               "low": p.current_stock_units <= p.low_stock_units} for p in low]})


@router.get("/dashboard/charts")
def charts(days: int = Query(7, ge=1, le=90), u: User = Depends(Office), db: Session = Depends(get_db)):
    start = today() - timedelta(days=days - 1)
    got = {r[0]: r for r in db.execute(select(
        Transaction.entry_date, func.coalesce(func.sum(Transaction.gross_amount).filter(Transaction.type.in_(acc.SALES)), 0),
        func.sum(Transaction.paid_now_amount)).where(Transaction.tenant_id == u.tenant_id, Transaction.status == "POSTED",
        Transaction.type.in_(acc.SALES + ("PAYMENT_RECEIVED",)), Transaction.entry_date >= start).group_by(Transaction.entry_date))}
    top = [c for c in acc.customer_summaries(db, u.tenant_id) if c["remaining"] > 0][:5]
    return ser({"daily": [{"date": d, "sales": got[d][1] if d in got else 0, "received": got[d][2] if d in got else 0}
                          for d in (start + timedelta(days=i) for i in range(days))],
                "top": [{k: c[k] for k in ("id", "name", "name_bn", "remaining", "overdue")} for c in top]})


@router.get("/dashboard/pending-approvals")
def pending(u: User = Depends(Office), db: Session = Depends(get_db)):
    return [tx_out(x) for x in db.scalars(tx_query(u.tenant_id).where(Transaction.status == "PENDING_OWNER_APPROVAL").order_by(Transaction.created_at))]


# ---------- customer import (before /customers/{id}) ----------
@router.get("/customers/import/template")
def import_template(format: Literal["xlsx", "csv"] = "xlsx", lang: Lang = "bn", u: User = Depends(Owner)):
    return file(importer.template(format, lang), f"kothakhata_customers.{format}", XLSX if format == "xlsx" else "text/csv; charset=utf-8")


@router.post("/customers/import/preview")
def import_preview(upload: UploadFile = File(alias="file"), u: User = Depends(Owner), db: Session = Depends(get_db)):
    data = upload.file.read(importer.MAX_BYTES + 1)
    return importer.validate(db, u.tenant_id, importer.read_rows(upload.filename or "", data))


@router.post("/customers/import/commit")
def import_commit(d: CommitIn, lang: Lang = "bn", u: User = Depends(Owner), db: Session = Depends(get_db)):
    try:
        res = importer.commit(db, u, d.rows, d.decisions)
    except (KeyError, TypeError, AttributeError):
        raise AppError("file_read")
    db.commit()
    res["error_csv"] = importer.error_csv(res["failed"], lang).decode("utf-8") if res["failed"] else None
    return ser(res)


# ---------- customers ----------
@router.get("/customers")
def customers(u: User = Depends(Office), db: Session = Depends(get_db)):
    return ser(acc.customer_summaries(db, u.tenant_id))


@router.post("/customers", status_code=201)
def add_customer(d: CustomerIn, u: User = Depends(Office), db: Session = Depends(get_db)):
    if d.opening_balance and u.role != "OWNER":
        raise AppError("forbidden", 403)  # would bypass the approval limit
    c = Customer(tenant_id=u.tenant_id, code=importer.next_code(db, u.tenant_id),
                 phone_e164=normalize_phone(d.phone) if d.phone else None, **d.model_dump(exclude={"phone"}))
    if u.role != "OWNER":
        c.credit_limit = Decimal(0)
    db.add(c)
    db.flush()
    acc.post_opening(db, c, u)
    acc.audit(db, u.tenant_id, u, "customer", c.id, "CREATED", after={"name": c.name})
    db.commit()
    return ser(acc.customer_summary(db, u.tenant_id, c.id))


@router.get("/customers/{id}")
def customer(id: UUID, u: User = Depends(Office), db: Session = Depends(get_db)):
    return ser(acc.customer_summary(db, u.tenant_id, id))


@router.patch("/customers/{id}")
def edit_customer(id: UUID, d: CustomerPatch, u: User = Depends(Office), db: Session = Depends(get_db)):
    c, ch = acc.owned(db, Customer, u.tenant_id, id), d.model_dump(exclude_none=True)
    if u.role != "OWNER" and {"credit_limit", "is_active"} & ch.keys():
        raise AppError("forbidden", 403)
    if "phone" in ch:
        ph = ch.pop("phone")
        ch["phone_e164"] = normalize_phone(ph) if ph else None
    patch(c, ch, db, u, "customer")
    db.commit()
    return ser(acc.customer_summary(db, u.tenant_id, id))


@router.get("/customers/{id}/ledger")
def customer_ledger(id: UUID, date_from: date | None = None, date_to: date | None = None, u: User = Depends(Office), db: Session = Depends(get_db)):
    acc.owned(db, Customer, u.tenant_id, id)
    before, rows = acc.ledger(db, u.tenant_id, id, date_from, date_to)
    return ser({"before": before, "rows": rows})


@router.get("/customers/{id}/reminder")
def reminder_preview(id: UUID, u: User = Depends(Office), db: Session = Depends(get_db)):
    s = acc.customer_summary(db, u.tenant_id, id)
    return {k: jobs.reminder_text(u.tenant, s, k) for k in ("bn", "en")}


@router.post("/customers/{id}/reminder")
def remind(id: UUID, lang: Lang = "bn", u: User = Depends(Office), db: Session = Depends(get_db)):
    r = jobs.send_reminder(db, u.tenant, id, lang)
    return {"status": r.status, "error": r.error_message}


@router.get("/customers/{id}/statement.pdf")
def statement_pdf(id: UUID, lang: Lang = "bn", date_from: date | None = None, date_to: date | None = None,
                  u: User = Depends(Office), db: Session = Depends(get_db)):
    c = acc.owned(db, Customer, u.tenant_id, id)
    return file(pdf.statement(db, u.tenant, c, lang, date_from, date_to), f"statement_{c.name}.pdf", "application/pdf", True)


# ---------- products ----------
def product_out(p: Product, u: User) -> dict:
    d = {k: getattr(p, k) for k in ("id", "sku", "brand", "yarn_spec", "unit", "weight_per_unit_lbs", "current_stock_units",
                                    "low_stock_units", "default_rate_per_lb", "is_active", "label")}
    if u.role == "GODOWN_KEEPER":
        d.pop("default_rate_per_lb")
    return ser({**d, "low": p.current_stock_units <= p.low_stock_units})


@router.get("/products")
def products(u: User = Depends(Staff), db: Session = Depends(get_db)):
    return [product_out(p, u) for p in db.scalars(select(Product).where(Product.tenant_id == u.tenant_id).order_by(Product.brand, Product.yarn_spec))]


@router.post("/products", status_code=201)
def add_product(d: ProductIn, u: User = Depends(Owner), db: Session = Depends(get_db)):
    p = Product(tenant_id=u.tenant_id, brand=d.brand, yarn_spec=d.yarn_spec, default_rate_per_lb=d.default_rate_per_lb,
                sku=d.sku or f"{d.brand}-{d.yarn_spec}".upper().replace(" ", "-")[:50], low_stock_units=d.low_stock_units,
                weight_per_unit_lbs=d.weight_per_unit_lbs or u.tenant.default_bag_weight_lbs, current_stock_units=Decimal(0))
    db.add(p)
    db.flush()
    if d.opening_stock:  # opening stock is an ordinary stock-in, so it has a voucher
        acc.create(db, u, acc.Entry("STOCK_IN", product_id=p.id, qty_units=d.opening_stock))
    acc.audit(db, u.tenant_id, u, "product", p.id, "CREATED", after={"label": p.label})
    db.commit()
    return product_out(p, u)


@router.patch("/products/{id}")
def edit_product(id: UUID, d: ProductPatch, u: User = Depends(Owner), db: Session = Depends(get_db)):
    p = acc.owned(db, Product, u.tenant_id, id)
    patch(p, d.model_dump(exclude_none=True), db, u, "product")
    db.commit()
    return product_out(p, u)


# ---------- transactions ----------
def visible(u: User, tid: UUID, db: Session) -> Transaction:
    x = acc.owned(db, Transaction, u.tenant_id, tid)
    if u.role == "GODOWN_KEEPER" and x.type != "STOCK_IN":
        raise AppError("not_found", 404)
    return x


@router.get("/transactions")
def transactions(status: str | None = None, type: str | None = None, q: str = "", date_from: date | None = None, date_to: date | None = None,
                 limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0), u: User = Depends(Staff), db: Session = Depends(get_db)):
    s = tx_query(u.tenant_id)
    if u.role == "GODOWN_KEEPER":
        s = s.where(Transaction.type == "STOCK_IN")
    if status:
        s = s.where(Transaction.status == status)
    if type:
        s = s.where(Transaction.type == type)
    if date_from:
        s = s.where(Transaction.entry_date >= date_from)
    if date_to:
        s = s.where(Transaction.entry_date <= date_to)
    if q:
        s = s.outerjoin(Customer, Customer.id == Transaction.customer_id).where(
            or_(*(c.icontains(q, autoescape=True) for c in (Transaction.voucher_no, Customer.name, Customer.name_bn))))
    return [tx_out(x) for x in db.scalars(s.order_by(Transaction.created_at.desc()).limit(limit).offset(offset))]


def notify_owner(tx_id, user_id):
    with SessionLocal() as db:
        pipeline.submitted(db, db.get(Transaction, tx_id), db.get(User, user_id))


@router.post("/transactions", status_code=201)
def add_transaction(d: TxIn, bg: BackgroundTasks, u: User = Depends(Staff), db: Session = Depends(get_db)):
    if d.entry_date and d.entry_date > today():
        raise AppError("invalid", field="entry_date")
    tx = acc.create(db, u, acc.Entry(**d.model_dump()))
    db.commit()
    if tx.status == "PENDING_OWNER_APPROVAL":
        bg.add_task(notify_owner, tx.id, u.id)
    return tx_out(tx)


@router.post("/transactions/{id}/approve")
def approve(id: UUID, u: User = Depends(Owner), db: Session = Depends(get_db)):
    return tx_out(pipeline.decide(db, u, id, True))


@router.post("/transactions/{id}/reject")
def reject(id: UUID, u: User = Depends(Owner), db: Session = Depends(get_db)):
    return tx_out(pipeline.decide(db, u, id, False))


@router.post("/transactions/{id}/reverse")
def reverse(id: UUID, d: ReasonIn, u: User = Depends(Owner), db: Session = Depends(get_db)):
    r = acc.reverse(db, u, id, d.reason)
    db.commit()
    return tx_out(r)


@router.get("/transactions/{id}/pdf")
def tx_pdf(id: UUID, lang: Lang = "bn", u: User = Depends(Staff), db: Session = Depends(get_db)):
    tx = visible(u, id, db)
    path = pdf.voucher_file(db, tx, lang)
    db.commit()
    return file(path.read_bytes(), f"{tx.voucher_no or 'draft'}.pdf", "application/pdf", True)


# ---------- reports ----------
class Filters:
    def __init__(self, lang: Lang = "bn", date_from: date | None = None, date_to: date | None = None,
                 area: str | None = None, customer_id: UUID | None = None):
        self.lang = lang
        self.kw = dict(d1=date_from, d2=date_to, area=area or None, customer_id=customer_id)


@router.get("/reports/customer-summary.xlsx")
def r_summary(f: Filters = Depends(), u: User = Depends(Office), db: Session = Depends(get_db)):
    return file(reports.customer_summary(db, u.tenant, f.lang, **f.kw), "jama_baki_summary.xlsx", XLSX)


@router.get("/reports/customer-statement/{id}.xlsx")
def r_statement(id: UUID, f: Filters = Depends(), u: User = Depends(Office), db: Session = Depends(get_db)):
    c = acc.owned(db, Customer, u.tenant_id, id)
    return file(reports.statement(db, u.tenant, c, f.lang, f.kw["d1"], f.kw["d2"]), f"customer_statement_{c.name}.xlsx", XLSX)


@router.get("/reports/sales-collection.xlsx")
def r_register(f: Filters = Depends(), u: User = Depends(Office), db: Session = Depends(get_db)):
    return file(reports.register(db, u.tenant, f.lang, **f.kw), "sales_collection_report.xlsx", XLSX)


@router.get("/reports/overdue-aging.xlsx")
def r_aging(f: Filters = Depends(), u: User = Depends(Office), db: Session = Depends(get_db)):
    return file(reports.aging(db, u.tenant, f.lang, f.kw["area"], f.kw["customer_id"]), "overdue_aging.xlsx", XLSX)
