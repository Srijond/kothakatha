"""All money maths. Deterministic, Decimal only, one database transaction per call.

Callers commit. Lock order is always transaction -> tenant -> product, so posts cannot deadlock.
"""
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from sqlalchemy import select, text
from sqlalchemy.orm import Session
from ..i18n import AppError
from ..models import AuditLog, Customer, LedgerEntry, Product, Tenant, Transaction, User
from ..util import ser, today, utcnow

CENT = Decimal("0.01")
MAX = Decimal("999999999999.99")
ZERO = Decimal(0)
SALES = ("CREDIT_SALE", "CASH_SALE")


def q(v) -> Decimal:
    return Decimal(v or 0).quantize(CENT, ROUND_HALF_UP)


@dataclass
class Entry:
    type: str
    customer_id: object = None
    product_id: object = None
    qty_units: Decimal | None = None
    rate_per_lb: Decimal | None = None
    amount: Decimal | None = None  # PAYMENT_RECEIVED only
    paid_now_amount: Decimal = ZERO
    payment_method: str | None = None
    cheque_number: str | None = None
    cheque_date: date | None = None
    entry_date: date | None = None
    payment_term_days: int | None = None
    notes: str = ""


def audit(db: Session, tenant_id, actor: User | None, entity: str, entity_id, action: str, before=None, after=None):
    db.add(AuditLog(tenant_id=tenant_id, actor_user_id=actor.id if actor else None, entity_type=entity,
                    entity_id=str(entity_id), action=action, before_json=ser(before), after_json=ser(after)))


def owned(db: Session, model, tenant_id, id_, lock=False):
    """Fetch a row only if it belongs to the tenant."""
    stmt = select(model).where(model.id == id_, model.tenant_id == tenant_id)
    if lock:
        stmt = stmt.with_for_update(key_share=True).execution_options(populate_existing=True)
    row = db.scalar(stmt)
    if not row:
        raise AppError("not_found", 404)
    return row


def compute(e: Entry, customer: Customer | None, product: Product | None) -> dict:
    """weight = bags x lbs per bag; gross = weight x rate; due = gross - paid."""
    day = e.entry_date or today()
    out = dict(qty_units=None, weight_lbs=None, rate_per_lb=None, gross_amount=ZERO, paid_now_amount=ZERO,
               due_amount=ZERO, entry_date=day, due_date=None, payment_method=None, cheque_number=None, cheque_date=None)
    if e.type in SALES or e.type == "STOCK_IN":
        if not product:
            raise AppError("product_required")
        if not e.qty_units or q(e.qty_units) <= 0:
            raise AppError("qty")
        if q(e.qty_units) > MAX:
            raise AppError("too_big")
        out["qty_units"] = q(e.qty_units)
        out["weight_lbs"] = q(out["qty_units"] * product.weight_per_unit_lbs)
    if e.type in SALES:
        if e.type == "CREDIT_SALE" and not customer:
            raise AppError("customer_required")
        if not e.rate_per_lb or q(e.rate_per_lb) <= 0:
            raise AppError("rate")
        out["rate_per_lb"] = q(e.rate_per_lb)
        gross = out["gross_amount"] = q(out["weight_lbs"] * out["rate_per_lb"])
        paid = gross if e.type == "CASH_SALE" else q(e.paid_now_amount)
        if paid < 0:
            raise AppError("amount")
        if paid > gross:
            raise AppError("paid_over")
        out["paid_now_amount"], out["due_amount"] = paid, gross - paid
        if out["due_amount"] > 0:
            days = e.payment_term_days if e.payment_term_days is not None else customer.default_payment_terms_days
            if not 0 <= days <= 3650:
                raise AppError("invalid", field="payment_term_days")
            out["due_date"] = day + timedelta(days=days)
    elif e.type == "PAYMENT_RECEIVED":
        if not customer:
            raise AppError("customer_required")
        if not e.amount or q(e.amount) <= 0:
            raise AppError("amount")
        out["gross_amount"] = out["paid_now_amount"] = q(e.amount)
    elif e.type != "STOCK_IN":
        raise AppError("invalid", field="type")
    if max(out["gross_amount"], out["weight_lbs"] or ZERO) > MAX:
        raise AppError("too_big")
    if out["paid_now_amount"] > 0:
        out["payment_method"] = e.payment_method or "CASH"
        if out["payment_method"] == "CHEQUE":
            out["cheque_number"], out["cheque_date"] = e.cheque_number, e.cheque_date
    return out


