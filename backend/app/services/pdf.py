"""Bilingual challan, receipt and statement PDFs. The bundled Bengali font makes output the same everywhere."""
from html import escape as h
from pathlib import Path
from sqlalchemy.orm import Session
from weasyprint import HTML
from weasyprint.text.fonts import FontConfiguration
from ..config import settings
from ..i18n import t, taka, num
from ..models import Customer, Tenant, Transaction
from ..util import today
from . import accounting as acc
from .reports import cname, describe, period

ASSETS = Path(__file__).resolve().parents[1] / "assets"
CSS = """
@font-face { font-family: KK; src: url(fonts/NotoSansBengali.ttf); font-weight: 100 900 }
@page { size: A5; margin: 12mm; @bottom-center { content: counter(page) " / " counter(pages); font-size: 8pt; color: #777 } }
body { font-family: KK, 'Noto Sans', 'Helvetica Neue', Arial, sans-serif; font-size: 9.5pt; color: #1c2a28 }
header { border-bottom: 2px solid #0f766e; padding-bottom: 6px; margin-bottom: 10px; text-align: center }
h1 { font-size: 16pt; margin: 0; color: #0f766e } h2 { font-size: 12pt; margin: 10px 0 6px; text-align: center }
.muted { color: #5b6b68; font-size: 8.5pt } .meta { width: 100%; margin-bottom: 8px } .meta td { padding: 2px 0; vertical-align: top }
table.grid { width: 100%; border-collapse: collapse } .grid th { background: #0f766e; color: #fff; padding: 5px; text-align: left; font-size: 8.5pt }
.grid td { padding: 5px; border-bottom: 1px solid #d9e2e0 } .r { text-align: right !important; white-space: nowrap }
.tot { margin-left: auto; margin-top: 8px; width: 65% } .tot td { padding: 3px 5px } .big td { font-weight: 700; font-size: 11pt; border-top: 1px solid #1c2a28 }
.sign { width: 100%; margin-top: 44px } .sign td { width: 50%; text-align: center } .sign span { border-top: 1px solid #555; padding: 3px 14px }
.void { color: #b91c1c; border: 2px solid #b91c1c; text-align: center; font-weight: 700; padding: 3px; margin-bottom: 8px }
"""


def render(body: str, landscape=False) -> bytes:
    css = CSS + ("@page { size: A4 landscape }" if landscape else "")
    return HTML(string=f"<html><head><style>{css}</style></head><body>{body}</body></html>",
                base_url=str(ASSETS) + "/").write_pdf(font_config=FontConfiguration())


def head(tn: Tenant, title: str, lang: str) -> str:
    a, b = (tn.name_bn or tn.name, tn.name) if lang == "bn" else (tn.name, tn.name_bn)
    return (f"<header><h1>{h(a)}</h1><div class=muted>{h(b if b != a else '')}</div>"
            f"<div class=muted>{h(tn.address)} {h(tn.phone)}</div></header><h2>{h(title)}</h2>")


