"""Demo data. Run: uv run python -m app.seed          (does nothing if already seeded)
                   uv run python -m app.seed --reset  (deletes ALL data, then seeds again)"""
import random
import sys
from datetime import timedelta
from decimal import Decimal as D
from sqlalchemy import select, text
from .config import settings
from .db import Base, SessionLocal
from .models import Customer, Product, Tenant, User
from .security import hash_password
from .services import accounting as acc
from .services.accounting import Entry
from .util import today

PASSWORD = "demo1234"
PRODUCTS = [("Badsha", "30/1 Combed", 338, 900), ("Square", "30/1 Carded", 312, 700), ("Maksons", "28/1 Slub", 325, 260),
            ("Envoy", "26/1 Combed", 330, 420), ("Matin", "34/1 Mélange", 365, 150), ("Noman", "30/1 Ring Spun", 318, 480)]
CUSTOMERS = [  # name, bangla, company, area, limit, terms, opening
    ("Rifat Textile", "রিফাত টেক্সটাইল", "Rifat Textile Mills", "Fatullah", 2500000, 15, 120000),
    ("Karim Knitting", "করিম নিটিং", "Karim Knit Composite", "BSCIC", 2000000, 30, 85000),
    ("Bismillah Hosiery", "বিসমিল্লাহ হোসিয়ারি", "Bismillah Hosiery", "Panchabati", 1500000, 15, 0),
    ("Shapla Fabrics", "শাপলা ফেব্রিক্স", "Shapla Fabrics Ltd", "Siddhirganj", 3000000, 30, 240000),
    ("Al-Amin Knitwear", "আল-আমিন নিটওয়্যার", "Al-Amin Knitwear", "Fatullah", 1200000, 15, 0),
    ("Jamuna Dyeing", "যমুনা ডাইং", "Jamuna Dyeing & Knitting", "BSCIC", 2500000, 45, 310000),
    ("Sonali Garments", "সোনালী গার্মেন্টস", "Sonali Garments", "Panchabati", 1800000, 15, 60000),
    ("Haji Salam Traders", "হাজী সালাম ট্রেডার্স", "Haji Salam Traders", "Siddhirganj", 1000000, 7, 45000),
    ("Padma Composite", "পদ্মা কম্পোজিট", "Padma Composite Mills", "Fatullah", 3500000, 30, 0),
    ("Nasir Yarn House", "নাসির ইয়ার্ন হাউস", "Nasir Yarn House", "BSCIC", 1500000, 15, 150000),
    ("Meghna Knit", "মেঘনা নিট", "Meghna Knit Fashion", "Panchabati", 2200000, 30, 0),
    ("Rupali Textile", "রূপালী টেক্সটাইল", "Rupali Textile", "Siddhirganj", 1600000, 15, 95000)]