def needs_approval(tenant: Tenant, user: User, gross: Decimal) -> bool:
    return user.role != "OWNER" and gross > tenant.approval_threshold_bdt


def create(db: Session, user: User, e: Entry, source="WEB_UI", raw=None, confidence=None) -> Transaction:
    tid = user.tenant_id
    if user.role == "GODOWN_KEEPER" and e.type != "STOCK_IN":
        raise AppError("forbidden", 403)
    customer = owned(db, Customer, tid, e.customer_id) if e.customer_id else None
    product = owned(db, Product, tid, e.product_id) if e.product_id else None
    calc = compute(e, customer, product)
    if source == "WEB_UI" and calc["payment_method"] == "CHEQUE" and not (e.cheque_number and e.cheque_date):
        raise AppError("cheque")
    tx = Transaction(tenant_id=tid, type=e.type, customer_id=customer and customer.id,
                     product_id=product and product.id, notes=e.notes or "", source=source, raw_input_text=raw,
                     ai_confidence=confidence, created_by=user.id, status="PENDING_OWNER_APPROVAL", **calc)
    db.add(tx)
    db.flush()
    if needs_approval(db.get(Tenant, tid), user, tx.gross_amount):
        audit(db, tid, user, "transaction", tx.id, "SUBMITTED", after={"gross": tx.gross_amount})
    else:
        _post(db, tx, user)
    return tx


def _next_voucher(db: Session, tenant_id, prefix: str) -> str:
    tenant = db.scalar(select(Tenant).where(Tenant.id == tenant_id).with_for_update(key_share=True)
                       .execution_options(populate_existing=True))
    tenant.voucher_seq += 1
    return f"{prefix}-{tenant.voucher_seq:06d}"


PREFIX = {"CREDIT_SALE": "SAL", "CASH_SALE": "SAL", "PAYMENT_RECEIVED": "RCV", "STOCK_IN": "STK",
          "OPENING_BALANCE": "OPN", "REVERSAL": "REV"}


def _move_stock(db: Session, tx: Transaction, delta: Decimal, error="stock"):
    p = owned(db, Product, tx.tenant_id, tx.product_id, lock=True)
    if p.current_stock_units + delta < 0:
        raise AppError(error, 409, **({"have": p.current_stock_units, "need": -delta} if error == "stock" else {}))
    p.current_stock_units += delta


def _ledger(db: Session, tx: Transaction, kind: str, debit=ZERO, credit=ZERO, memo=""):
    if tx.customer_id and (debit or credit):
        db.add(LedgerEntry(tenant_id=tx.tenant_id, customer_id=tx.customer_id, transaction_id=tx.id,
                           entry_date=tx.entry_date, debit=debit, credit=credit, entry_type=kind, memo=memo))
        db.flush()  # keeps ids in writing order


def _post(db: Session, tx: Transaction, approver: User | None):
    tx.voucher_no = _next_voucher(db, tx.tenant_id, PREFIX[tx.type])
    if tx.type in SALES:
        _move_stock(db, tx, -tx.qty_units)
        _ledger(db, tx, "SALE", debit=tx.gross_amount, memo=tx.notes)
        _ledger(db, tx, "PAYMENT", credit=tx.paid_now_amount)
    elif tx.type == "STOCK_IN":
        _move_stock(db, tx, tx.qty_units)
    elif tx.type == "PAYMENT_RECEIVED":
        _ledger(db, tx, "PAYMENT", credit=tx.gross_amount, memo=tx.notes)
    elif tx.type == "OPENING_BALANCE":
        # gross > 0: customer owes us. gross < 0: customer paid in advance.
        _ledger(db, tx, "OPENING", debit=max(tx.gross_amount, ZERO), credit=max(-tx.gross_amount, ZERO))
    tx.status, tx.posted_at, tx.approved_by = "POSTED", utcnow(), approver.id if approver else None
    db.flush()
    audit(db, tx.tenant_id, approver, "transaction", tx.id, "POSTED",
          after={"voucher": tx.voucher_no, "type": tx.type, "gross": tx.gross_amount, "paid": tx.paid_now_amount})


