import hashlib
import hmac
import json
from datetime import timedelta
from decimal import Decimal as D
import pytest
from app.config import settings
from app.models import Customer, OutboundMessage, PendingAction, Product, ReminderLog, Tenant, Transaction, User, WebhookEvent
from app.security import hash_password
from app.services import accounting as a, jobs, parser, pipeline
from app.services.accounting import Entry
from app.services.parser import Parsed
from app.util import today, utcnow
from .conftest import login, make_world

API = "/api/v1"
SALE = "Fatullah-r Rifat-ke Badsha 30 combed 20 bag, dor 338, 15 din baki, 2 lakh cash jama"


def last(db, user, kind=None):
    s = db.query(OutboundMessage).filter_by(to_phone=user.phone_e164)
    if kind:
        s = s.filter_by(kind=kind)
    return s.order_by(OutboundMessage.created_at.desc()).first()


def test_owner_sale_end_to_end(db, w):
    r = pipeline.handle_message(db, w.owner, text=SALE)
    assert r["computed"]["gross_amount"] == "676000.00" and r["computed"]["due_amount"] == "476000.00"
    assert db.query(Transaction).count() == 0  # nothing is written before the confirm tap
    btn = last(db, w.owner).buttons[0]["id"]
    pipeline.handle_action(db, w.owner, btn)
    tx = db.query(Transaction).one()
    assert tx.status == "POSTED" and tx.source == "WHATSAPP_TEXT" and tx.pdf_path
    assert last(db, w.owner, "document")
    pipeline.handle_action(db, w.owner, btn)  # double tap
    assert db.query(Transaction).count() == 1


def test_manager_needs_owner(db, w):
    pipeline.handle_message(db, w.manager, text=SALE)
    pipeline.handle_action(db, w.manager, last(db, w.manager).buttons[0]["id"])
    tx = db.query(Transaction).one()
    assert tx.status == "PENDING_OWNER_APPROVAL"
    ok = last(db, w.owner, "buttons").buttons[0]["id"]
    pipeline.handle_action(db, w.manager, ok)  # manager cannot press the owner's button
    db.refresh(tx)
    assert tx.status == "PENDING_OWNER_APPROVAL"
    pipeline.handle_action(db, w.owner, ok)
    db.refresh(tx)
    assert tx.status == "POSTED" and tx.approved_by == w.owner.id and last(db, w.manager, "document")


def test_dashboard_reject_reaches_whatsapp(db, w, client):
    pipeline.handle_message(db, w.manager, text=SALE)
    pipeline.handle_action(db, w.manager, last(db, w.manager).buttons[0]["id"])
    tx = db.query(Transaction).one()
    assert login(client, w.manager).post(f"{API}/transactions/{tx.id}/reject").status_code == 403
    assert login(client, w.owner).post(f"{API}/transactions/{tx.id}/reject").json()["status"] == "CANCELLED"
    db.expire_all()
    assert "rejected" in last(db, w.manager).body and db.query(PendingAction).one().action_state == "CANCELLED"


def test_expiry_and_other_users_button(db, w):
    pipeline.handle_message(db, w.owner, text=SALE)
    btn = last(db, w.owner).buttons[0]["id"]
    pipeline.handle_action(db, w.manager, btn)
    assert db.query(Transaction).count() == 0
    db.query(PendingAction).update({"expires_at": utcnow() - timedelta(minutes=1)})
    db.commit()
    pipeline.handle_action(db, w.owner, btn)
    assert db.query(Transaction).count() == 0 and "expired" in last(db, w.owner).body


def test_ambiguous_party_asks(db, w):
    db.add(Customer(tenant_id=w.tenant.id, code="C2", name="Rifat Knitting", area="BSCIC"))
    db.commit()
    pipeline.handle_message(db, w.owner, text="Rifat 50 hajar taka joma dise")
    m = last(db, w.owner)
    assert len(m.buttons) == 2 and m.buttons[0]["id"].startswith("party:")
    pipeline.handle_action(db, w.owner, next(b["id"] for b in m.buttons if b["title"] == "Rifat Knitting"))
    pipeline.handle_action(db, w.owner, last(db, w.owner).buttons[0]["id"])
    tx = db.query(Transaction).one()
    assert tx.gross_amount == D(50000) and tx.customer.name == "Rifat Knitting"


