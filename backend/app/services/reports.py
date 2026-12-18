"""Styled .xlsx reports with real SUM() footers."""
import io
from datetime import date
from decimal import Decimal
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter as L
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload
from ..i18n import t
from ..models import Customer, Product, Tenant, Transaction
from ..util import today
from . import accounting as acc
from .importer import safe

HEAD = PatternFill("solid", fgColor="0F766E")
FOOT = PatternFill("solid", fgColor="E6F4F1")
LINE = Border(bottom=Side(style="thin", color="D9E2E0"))
MONEY = "#,##0.00"
BUCKETS = ((0, 15), (16, 30), (31, 60), (61, None))


def cname(c, lang):
    get = c.get if isinstance(c, dict) else lambda k: getattr(c, k)
    return (get("name_bn") or get("name")) if lang == "bn" else get("name")


def period(d1, d2, lang):
    return t("l.all_time", lang) if not (d1 or d2) else f"{d1 or '…'}  →  {d2 or today()}"


def sheet(wb: Workbook, title: str, heading: str, tenant: Tenant, lang: str, sub: str, cols: list, rows: list, total=True):
    """cols: (header, kind) with kind text | money | sum | date | int"""
    ws = wb.create_sheet(title[:31])
    n = len(cols)
    for i, (txt, size) in enumerate([((tenant.name_bn or tenant.name) if lang == "bn" else tenant.name, 16), (heading, 13),
                                     (f"{tenant.address}  {tenant.phone}".strip(), 10),
                                     (f"{sub}   |   {t('l.printed', lang)}: {today():%d-%m-%Y}", 10)], 1):
        ws.merge_cells(start_row=i, start_column=1, end_row=i, end_column=n)
        c = ws.cell(i, 1, safe(txt))
        c.font, c.alignment = Font(bold=i < 3, size=size), Alignment(horizontal="center")
    h = 6
    for j, (name, _) in enumerate(cols, 1):
        c = ws.cell(h, j, name)
        c.font, c.fill = Font(bold=True, color="FFFFFF"), HEAD
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[h].height = 32
    for i, r in enumerate(rows, h + 1):
        for j, (v, (_, kind)) in enumerate(zip(r, cols), 1):
            c = ws.cell(i, j, safe(v))
            c.border = LINE
            if kind in ("money", "sum"):
                c.number_format = MONEY
            elif kind == "date":
                c.number_format = "DD-MM-YYYY"
    last = h + len(rows)
    if total and rows:
        for j, (_, kind) in enumerate(cols, 1):
            c = ws.cell(last + 1, j)
            if j == 1:
                c.value = t("l.total", lang)
            elif kind == "sum":
                c.value, c.number_format = f"=SUM({L(j)}{h + 1}:{L(j)}{last})", MONEY
            c.font, c.fill = Font(bold=True), FOOT
    for j, (name, kind) in enumerate(cols, 1):
        longest = max([len(str(r[j - 1] if r[j - 1] is not None else "")) for r in rows] + [len(name) * 0.8, 10])
        ws.column_dimensions[L(j)].width = min(longest + (6 if kind in ("money", "sum") else 3), 45)
    ws.freeze_panes = ws.cell(h + 1, 2)
    if rows:
        ws.auto_filter.ref = f"A{h}:{L(n)}{last}"
    ws.page_setup.orientation, ws.page_setup.paperSize = "landscape", ws.PAPERSIZE_A4
    ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = 1, 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.print_title_rows = f"{h}:{h}"
    ws.oddFooter.center.text = "&P / &N"
    return ws


def book() -> Workbook:
    wb = Workbook()
    wb.remove(wb.active)
    return wb


def save(wb) -> bytes:
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def txs(db: Session, tid, types, d1=None, d2=None, area=None, customer_id=None):
    s = select(Transaction).options(joinedload(Transaction.customer), joinedload(Transaction.product)).where(
        Transaction.tenant_id == tid, Transaction.status == "POSTED", Transaction.type.in_(types))
    if d1:
        s = s.where(Transaction.entry_date >= d1)
    if d2:
        s = s.where(Transaction.entry_date <= d2)
    if customer_id:
        s = s.where(Transaction.customer_id == customer_id)
    if area:
        s = s.join(Customer, Customer.id == Transaction.customer_id).where(Customer.area == area)
    return db.scalars(s.order_by(Transaction.entry_date, Transaction.posted_at)).all()