def post_opening(db: Session, customer: Customer, user: User | None, source="WEB_UI", day: date | None = None):
    if not customer.opening_balance:
        return None
    day = day or today()
    tx = Transaction(tenant_id=customer.tenant_id, type="OPENING_BALANCE", status="PENDING_OWNER_APPROVAL",
                     customer_id=customer.id, gross_amount=q(customer.opening_balance),
                     due_amount=max(q(customer.opening_balance), ZERO), entry_date=day, due_date=day,
                     source=source, created_by=user.id if user else None)
    db.add(tx)
    db.flush()
    _post(db, tx, user)
    return tx


def approve(db: Session, user: User, tx_id) -> Transaction:
    if user.role != "OWNER":
        raise AppError("forbidden", 403)
    tx = owned(db, Transaction, user.tenant_id, tx_id, lock=True)
    if tx.status != "PENDING_OWNER_APPROVAL":
        raise AppError("not_pending", 409)
    _post(db, tx, user)
    return tx


def reject(db: Session, user: User, tx_id) -> Transaction:
    if user.role != "OWNER":
        raise AppError("forbidden", 403)
    tx = owned(db, Transaction, user.tenant_id, tx_id, lock=True)
    if tx.status != "PENDING_OWNER_APPROVAL":
        raise AppError("not_pending", 409)
    tx.status = "CANCELLED"
    audit(db, tx.tenant_id, user, "transaction", tx.id, "REJECTED")
    db.flush()
    return tx


def reverse(db: Session, user: User, tx_id, reason="") -> Transaction:
    """Never edits the original ledger rows: writes opposite rows and puts stock back."""
    if user.role != "OWNER":
        raise AppError("forbidden", 403)
    tx = owned(db, Transaction, user.tenant_id, tx_id, lock=True)
    if tx.status != "POSTED" or tx.type == "REVERSAL":
        raise AppError("not_posted", 409)
    rev = Transaction(tenant_id=tx.tenant_id, type="REVERSAL", status="POSTED", customer_id=tx.customer_id,
                      product_id=tx.product_id, qty_units=tx.qty_units, weight_lbs=tx.weight_lbs,
                      rate_per_lb=tx.rate_per_lb, gross_amount=tx.gross_amount, paid_now_amount=tx.paid_now_amount,
                      due_amount=tx.due_amount, entry_date=today(), notes=reason or "", source="WEB_UI",
                      created_by=user.id, approved_by=user.id, posted_at=utcnow(), reversed_transaction_id=tx.id,
                      voucher_no=_next_voucher(db, tx.tenant_id, "REV"))
    db.add(rev)
    db.flush()
    if tx.type in SALES:
        _move_stock(db, tx, tx.qty_units)
    elif tx.type == "STOCK_IN":
        _move_stock(db, tx, -tx.qty_units, "stock_reverse")
    for old in db.scalars(select(LedgerEntry).where(LedgerEntry.transaction_id == tx.id).order_by(LedgerEntry.id)).all():
        _ledger(db, rev, "REVERSAL_" + old.entry_type, debit=old.credit, credit=old.debit, memo=tx.voucher_no)
    tx.status = "REVERSED"
    audit(db, tx.tenant_id, user, "transaction", tx.id, "REVERSED", before={"status": "POSTED"},
          after={"status": "REVERSED", "reversal_voucher": rev.voucher_no, "reason": reason})
    db.flush()
    return rev