def run(reset=False):
    rnd = random.Random(7)  # same data every time
    with SessionLocal() as db:
        if reset:
            db.execute(text("TRUNCATE " + ",".join(t.name for t in Base.metadata.sorted_tables) + " CASCADE"))
        elif db.scalar(select(Tenant.id).limit(1)):
            print("Already seeded. Use --reset to delete everything and start again.")
            return
        pw = hash_password(PASSWORD)
        db.add(User(full_name="Super Admin", phone_e164="+8801700000000", email="admin@kothakhata.local", password_hash=pw, role="SUPER_ADMIN"))
        tn = Tenant(name="Mahbub Yarn Trading", name_bn="মাহবুব ইয়ার্ন ট্রেডিং", address="S.M. Maleh Road, Tanbazar, Narayanganj",
                    phone="01711000001", last_digest_on=today())
        db.add(tn)
        db.flush()
        owner = User(tenant_id=tn.id, full_name="Mahbub Alam", phone_e164="+8801711000001", email="owner@mahbub.local", password_hash=pw, role="OWNER")
        manager = User(tenant_id=tn.id, full_name="Sohel Rana", phone_e164="+8801819000002", email="manager@mahbub.local", password_hash=pw, role="MANAGER")
        keeper = User(tenant_id=tn.id, full_name="Jashim Uddin", phone_e164="+8801911000003", email="godown@mahbub.local", password_hash=pw, role="GODOWN_KEEPER")
        db.add_all([owner, manager, keeper])
        db.flush()
        t0 = today() - timedelta(days=90)
        ps, cs = [], []
        for b, s, rate, stock in PRODUCTS:
            p = Product(tenant_id=tn.id, sku=f"{b[:3].upper()}-{s.split('/')[0]}", brand=b, yarn_spec=s, default_rate_per_lb=D(rate), current_stock_units=D(0))
            db.add(p)
            db.flush()
            acc.create(db, keeper, Entry("STOCK_IN", product_id=p.id, qty_units=D(stock), entry_date=t0))
            ps.append(p)
        for i, (n, bn, co, area, lim, terms, op) in enumerate(CUSTOMERS, 1):
            c = Customer(tenant_id=tn.id, code=f"C-{i:04d}", name=n, name_bn=bn, company_name=co, area=area, phone_e164=f"+88017130000{i:02d}",
                         credit_limit=D(lim), default_payment_terms_days=terms, opening_balance=D(op))
            db.add(c)
            db.flush()
            acc.post_opening(db, c, owner, day=t0)
            cs.append(c)
        methods = ["CASH", "BANK", "BKASH", "RTGS", "CASH", "NAGAD"]
        for day in sorted(rnd.choices(range(1, 75), k=34) + [0, 0, 1, 2, 3, 4, 5, 6], reverse=True):
            d, c, p = today() - timedelta(days=day), rnd.choice(cs), rnd.choice(ps)
            qty = D(min(rnd.choice([5, 8, 10, 12, 15, 20, 25]), p.current_stock_units))
            if qty <= 0:
                continue
            rate = p.default_rate_per_lb + rnd.randint(-4, 6)
            paid = (qty * 100 * rate * D(rnd.choice(["0", "0", "0.2", "0.3", "0.5"]))).quantize(D("1000"))
            acc.create(db, owner, Entry("CREDIT_SALE", c.id, p.id, qty, rate, paid_now_amount=paid, payment_method=rnd.choice(methods), entry_date=d),
                       source=rnd.choice(["WHATSAPP_VOICE", "WHATSAPP_TEXT", "WEB_UI"]))
            if rnd.random() < 0.7:
                who = rnd.choice(cs)
                bal = acc.customer_summary(db, tn.id, who.id)["remaining"]
                amt = (bal * D(rnd.choice(["0.25", "0.4", "0.6"]))).quantize(D("1000"))
                if amt > 0:
                    acc.create(db, owner, Entry("PAYMENT_RECEIVED", who.id, amount=amt, payment_method=rnd.choice(methods), entry_date=d),
                               source=rnd.choice(["WHATSAPP_VOICE", "WHATSAPP_TEXT", "WEB_UI"]))
        matin = ps[4]  # leave one product visibly low
        if matin.current_stock_units > 12:
            acc.create(db, owner, Entry("CREDIT_SALE", cs[8].id, matin.id, matin.current_stock_units - 12, D(365), entry_date=today() - timedelta(days=3)))
        for c, p, qty, paid in ((cs[0], ps[0], 20, 200000), (cs[3], ps[1], 15, 0)):
            acc.create(db, manager, Entry("CREDIT_SALE", c.id, p.id, D(qty), p.default_rate_per_lb, paid_now_amount=D(paid)), source="WHATSAPP_VOICE")
        db.commit()
        print(f"Seeded. Password for every demo login: {PASSWORD}")
        for r, ph in (("Super Admin", "01700000000"), ("Owner", "01711000001"), ("Manager", "01819000002"), ("Godown Keeper", "01911000003")):
            print(f"  {r:14} {ph}")
        if settings.live:
            print("WARNING: demo passwords in live mode. Change them now.")


if __name__ == "__main__":
    run("--reset" in sys.argv)
