from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from decimal import Decimal as D
import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from app.db import SessionLocal
from app.i18n import AppError, num
from app.models import Product, User
from app.services import accounting as a
from app.services.accounting import Entry
from app.util import normalize_phone, today


def sale(w, qty=20, rate=338, paid=0, days=15, **kw):
    return Entry("CREDIT_SALE", w.customer.id, w.product.id, D(qty), D(rate), paid_now_amount=D(paid),
                 payment_term_days=days, **kw)


def summ(db, w):
    return a.customer_summary(db, w.tenant.id, w.customer.id)


def check_items(db, w):
    """Open items must always explain the ledger balance."""
    s = summ(db, w)
    if s["remaining"] >= 0:
        assert sum(i["open"] for i in a.open_items(db, w.tenant.id)) == s["remaining"]


def test_sale_math_and_partial_payment(db, w):
    tx = a.create(db, w.owner, sale(w, paid=200000))
    assert (tx.weight_lbs, tx.gross_amount, tx.due_amount) == (D(2000), D(676000), D(476000))
    assert tx.due_date == today() + timedelta(days=15) and tx.status == "POSTED"
    a.create(db, w.owner, Entry("PAYMENT_RECEIVED", w.customer.id, amount=D("76000.50")))
    s = summ(db, w)
    assert (s["total_sales"], s["total_received"], s["remaining"]) == (D(676000), D("276000.50"), D("399999.50"))
    assert db.get(Product, w.product.id).current_stock_units == 80
    check_items(db, w)


def test_opening_balance_counted_once(db, w):
    w.customer.opening_balance = D(50000)
    a.post_opening(db, w.customer, w.owner)
    assert summ(db, w)["remaining"] == D(50000)
    check_items(db, w)


def test_advance_opening(db, w):
    w.customer.opening_balance = D(-1000)
    a.post_opening(db, w.customer, w.owner)
    a.create(db, w.owner, sale(w, 1, 100))
    assert summ(db, w)["remaining"] == D(9000)
    check_items(db, w)


def test_threshold(db, w):
    small = a.create(db, w.manager, sale(w, 1, 500))  # exactly 50,000
    assert small.status == "POSTED"
    big = a.create(db, w.manager, sale(w))
    assert big.status == "PENDING_OWNER_APPROVAL" and big.voucher_no is None
    assert summ(db, w)["remaining"] == D(50000)
    with pytest.raises(AppError):
        a.approve(db, w.manager, big.id)
    a.approve(db, w.owner, big.id)
    assert summ(db, w)["remaining"] == D(726000)
    with pytest.raises(AppError):
        a.approve(db, w.owner, big.id)
    pay = a.create(db, w.manager, Entry("PAYMENT_RECEIVED", w.customer.id, amount=D(60000)))
    assert a.reject(db, w.owner, pay.id).status == "CANCELLED"
    assert summ(db, w)["total_received"] == 0


def test_reversal_restores_everything(db, w):
    tx = a.create(db, w.owner, sale(w, paid=1000))
    a.reverse(db, w.owner, tx.id, "wrong")
    s = summ(db, w)
    assert (s["remaining"], s["total_sales"], s["total_received"], s["overdue"]) == (0, 0, 0, 0)
    assert db.get(Product, w.product.id).current_stock_units == 100
    with pytest.raises(AppError):
        a.reverse(db, w.owner, tx.id)
    check_items(db, w)


def test_reverse_stock_in_already_sold(db, w):
    s = a.create(db, w.godown, Entry("STOCK_IN", product_id=w.product.id, qty_units=D(10)))
    a.create(db, w.owner, sale(w, 105))
    with pytest.raises(AppError) as e:
        a.reverse(db, w.owner, s.id)
    assert e.value.code == "stock_reverse"


def test_oldest_due_paid_first(db, w):
    a.create(db, w.owner, sale(w, 1, 100, days=0, entry_date=today() - timedelta(days=40)))
    a.create(db, w.owner, sale(w, 1, 200, days=60))
    assert summ(db, w)["overdue"] == D(10000)
    a.create(db, w.owner, Entry("PAYMENT_RECEIVED", w.customer.id, amount=D(4000)))
    assert summ(db, w)["overdue"] == D(6000)
    check_items(db, w)


def test_validation_and_roles(db, w):
    for bad in (sale(w, 0), sale(w, 1, 0), sale(w, 1, 1, paid=101), sale(w, 1, 1, paid=-1)):
        with pytest.raises(AppError):
            a.create(db, w.owner, bad)
    with pytest.raises(AppError):
        a.create(db, w.godown, sale(w))
    with pytest.raises(AppError) as e:
        a.create(db, w.owner, sale(w, 101))
    assert e.value.code == "stock"


def test_ledger_is_append_only(db, w):
    a.create(db, w.owner, sale(w))
    db.commit()
    for sql in ("UPDATE customer_ledger_entries SET debit = 1", "DELETE FROM customer_ledger_entries"):
        with pytest.raises(DBAPIError):
            db.execute(text(sql))
        db.rollback()


def test_parallel_sales_never_oversell(db, w):
    def go(_):
        with SessionLocal() as s:
            try:
                tx = a.create(s, s.get(User, w.owner.id), sale(w, 30, 1))
                s.commit()
                return tx.voucher_no
            except AppError:
                return None
    with ThreadPoolExecutor(6) as ex:
        got = [v for v in ex.map(go, range(6)) if v]
    db.expire_all()
    assert len(got) == len(set(got)) == 3
    assert db.get(Product, w.product.id).current_stock_units == 10


def test_phone_and_number_format():
    for p in ("01711223344", "8801711223344", "+8801711223344", "01711-223344", "০১৭১১২২৩৩৪৪", "1711223344"):
        assert normalize_phone(p) == "+8801711223344"
    for p in ("0171122334", "01211223344", "", "abc", "+911711223344"):
        with pytest.raises(AppError):
            normalize_phone(p)
    assert (num(676000), num("1234567.5"), num(999), num(-50000)) == ("6,76,000", "12,34,567.50", "999", "-50,000")
