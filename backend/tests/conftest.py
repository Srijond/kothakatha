import os
os.environ["WHATSAPP_MODE"] = "mock"
os.environ["GEMINI_API_KEY"] = ""
from app.config import settings  # noqa: E402
assert settings.test_database_url.rsplit("/", 1)[-1].endswith("_test"), "refusing to run on a non-test database"
settings.database_url = settings.test_database_url

from decimal import Decimal  # noqa: E402
import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from sqlalchemy import text  # noqa: E402
from app.db import Base, SessionLocal, engine  # noqa: E402
from app.models import Customer, Product, Tenant, User  # noqa: E402
from app.security import hash_password  # noqa: E402

PW = hash_password("demo1234")


@pytest.fixture(scope="session", autouse=True)
def schema():
    with engine.begin() as c:
        c.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public"))
    command.upgrade(Config("alembic.ini"), "head")


@pytest.fixture
def db(tmp_path):
    settings.storage_dir = tmp_path
    with engine.begin() as c:
        c.execute(text("TRUNCATE " + ",".join(x.name for x in Base.metadata.sorted_tables) + " CASCADE"))
    with SessionLocal() as s:
        yield s


class World:
    pass


def make_world(db, n=1):
    w = World()
    w.tenant = Tenant(name=f"T{n}", name_bn="টি")
    db.add(w.tenant)
    db.flush()
    for i, r in enumerate(("OWNER", "MANAGER", "GODOWN_KEEPER")):
        u = User(tenant_id=w.tenant.id, full_name=r.title(), phone_e164=f"+88017{n}100000{i}", password_hash=PW,
                 role=r, preferred_language="en")
        db.add(u)
        setattr(w, r.split("_")[0].lower(), u)
    w.product = Product(tenant_id=w.tenant.id, sku="B30", brand="Badsha", yarn_spec="30/1 Combed",
                        current_stock_units=Decimal(100), default_rate_per_lb=Decimal(338))
    w.customer = Customer(tenant_id=w.tenant.id, code="C1", name="Rifat Textile", name_bn="রিফাত টেক্সটাইল",
                          phone_e164=f"+88018{n}1000001", area="Fatullah")
    db.add_all([w.product, w.customer])
    db.commit()
    return w


@pytest.fixture
def w(db):
    return make_world(db)


@pytest.fixture
def client(db):
    from fastapi.testclient import TestClient
    from app.main import app
    return TestClient(app)


def login(client, user):
    from app.security import make_token
    client.headers["authorization"] = "Bearer " + make_token(user)
    return client