def voucher(db: Session, tx: Transaction, lang: str) -> bytes:
    tn, c = db.get(Tenant, tx.tenant_id), tx.customer
    L = lambda k: h(t("l." + k, lang))  # noqa: E731
    doc = {"CREDIT_SALE": "challan", "CASH_SALE": "challan", "PAYMENT_RECEIVED": "receipt", "STOCK_IN": "stock_in",
           "REVERSAL": "reversal", "OPENING_BALANCE": "opening"}[tx.type]
    b = head(tn, t("doc." + doc, lang), lang)
    if tx.status != "POSTED":
        b += f"<div class=void>{h(t('status.' + tx.status, lang))}</div>"
    who = h(cname(c, lang)) if c else L("walk_in")
    b += (f"<table class=meta><tr><td><b>{L('customer')}:</b> {who}<br>{h(c.company_name) if c else ''}<br>"
          f"{h(c.area) if c else ''} {h(c.phone_e164 or '') if c else ''}</td>" if tx.type != "STOCK_IN" else "<table class=meta><tr><td></td>")
    b += f"<td class=r><b>{L('voucher')}:</b> {h(tx.voucher_no or '-')}<br><b>{L('date')}:</b> {tx.entry_date:%d-%m-%Y}</td></tr></table>"
    rows = []
    if tx.product:
        money = tx.gross_amount > 0
        b += (f"<table class=grid><tr><th>{L('product')}<th class=r>{L('bags')}<th class=r>{L('weight')}"
              + (f"<th class=r>{L('rate')}<th class=r>{L('amount')}" if money else "") + "</tr>"
              f"<tr><td>{h(tx.product.label)}<td class=r>{num(tx.qty_units)}<td class=r>{num(tx.weight_lbs)}"
              + (f"<td class=r>{taka(tx.rate_per_lb)}<td class=r>{taka(tx.gross_amount)}" if money else "") + "</tr></table>")
        if money:
            rows = [("gross", tx.gross_amount), ("paid", tx.paid_now_amount), ("due", tx.due_amount)]
    else:
        rows = [("amount", tx.gross_amount)]
    b += "<table class=tot>" + "".join(f"<tr class={'big' if i == len(rows) - 1 else ''}><td>{L(k)}<td class=r>{taka(v)}</tr>" for i, (k, v) in enumerate(rows))
    if tx.payment_method:
        extra = f" #{h(tx.cheque_number)}" if tx.cheque_number else ""
        extra += f" ({tx.cheque_date:%d-%m-%Y})" if tx.cheque_date else ""
        b += f"<tr><td>{L('method')}<td class=r>{h(t('method.' + tx.payment_method, lang))}{extra}</tr>"
    if tx.due_date and tx.type == "CREDIT_SALE":
        b += f"<tr><td>{L('due_date')}<td class=r>{tx.due_date:%d-%m-%Y}</tr>"
    if c:
        b += f"<tr class=big><td>{L('balance_after')}<td class=r>{taka(acc.customer_summary(db, tx.tenant_id, c.id)['remaining'])}</tr>"
    b += "</table>"
    if tx.notes:
        b += f"<p><b>{L('notes')}:</b> {h(tx.notes)}</p>"
    b += f"<table class=sign><tr><td><span>{L('receiver')}</span><td><span>{L('signature')}</span></tr></table>"
    return render(b)


def voucher_file(db: Session, tx: Transaction, lang: str) -> Path:
    """Regenerated on every call so the status and balance on it are current."""
    folder = settings.storage_dir / str(tx.tenant_id)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{tx.voucher_no or tx.id}_{lang}.pdf"
    path.write_bytes(voucher(db, tx, lang))
    tx.pdf_path = str(path.relative_to(settings.storage_dir))
    return path


def statement(db: Session, tn: Tenant, c: Customer, lang: str, d1=None, d2=None) -> bytes:
    L = lambda k: h(t("l." + k, lang))  # noqa: E731
    s, (before, rows) = acc.customer_summary(db, tn.id, c.id), acc.ledger(db, tn.id, c.id, d1, d2)
    b = head(tn, t("doc.statement", lang), lang)
    b += (f"<table class=meta><tr><td><b>{h(cname(c, lang))}</b><br>{h(c.company_name)} {h(c.area)} {h(c.phone_e164 or '')}"
          f"<td class=r>{L('period')}: {h(period(d1, d2, lang))}<br><b>{L('remaining')}: {taka(s['remaining'])}</b><br>"
          f"{L('overdue')}: {taka(s['overdue'])}</tr></table><table class=grid><thead><tr>")
    b += "".join(f"<th{' class=r' if r else ''}>{L(k)}" for k, r in (("date", 0), ("voucher", 0), ("description", 0), ("bags", 1),
                 ("rate", 1), ("debit", 1), ("credit", 1), ("running", 1), ("method", 0))) + "</tr></thead>"
    if before:
        b += f"<tr><td><td><td>{L('opening_row')}<td><td><td><td><td class=r>{taka(before)}<td></tr>"
    for r in rows:
        sale = r["entry_type"] == "SALE"
        m = h(t("method." + r["payment_method"], lang)) if r["payment_method"] and r["entry_type"] == "PAYMENT" else ""
        b += (f"<tr><td>{r['entry_date']:%d-%m-%Y}<td>{h(r['voucher_no'] or '')}<td>{h(describe(r, lang))}"
              f"<td class=r>{num(r['qty_units']) if sale else ''}<td class=r>{num(r['rate_per_lb']) if sale else ''}"
              f"<td class=r>{num(r['debit']) if r['debit'] else ''}<td class=r>{num(r['credit']) if r['credit'] else ''}"
              f"<td class=r>{taka(r['balance'])}<td>{m}</tr>")
    return render(b + f"</table><p class=muted>{L('printed')}: {today():%d-%m-%Y}</p>", landscape=True)