# ---------- balances (SQL) ----------
# Open items: posted credit sales (unpaid part) and opening balances, settled oldest due date first by
# separate payments and advances. sum(items.open) - unused credit == ledger balance.
ITEMS_CTE = """
WITH credits AS (
  SELECT customer_id, SUM(CASE WHEN type = 'PAYMENT_RECEIVED' THEN gross_amount ELSE -gross_amount END) AS total
  FROM transactions WHERE tenant_id = :tid AND status = 'POSTED'
    AND (type = 'PAYMENT_RECEIVED' OR (type = 'OPENING_BALANCE' AND gross_amount < 0)) GROUP BY customer_id
), items AS (
  SELECT t.id, t.customer_id, t.voucher_no, t.entry_date, t.due_date, t.due_amount,
    GREATEST(0, LEAST(t.due_amount, SUM(t.due_amount) OVER (PARTITION BY t.customer_id
      ORDER BY t.due_date, t.entry_date, t.posted_at, t.id) - COALESCE(c.total, 0))) AS open
  FROM transactions t LEFT JOIN credits c ON c.customer_id = t.customer_id
  WHERE t.tenant_id = :tid AND t.status = 'POSTED' AND t.due_amount > 0
    AND t.type IN ('CREDIT_SALE', 'OPENING_BALANCE')
)
"""
SUMMARY_SQL = ITEMS_CTE + """
, led AS (
  SELECT customer_id,
    SUM(debit - credit) AS remaining,
    SUM(CASE WHEN entry_type IN ('OPENING','REVERSAL_OPENING') THEN debit - credit ELSE 0 END) AS opening,
    SUM(CASE WHEN entry_type IN ('SALE','REVERSAL_SALE') THEN debit - credit ELSE 0 END) AS sales,
    SUM(CASE WHEN entry_type IN ('PAYMENT','REVERSAL_PAYMENT') THEN credit - debit ELSE 0 END) AS received
  FROM customer_ledger_entries WHERE tenant_id = :tid GROUP BY customer_id
), od AS (
  SELECT customer_id, SUM(open) AS overdue, MIN(due_date) AS oldest_due FROM items
  WHERE open > 0 AND due_date < :today GROUP BY customer_id
), lp AS (
  SELECT customer_id, MAX(entry_date) AS last_payment FROM transactions
  WHERE tenant_id = :tid AND status = 'POSTED' AND type <> 'REVERSAL' AND paid_now_amount > 0 GROUP BY customer_id
)
SELECT c.id, c.code, c.name, c.name_bn, c.phone_e164, c.company_name, c.area, c.credit_limit,
  c.default_payment_terms_days, c.is_active, c.notes,
  COALESCE(led.opening, 0) AS opening, COALESCE(led.sales, 0) AS total_sales,
  COALESCE(led.received, 0) AS total_received, COALESCE(led.remaining, 0) AS remaining,
  COALESCE(od.overdue, 0) AS overdue, od.oldest_due, lp.last_payment
FROM customers c LEFT JOIN led ON led.customer_id = c.id LEFT JOIN od ON od.customer_id = c.id
LEFT JOIN lp ON lp.customer_id = c.id
WHERE c.tenant_id = :tid AND (CAST(:cid AS uuid) IS NULL OR c.id = :cid)
ORDER BY remaining DESC, c.name
"""


def customer_summaries(db: Session, tenant_id, customer_id=None) -> list[dict]:
    rows = db.execute(text(SUMMARY_SQL), {"tid": tenant_id, "cid": customer_id, "today": today()})
    return [dict(r) for r in rows.mappings()]


def customer_summary(db: Session, tenant_id, customer_id) -> dict:
    rows = customer_summaries(db, tenant_id, customer_id)
    if not rows:
        raise AppError("not_found", 404)
    return rows[0]


def open_items(db: Session, tenant_id) -> list[dict]:
    rows = db.execute(text(ITEMS_CTE + "SELECT * FROM items WHERE open > 0 ORDER BY due_date"), {"tid": tenant_id})
    return [dict(r) for r in rows.mappings()]


LEDGER_SQL = """
SELECT * FROM (
  SELECT l.id, l.entry_date, l.debit, l.credit, l.entry_type, l.memo, t.id AS transaction_id, t.voucher_no, t.type,
    t.status, t.qty_units, t.weight_lbs, t.rate_per_lb, t.due_date, t.payment_method, t.cheque_number, t.notes,
    p.brand, p.yarn_spec,
    SUM(l.debit - l.credit) OVER (ORDER BY l.entry_date, l.id) AS balance
  FROM customer_ledger_entries l JOIN transactions t ON t.id = l.transaction_id
  LEFT JOIN products p ON p.id = t.product_id
  WHERE l.tenant_id = :tid AND l.customer_id = :cid
) x WHERE (CAST(:d1 AS date) IS NULL OR entry_date >= :d1) AND (CAST(:d2 AS date) IS NULL OR entry_date <= :d2)
ORDER BY entry_date, id
"""


def ledger(db: Session, tenant_id, customer_id, d1=None, d2=None) -> tuple[Decimal, list[dict]]:
    rows = [dict(r) for r in db.execute(text(LEDGER_SQL), {"tid": tenant_id, "cid": customer_id, "d1": d1, "d2": d2}).mappings()]
    before = ZERO
    if d1:
        before = db.scalar(text("SELECT COALESCE(SUM(debit - credit), 0) FROM customer_ledger_entries "
                                "WHERE tenant_id = :tid AND customer_id = :cid AND entry_date < :d1"),
                           {"tid": tenant_id, "cid": customer_id, "d1": d1})
    return before, rows