@pytest.mark.parametrize("text,want", [
    ("Rifat ke Badsha 30 combed 20 bag na sorry 25 bag dor 338 ponero din baki", dict(intent="CREDIT_SALE", qty_units=25, payment_term_days=15)),
    ("রিফাত কে বাদশা ৩০ কম্বড ২০ বস্তা দর ৩৩৮ ১৫ দিন বাকি", dict(intent="CREDIT_SALE", qty_units=20, rate_per_lb=338, payment_term_days=15)),
    ("রিফাত ২ লাখ টাকা জমা দিছে বিকাশ", dict(intent="PAYMENT_RECEIVED", total_amount_override=200000, payment_method="BKASH")),
    ("Rifat duilakh taka joma dise", dict(intent="PAYMENT_RECEIVED", total_amount_override=200000)),
    ("Rifat-er baki koto?", dict(intent="CHECK_BALANCE", party_query="rifat")),
    ("রিফাতের বাকি কত?", dict(intent="CHECK_BALANCE", party_query="রিফাত")),
    ("Badsha 30 stock koto?", dict(intent="CHECK_STOCK", brand="Badsha")),
    ("Badsha 30 combed 50 bag asche", dict(intent="STOCK_IN", qty_units=50)),
    ("kemon achen", dict(intent="UNKNOWN")),
])
def test_demo_parser(db, w, text, want):
    got = parser.parse(text, None, None, [w.customer], [w.product]).model_dump()
    assert {k: got[k] for k in want} == want


def test_voice_path_with_fake_ai(db, w, monkeypatch):
    monkeypatch.setattr(parser, "parse", lambda *x: Parsed(intent="PAYMENT_RECEIVED", party_query="Rifat", total_amount_override=1000, confidence=.9, transcript="x"))
    pipeline.handle_message(db, w.owner, audio=b"x", mime="audio/ogg")
    pipeline.handle_action(db, w.owner, last(db, w.owner).buttons[0]["id"])
    assert db.query(Transaction).one().source == "WHATSAPP_VOICE"


def test_queries_and_godown_limits(db, w):
    pipeline.handle_message(db, w.owner, text="Rifat-er baki koto?")
    assert "Rifat Textile" in last(db, w.owner).body
    pipeline.handle_message(db, w.godown, text="Rifat-er baki koto?")
    assert "not allowed" in last(db, w.godown).body
    pipeline.handle_message(db, w.godown, text="Badsha 30 stock koto")
    assert "100 bags" in last(db, w.godown).body


def hook(client, wamid, phone, text="Rifat-er baki koto?", secret="s3cret"):
    body = json.dumps({"entry": [{"changes": [{"value": {"messages": [{"id": wamid, "from": phone, "type": "text", "text": {"body": text}}]}}]}]}).encode()
    sig = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return client.post(f"{API}/webhooks/whatsapp", content=body, headers={"x-hub-signature-256": sig})


def test_webhook_signature_replay_unregistered(db, w, client, monkeypatch):
    monkeypatch.setattr(settings, "meta_app_secret", "s3cret")
    monkeypatch.setattr(settings, "meta_webhook_verify_token", "vt")
    q = {"hub.mode": "subscribe", "hub.verify_token": "vt", "hub.challenge": "42"}
    assert client.get(f"{API}/webhooks/whatsapp", params=q).text == "42"
    assert client.get(f"{API}/webhooks/whatsapp", params={**q, "hub.verify_token": "no"}).status_code == 403
    assert hook(client, "m1", w.owner.phone_e164[1:], secret="wrong").status_code == 403
    for _ in range(3):
        assert hook(client, "m1", w.owner.phone_e164[1:]).status_code == 200
    assert db.query(WebhookEvent).one().status == "DONE" and db.query(OutboundMessage).count() == 1
    hook(client, "m2", "8801999999999")
    assert "not registered" in db.query(OutboundMessage).filter_by(to_phone="+8801999999999").one().body


