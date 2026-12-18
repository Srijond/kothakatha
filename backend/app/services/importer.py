"""Customer bulk import: parse -> validate (no writes) -> commit (one transaction)."""
import csv
import io
from decimal import Decimal, InvalidOperation
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill
from rapidfuzz import fuzz
from sqlalchemy import select
from sqlalchemy.orm import Session
from ..i18n import AppError, t
from ..models import Customer, Tenant, User
from ..util import BN_DIGITS, normalize_phone, ser
from . import accounting as acc

MAX_BYTES = 5 * 1024 * 1024
MAX_ROWS = 5000
FIELDS = ["name", "name_bn", "phone", "company", "area", "credit_limit", "terms", "opening", "notes"]
ALIASES = {
    "name": ["name", "customer", "customer name", "party", "নাম", "কাস্টমার"],
    "name_bn": ["name (bangla)", "name bangla", "name_bn", "bangla name", "নাম বাংলা", "বাংলা নাম"],
    "phone": ["phone", "mobile", "phone number", "ফোন", "মোবাইল"],
    "company": ["company", "company name", "প্রতিষ্ঠান"], "area": ["area", "এলাকা", "address"],
    "credit_limit": ["credit limit", "credit_limit", "limit", "বাকির সীমা"],
    "terms": ["payment terms days", "payment terms", "terms", "কত দিনের বাকি"],
    "opening": ["opening balance", "opening_balance", "opening", "আগের বাকি", "previous due"],
    "notes": ["notes", "note", "নোট"],
}
HEADER = {a: f for f, names in ALIASES.items() for a in names}
for _f in FIELDS:
    for _l in ("bn", "en"):
        HEADER[t("i." + _f, _l).lower()] = _f
DANGER = ("=", "+", "-", "@", "\t", "\r")


def safe(v):
    """Stop user text from running as a spreadsheet formula."""
    return "'" + v if isinstance(v, str) and v.startswith(DANGER) else v


def template(fmt: str, lang: str) -> bytes:
    rows = [[t("i." + f, lang) for f in FIELDS],
            ["Rifat Textile", "রিফাত টেক্সটাইল", "01711223344", "Rifat Textile Ltd", "Fatullah", 500000, 15, 120000, ""],
            ["Karim Knitting", "করিম নিটিং", "01811223344", "", "BSCIC", 300000, 30, 0, "Pays by cheque"]]
    if fmt == "csv":
        out = io.StringIO()
        csv.writer(out).writerows(rows)
        return out.getvalue().encode("utf-8-sig")
    wb = Workbook()
    ws = wb.active
    ws.title = "Customers"
    for r in rows:
        ws.append(r)
    for c in ws[1]:
        c.font, c.fill = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor="0F766E")
        ws.column_dimensions[c.column_letter].width = max(16, len(str(c.value)) + 4)
    for r in range(2, 1001):
        ws.cell(r, 3).number_format = "@"  # keep the leading 0 of phone numbers
    ws.freeze_panes = "A2"
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def read_rows(filename: str, data: bytes) -> list[dict]:
    if len(data) > MAX_BYTES:
        raise AppError("file_big", 413, mb=5)
    ext = filename.lower().rsplit(".", 1)[-1]
    try:
        if ext == "xlsx":
            if not data.startswith(b"PK"):
                raise AppError("file_read")
            ws = load_workbook(io.BytesIO(data), read_only=True, data_only=True).active
            grid = []
            for r in ws.iter_rows(values_only=True, max_row=MAX_ROWS + 50):
                grid.append(["" if v is None else v for v in r])
        elif ext == "csv":
            grid = list(csv.reader(io.StringIO(data.decode("utf-8-sig"))))[:MAX_ROWS + 50]
        else:
            raise AppError("file_type")
    except AppError:
        raise
    except Exception:
        raise AppError("file_read")
    grid = [(i, r) for i, r in enumerate(grid, 1) if any(str(v).strip() for v in r)]
    if not grid:
        raise AppError("file_read")
    cols = {i: HEADER[k] for i, h in enumerate(grid[0][1]) if (k := str(h).strip().lower()) in HEADER}
    if "name" not in cols.values():
        raise AppError("no_name_col")
    return [{"row": n, **{f: str(r[i]).strip() if i < len(r) else "" for i, f in cols.items()}} for n, r in grid[1:MAX_ROWS + 1]]


def _number(raw: str) -> Decimal:
    s = (raw or "").translate(BN_DIGITS).replace(",", "").replace("৳", "").strip()
    if not s:
        return Decimal(0)
    d = Decimal(s)
    if not d.is_finite() or abs(d) > acc.MAX:
        raise InvalidOperation
    return acc.q(d)