def customer_summary(db, tenant, lang, d1=None, d2=None, area=None, customer_id=None) -> bytes:
    """Sales and received follow the date range; balances are always as of now."""
    rows = [c for c in acc.customer_summaries(db, tenant.id, customer_id) if not area or c["area"] == area]
    if d1 or d2:
        agg: dict = {}
        for x in txs(db, tenant.id, acc.SALES + ("PAYMENT_RECEIVED",), d1, d2):
            a = agg.setdefault(x.customer_id, [Decimal(0), Decimal(0)])
            a[0] += x.gross_amount if x.type in acc.SALES else 0
            a[1] += x.paid_now_amount
        for c in rows:
            c["total_sales"], c["total_received"] = agg.get(c["id"], [Decimal(0), Decimal(0)])
    cols = [(t("l.customer", lang), "text"), (t("l.phone", lang), "text"), (t("l.area", lang), "text")] + \
           [(t("l." + k, lang), "sum") for k in ("opening", "total_sales", "total_received", "remaining", "overdue")] + \
           [(t("l.credit_limit", lang), "money"), (t("l.last_payment", lang), "date")]
    data = [[cname(c, lang), (c["phone_e164"] or "").replace("+880", "0"), c["area"], c["opening"], c["total_sales"],
             c["total_received"], c["remaining"], c["overdue"], c["credit_limit"], c["last_payment"]] for c in rows]
    wb = book()
    sheet(wb, t("s.summary", lang), t("r.summary", lang), tenant, lang, f"{t('l.period', lang)}: {period(d1, d2, lang)}", cols, data)
    return save(wb)


def describe(r: dict, lang: str) -> str:
    """Ledger line in plain words."""
    kind = r["entry_type"]
    if kind.startswith("REVERSAL"):
        return f"{t('type.REVERSAL', lang)} ({r['memo']})"
    if kind == "SALE":
        return f"{r['brand']} {r['yarn_spec']}"
    if kind == "OPENING":
        return t("type.OPENING_BALANCE", lang)
    return t("type.PAYMENT_RECEIVED", lang)


def statement(db, tenant, customer: Customer, lang, d1=None, d2=None) -> bytes:
    before, rows = acc.ledger(db, tenant.id, customer.id, d1, d2)
    cols = [(t("l.date", lang), "date"), (t("l.voucher", lang), "text"), (t("l.description", lang), "text"),
            (t("l.bags", lang), "money"), (t("l.weight", lang), "money"), (t("l.rate", lang), "money"),
            (t("l.debit", lang), "sum"), (t("l.credit", lang), "sum"), (t("l.running", lang), "money"),
            (t("l.due_date", lang), "date"), (t("l.method", lang), "text"), (t("l.notes", lang), "text")]
    data = [[None, "", t("l.opening_row", lang), None, None, None, max(before, 0) or None, max(-before, 0) or None, before, None, "", ""]] if before else []
    for r in rows:
        s = r["entry_type"] == "SALE"
        data.append([r["entry_date"], r["voucher_no"], describe(r, lang), r["qty_units"] if s else None,
                     r["weight_lbs"] if s else None, r["rate_per_lb"] if s else None, r["debit"] or None, r["credit"] or None,
                     r["balance"], r["due_date"] if s else None,
                     t("method." + r["payment_method"], lang) if r["payment_method"] and r["entry_type"] == "PAYMENT" else "",
                     r["notes"] or ""])
    wb = book()
    ws = sheet(wb, "Statement", f"{t('doc.statement', lang)}: {cname(customer, lang)}", tenant, lang,
               f"{t('l.period', lang)}: {period(d1, d2, lang)}", cols, data)
    if data:
        n = 7 + len(data)
        ws.cell(n, 9, f"=G{n}-H{n}").number_format = MONEY
    return save(wb)