def test_tenant_isolation(db, w, client):
    o = make_world(db, 2)
    c = login(client, w.owner)
    for path in (f"customers/{o.customer.id}", f"customers/{o.customer.id}/ledger", f"reports/customer-statement/{o.customer.id}.xlsx"):
        assert c.get(f"{API}/{path}").status_code == 404
    assert len(c.get(f"{API}/customers").json()) == 1
    r = c.post(f"{API}/transactions", json={"type": "PAYMENT_RECEIVED", "customer_id": str(o.customer.id), "amount": "10"})
    assert r.status_code == 404
    assert c.patch(f"{API}/users/{o.manager.id}", json={"role": "OWNER"}).status_code == 404


def test_roles_over_http(db, w, client):
    assert client.get(f"{API}/customers").status_code == 401
    g = login(client, w.godown)
    assert g.get(f"{API}/customers").status_code == 403
    assert "default_rate_per_lb" not in g.get(f"{API}/products").json()[0]
    m = login(client, w.manager)
    assert m.get(f"{API}/settings").status_code == 403
    assert m.post(f"{API}/customers", json={"name": "X", "opening_balance": "999999"}).status_code == 403
    assert m.get(f"{API}/admin/tenants").status_code == 403


def test_super_admin(db, w, client):
    s = User(full_name="Root", phone_e164="+8801700000000", role="SUPER_ADMIN", password_hash=hash_password("rootroot1"))
    db.add(s)
    db.commit()
    c = login(client, s)
    assert c.get(f"{API}/customers").status_code == 403  # no access to company accounts
    r = c.post(f"{API}/admin/tenants", json={"name": "New", "owner_name": "N", "owner_phone": "01722222222", "owner_password": "newowner1"})
    assert r.status_code == 201 and len(c.get(f"{API}/admin/tenants").json()) == 2
    del client.headers["authorization"]
    L = {"login": "01722222222", "password": "newowner1"}
    assert client.post(f"{API}/auth/login", json=L).status_code == 200
    login(client, s).patch(f"{API}/admin/tenants/{r.json()['id']}", json={"is_active": False})
    assert client.post(f"{API}/auth/login", json=L).status_code == 403


def test_http_flow(db, w, client):
    c = login(client, w.owner)
    r = c.post(f"{API}/transactions", json={"type": "CREDIT_SALE", "customer_id": str(w.customer.id), "product_id": str(w.product.id),
                                          "qty_units": "2", "rate_per_lb": "338.50", "paid_now_amount": "700"})
    assert r.status_code == 201 and r.json()["due_amount"] == "67000.00"
    s = c.get(f"{API}/dashboard/summary").json()
    assert (s["sales"], s["received"], s["remaining"]) == ("67700.00", "700.00", "67000.00")
    for p in ("dashboard/charts", "dashboard/pending-approvals", "transactions", "settings", "users", f"customers/{w.customer.id}/reminder",
              f"transactions/{r.json()['id']}/pdf", f"customers/{w.customer.id}/statement.pdf", "reports/customer-summary.xlsx?date_from=2020-01-01",
              "reports/sales-collection.xlsx?area=Fatullah", "reports/overdue-aging.xlsx", "customers/import/template"):
        assert c.get(f"{API}/{p}").status_code == 200, p
    assert c.post(f"{API}/customers/{w.customer.id}/reminder").json()["status"] == "MOCK_SENT"
    rev = c.post(f"{API}/transactions/{r.json()['id']}/reverse", json={"reason": "x"})
    assert rev.status_code == 200 and c.get(f"{API}/dashboard/summary").json()["remaining"] == "0.00"
    bad = c.post(f"{API}/transactions", json={"type": "CHEQUE"})
    assert bad.status_code == 422 and bad.json()["bn"]


def test_reminders_once_a_day_and_digest(db, w):
    a.create(db, w.owner, Entry("CREDIT_SALE", w.customer.id, w.product.id, D(1), D(10), payment_term_days=1))
    db.commit()
    assert jobs.remind_tenant(db, w.tenant) == 1 and jobs.remind_tenant(db, w.tenant) == 0
    assert db.query(ReminderLog).one().amount_due == D(1000)
    assert jobs.digest_tenant(db, w.tenant) == 1 and "1,000" in last(db, w.owner).body