def validate(db: Session, tenant_id, rows: list[dict]) -> dict:
    existing = db.scalars(select(Customer).where(Customer.tenant_id == tenant_id)).all()
    by_phone = {c.phone_e164: c for c in existing if c.phone_e164}
    seen: dict[str, int] = {}
    out = []

    def issue(key, **kw):
        kw_bn = {k: t(v, "bn") if str(v).startswith("i.") else v for k, v in kw.items()}
        kw_en = {k: t(v, "en") if str(v).startswith("i.") else v for k, v in kw.items()}
        return {"bn": t("iv." + key, "bn", **kw_bn), "en": t("iv." + key, "en", **kw_en)}

    for r in rows:
        errors, warnings, dup = [], [], None
        d = {f: r.get(f, "") for f in FIELDS}
        if not d["name"]:
            errors.append(issue("name"))
        phone = None
        if d["phone"]:
            try:
                phone = normalize_phone(d["phone"])
            except AppError:
                errors.append(issue("phone"))
        else:
            warnings.append(issue("no_phone"))
        for f in ("credit_limit", "opening", "terms"):
            try:
                n = _number(d[f]) if d[f] or f != "terms" else Decimal(15)
                if f != "opening" and n < 0:
                    errors.append(issue("negative", field="i." + f))
                if f == "terms" and (n != int(n) or n > 3650):
                    raise InvalidOperation
                d[f] = int(n) if f == "terms" else n
            except (InvalidOperation, ValueError):
                errors.append(issue("number", field="i." + f))
        if not d["area"]:
            warnings.append(issue("no_area"))
        if phone:
            if phone in seen:
                errors.append(issue("dup_file", row=seen[phone]))
            seen.setdefault(phone, r["row"])
            if phone in by_phone:
                dup = by_phone[phone]
                warnings.append(issue("dup_phone", name=dup.name))
        if not dup and d["name"]:
            best = max(existing, key=lambda c: fuzz.token_sort_ratio(c.name.lower(), d["name"].lower()), default=None)
            if best and fuzz.token_sort_ratio(best.name.lower(), d["name"].lower()) >= 88:
                dup = best
                warnings.append(issue("dup_name", name=best.name))
        d["phone"] = phone or d["phone"]
        out.append({"row": r["row"], "data": d, "errors": errors, "warnings": warnings,
                    "duplicate_id": dup.id if dup else None, "duplicate_name": dup.name if dup else None,
                    "status": "error" if errors else "warning" if warnings else "valid"})
    return ser({"rows": out, "counts": {s: sum(x["status"] == s for x in out) for s in ("valid", "warning", "error")}})


def next_code(db: Session, tenant_id) -> str:
    db.scalar(select(Tenant).where(Tenant.id == tenant_id).with_for_update(key_share=True))
    codes = db.scalars(select(Customer.code).where(Customer.tenant_id == tenant_id)).all()
    return f"C-{max([int(c[2:]) for c in codes if c.startswith('C-') and c[2:].isdigit()] or [0]) + 1:04d}"


def commit(db: Session, user: User, rows: list[dict], decisions: dict[str, str]) -> dict:
    """decisions: row number -> skip | update | create. Duplicates default to skip.

    Rows are validated again here: the browser's copy is never trusted.
    """
    raw = [{"row": r["row"], **{k: str(v) for k, v in r["data"].items()}} for r in rows[:MAX_ROWS]]
    res = {"created": 0, "updated": 0, "skipped": 0, "failed": []}
    for r in validate(db, user.tenant_id, raw)["rows"]:
        d, dup = r["data"], r["duplicate_id"]
        choice = decisions.get(str(r["row"]), "skip" if dup else "create")
        if r["errors"]:
            res["failed"].append({"row": r["row"], "data": d, "errors": r["errors"]})
            continue
        phone_taken = dup and d["phone"] and db.scalar(select(Customer.id).where(
            Customer.tenant_id == user.tenant_id, Customer.phone_e164 == d["phone"]))
        if choice == "skip" or (choice == "create" and phone_taken):
            res["skipped"] += 1
        elif choice == "update" and dup:
            c = acc.owned(db, Customer, user.tenant_id, dup)
            before = {"name": c.name, "area": c.area, "credit_limit": c.credit_limit}
            c.name = d["name"]
            c.name_bn, c.company_name = d["name_bn"] or c.name_bn, d["company"] or c.company_name
            c.area, c.notes = d["area"] or c.area, d["notes"] or c.notes
            c.phone_e164 = d["phone"] or c.phone_e164
            if Decimal(d["credit_limit"]):
                c.credit_limit = Decimal(d["credit_limit"])
            # opening balance is ledger history, so an update never touches it
            acc.audit(db, user.tenant_id, user, "customer", c.id, "IMPORT_UPDATED", before, {"name": c.name, "area": c.area})
            res["updated"] += 1
        else:
            c = Customer(tenant_id=user.tenant_id, code=next_code(db, user.tenant_id), name=d["name"], name_bn=d["name_bn"],
                         phone_e164=d["phone"] or None, company_name=d["company"], area=d["area"],
                         credit_limit=Decimal(d["credit_limit"]), default_payment_terms_days=int(d["terms"]),
                         opening_balance=Decimal(d["opening"]), notes=d["notes"])
            db.add(c)
            db.flush()
            acc.post_opening(db, c, user, "BULK_IMPORT")
            acc.audit(db, user.tenant_id, user, "customer", c.id, "IMPORT_CREATED", after={"name": c.name})
            res["created"] += 1
    return res


def error_csv(failed: list[dict], lang: str) -> bytes:
    out = io.StringIO()
    wr = csv.writer(out)
    wr.writerow([t("i.row", lang)] + [t("i." + f, lang) for f in FIELDS] + [t("i.error", lang)])
    for f in failed:
        wr.writerow([f["row"]] + [safe(str(f["data"].get(k, ""))) for k in FIELDS]
                    + ["; ".join(e["bn" if lang == "bn" else "en"] for e in f["errors"])])
    return out.getvalue().encode("utf-8-sig")