def register(db, tenant, lang, d1=None, d2=None, area=None, customer_id=None) -> bytes:
    sales = txs(db, tenant.id, acc.SALES, d1, d2, area, customer_id)
    paid = [x for x in txs(db, tenant.id, acc.SALES + ("PAYMENT_RECEIVED",), d1, d2, area, customer_id) if x.paid_now_amount > 0]
    sub = f"{t('l.period', lang)}: {period(d1, d2, lang)}"
    who = lambda x: cname(x.customer, lang) if x.customer else t("l.walk_in", lang)  # noqa: E731
    wb = book()
    names = [t("s." + k, lang) for k in ("summary", "sales", "payments", "stock")]
    sale_rows = [[x.entry_date, x.voucher_no, who(x), x.product.label, x.qty_units, x.weight_lbs, x.rate_per_lb,
                  x.gross_amount, x.paid_now_amount, x.due_amount, t("type." + x.type, lang)] for x in sales]
    pay_rows = [[x.entry_date, x.voucher_no, who(x), x.paid_now_amount, t("method." + x.payment_method, lang),
                 x.cheque_number or "", x.cheque_date, x.notes] for x in paid]

    def total(i, col, rows):  # live link to the detail sheet
        return f"=SUM('{names[i]}'!{col}7:{col}{6 + len(rows)})" if rows else 0
    ws = sheet(wb, names[0], t("r.register", lang), tenant, lang, sub, [(t("l.item", lang), "text"), (t("l.amount", lang), "money")], [], False)
    for i, (k, v) in enumerate([("total_sales", total(1, "H", sale_rows)), ("total_received", total(2, "D", pay_rows)),
                                ("due", total(1, "J", sale_rows))], 7):
        ws.cell(i, 1, t("l." + k, lang))
        ws.cell(i, 2, v).number_format = MONEY
    ws.column_dimensions["A"].width, ws.column_dimensions["B"].width = 42, 30
    sheet(wb, names[1], names[1], tenant, lang, sub, [(t("l.date", lang), "date"), (t("l.voucher", lang), "text"),
          (t("l.customer", lang), "text"), (t("l.product", lang), "text"), (t("l.bags", lang), "sum"), (t("l.weight", lang), "sum"),
          (t("l.rate", lang), "money"), (t("l.gross", lang), "sum"), (t("l.paid", lang), "sum"), (t("l.due", lang), "sum"),
          (t("l.type", lang), "text")], sale_rows)
    sheet(wb, names[2], names[2], tenant, lang, sub, [(t("l.date", lang), "date"), (t("l.voucher", lang), "text"),
          (t("l.customer", lang), "text"), (t("l.amount", lang), "sum"), (t("l.method", lang), "text"),
          (t("l.cheque_no", lang), "text"), (t("l.due_date", lang), "date"), (t("l.notes", lang), "text")], pay_rows)
    ps = db.scalars(select(Product).where(Product.tenant_id == tenant.id).order_by(Product.brand)).all()
    sheet(wb, names[3], names[3], tenant, lang, t("l.printed", lang), [(t("l.product", lang), "text"), ("SKU", "text"),
          (t("l.stock_bags", lang), "sum"), (t("l.stock_lbs", lang), "sum"), (t("l.rate", lang), "money")],
          [[p.label, p.sku, p.current_stock_units, p.current_stock_units * p.weight_per_unit_lbs, p.default_rate_per_lb] for p in ps])
    return save(wb)


def aging_rows(db, tenant_id, area=None, customer_id=None) -> list[dict]:
    people = {c.id: c for c in db.scalars(select(Customer).where(Customer.tenant_id == tenant_id))}
    out: dict = {}
    for i in acc.open_items(db, tenant_id):
        c, late = people[i["customer_id"]], (today() - i["due_date"]).days
        if (area and c.area != area) or (customer_id and c.id != customer_id):
            continue
        r = out.setdefault(c.id, {"customer": c, "not_due": Decimal(0), "buckets": [Decimal(0)] * 4})
        if late <= 0:
            r["not_due"] += i["open"]
        else:
            r["buckets"][next(k for k, (_, hi) in enumerate(BUCKETS) if hi is None or late <= hi)] += i["open"]
    return sorted((r for r in out.values() if any(r["buckets"])), key=lambda r: -sum(r["buckets"]))


def aging(db, tenant, lang, area=None, customer_id=None, **_) -> bytes:
    d = t("l.days", lang)
    cols = [(t("l.customer", lang), "text"), (t("l.phone", lang), "text"), (t("l.area", lang), "text"), (t("l.not_due", lang), "sum"),
            (f"0–15 {d}", "sum"), (f"16–30 {d}", "sum"), (f"31–60 {d}", "sum"), (f"60+ {d}", "sum"), (t("l.overdue", lang), "sum")]
    data = [[cname(r["customer"], lang), (r["customer"].phone_e164 or "").replace("+880", "0"), r["customer"].area, r["not_due"],
             *r["buckets"], f"=SUM(E{i}:H{i})"] for i, r in enumerate(aging_rows(db, tenant.id, area, customer_id), 7)]
    wb = book()
    ws = sheet(wb, "Aging", t("r.aging", lang), tenant, lang, f"{t('l.date', lang)}: {today():%d-%m-%Y}", cols,
               [r[:-1] + [None] for r in data])
    for i, r in enumerate(data, 7):
        ws.cell(i, 9, r[-1]).number_format = MONEY
    ws.column_dimensions["I"].width = 18
    return save(wb)
