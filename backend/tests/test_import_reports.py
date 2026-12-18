import io
from datetime import timedelta
from decimal import Decimal as D
from openpyxl import load_workbook
from pypdf import PdfReader
import pytest
from app.i18n import AppError
from app.models import Customer
from app.services import accounting as a, importer as im, pdf, reports
from app.services.accounting import Entry
from app.util import today

CSV = ("Name,Name (Bangla),Phone,Company,Area,Credit Limit,Payment Terms Days,Opening Balance,Notes\n"
       "Karim Knit,করিম,01711223344,,BSCIC,\"3,00,000\",30,120000,\n"
       "Rifat Textile,,01811000001,,Panchabati,0,15,999,\n"
       "Bad Phone,,12345,,X,0,15,0,\n"
       "Bad Money,,01711223355,,X,0,15,abc,\n"
       "Twice,,8801711223344,,X,0,15,0,\n"
       "=cmd(),,01911223344,,,0,15,0,\n").encode()


def test_preview_then_commit(db, w):
    p = im.validate(db, w.tenant.id, im.read_rows("a.csv", CSV))
    assert [r["status"] for r in p["rows"]] == ["valid", "warning", "error", "error", "error", "warning"]
    assert db.query(Customer).count() == 1  # preview writes nothing
    res = im.commit(db, w.owner, p["rows"], {})
    assert (res["created"], res["updated"], res["skipped"], len(res["failed"])) == (2, 0, 1, 3)
    k = db.query(Customer).filter_by(name="Karim Knit").one()
    assert k.phone_e164 == "+8801711223344" and k.credit_limit == D(300000)
    assert a.customer_summary(db, w.tenant.id, k.id)["remaining"] == D(120000)
    again = im.commit(db, w.owner, p["rows"], {"3": "update"})
    assert (again["created"], again["updated"], again["skipped"]) == (0, 1, 2)
    db.refresh(w.customer)
    assert w.customer.area == "Panchabati"
    assert a.customer_summary(db, w.tenant.id, w.customer.id)["remaining"] == 0  # history untouched
    assert b"'=cmd" not in im.error_csv(res["failed"], "en")


@pytest.mark.parametrize("lang", ["bn", "en"])
def test_template_roundtrip(db, w, lang):
    for fmt in ("xlsx", "csv"):
        p = im.validate(db, w.tenant.id, im.read_rows("t." + fmt, im.template(fmt, lang)))
        assert p["counts"] == {"valid": 2, "warning": 0, "error": 0} or p["rows"][0]["duplicate_name"]
        assert p["rows"][0]["data"]["opening"] == "120000.00"


def test_bad_files():
    for name, data, code in (("a.exe", b"x", "file_type"), ("a.xlsx", b"x", "file_read"), ("a.csv", b"foo\n1", "no_name_col"),
                             ("a.csv", b"x" * (im.MAX_BYTES + 1), "file_big")):
        with pytest.raises(AppError) as e:
            im.read_rows(name, data)
        assert e.value.code == code


def fill(db, w):
    w.customer.name = "=HYPERLINK(1)"
    a.create(db, w.owner, Entry("CREDIT_SALE", w.customer.id, w.product.id, D(10), D(100), paid_now_amount=D(20000),
                                payment_term_days=5, entry_date=today() - timedelta(days=30)))
    tx = a.create(db, w.owner, Entry("PAYMENT_RECEIVED", w.customer.id, amount=D(5000), payment_method="BKASH"))
    db.commit()
    return tx


@pytest.mark.parametrize("lang", ["bn", "en"])
def test_reports(db, w, lang):
    fill(db, w)
    books = {"sum": reports.customer_summary(db, w.tenant, lang), "st": reports.statement(db, w.tenant, w.customer, lang),
             "reg": reports.register(db, w.tenant, lang), "age": reports.aging(db, w.tenant, lang)}
    wbs = {k: load_workbook(io.BytesIO(v)) for k, v in books.items()}
    s = wbs["sum"].worksheets[0]
    assert s["G8"].value == "=SUM(G7:G7)" and s["G7"].value == 75000 and s.freeze_panes == "B7"
    assert len(wbs["reg"].worksheets) == 4
    assert wbs["age"].worksheets[0]["F7"].value == 75000  # 25 days late
    if lang == "en":
        assert s["A7"].value == "'=HYPERLINK(1)"


@pytest.mark.parametrize("lang", ["bn", "en"])
def test_pdfs(db, w, lang):
    tx = fill(db, w)
    txt = PdfReader(pdf.voucher_file(db, tx, lang)).pages[0].extract_text()
    assert tx.voucher_no in txt and "5,000" in txt
    assert pdf.statement(db, w.tenant, w.customer, lang).startswith(b"%PDF")
