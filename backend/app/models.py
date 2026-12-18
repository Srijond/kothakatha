import uuid
from datetime import date, datetime, time, timezone
from decimal import Decimal
from sqlalchemy import (Boolean, CheckConstraint, Date, DateTime, ForeignKey, Index, Integer, Numeric,
                        String, Text, Time, UniqueConstraint, Uuid)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .db import Base

Money = Numeric(14, 2)
ROLES = ("SUPER_ADMIN", "OWNER", "MANAGER", "GODOWN_KEEPER")
TX_TYPES = ("OPENING_BALANCE", "CREDIT_SALE", "CASH_SALE", "PAYMENT_RECEIVED", "STOCK_IN", "REVERSAL")
TX_STATUS = ("PENDING_USER_CONFIRM", "PENDING_OWNER_APPROVAL", "POSTED", "CANCELLED", "REVERSED")
METHODS = ("CASH", "BANK", "RTGS", "CHEQUE", "BKASH", "NAGAD")
SOURCES = ("WHATSAPP_VOICE", "WHATSAPP_TEXT", "WEB_UI", "BULK_IMPORT")
ENTRY_TYPES = ("OPENING", "SALE", "PAYMENT", "REVERSAL_OPENING", "REVERSAL_SALE", "REVERSAL_PAYMENT")
ACTION_STATES = ("AWAITING_SENDER", "AWAITING_OWNER", "CONFIRMED", "CANCELLED", "EXPIRED")


def now() -> datetime:
    return datetime.now(timezone.utc)


def one_of(col: str, values) -> str:
    return f"{col} IN ({', '.join(repr(v) for v in values)})"


def pk():
    return mapped_column(Uuid, primary_key=True, default=uuid.uuid4)


def fk(target: str, **kw):
    return mapped_column(Uuid, ForeignKey(target), **kw)


def created():
    return mapped_column(DateTime(timezone=True), default=now, nullable=False)


class Tenant(Base):
    __tablename__ = "tenants"
    id: Mapped[uuid.UUID] = pk()
    name: Mapped[str] = mapped_column(String(200))
    name_bn: Mapped[str] = mapped_column(String(200), default="")
    address: Mapped[str] = mapped_column(Text, default="")
    phone: Mapped[str] = mapped_column(String(30), default="")
    default_language: Mapped[str] = mapped_column(String(2), default="bn")
    approval_threshold_bdt: Mapped[Decimal] = mapped_column(Money, default=Decimal("50000"))
    default_bag_weight_lbs: Mapped[Decimal] = mapped_column(Money, default=Decimal("100"))
    evening_digest_time: Mapped[time] = mapped_column(Time, default=time(20, 0))
    last_digest_on: Mapped[date | None] = mapped_column(Date)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    voucher_seq: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = created()
    __table_args__ = (CheckConstraint("default_language IN ('bn','en')", name="ck_tenant_lang"),)


class User(Base):
    """SUPER_ADMIN belongs to the platform (no tenant); every other role belongs to one tenant."""
    __tablename__ = "users"
    id: Mapped[uuid.UUID] = pk()
    tenant_id: Mapped[uuid.UUID | None] = fk("tenants.id", index=True)
    full_name: Mapped[str] = mapped_column(String(200))
    phone_e164: Mapped[str] = mapped_column(String(20), unique=True)
    email: Mapped[str | None] = mapped_column(String(200), unique=True)
    password_hash: Mapped[str] = mapped_column(String(200))
    role: Mapped[str] = mapped_column(String(20))
    preferred_language: Mapped[str] = mapped_column(String(2), default="bn")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    last_inbound_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = created()
    tenant: Mapped[Tenant | None] = relationship()
    __table_args__ = (
        CheckConstraint(one_of("role", ROLES), name="ck_user_role"),
        CheckConstraint("(role = 'SUPER_ADMIN') = (tenant_id IS NULL)", name="ck_user_tenant_scope"),
    )


class Customer(Base):
    """opening_balance is informational. The ledger is the only source for balances."""
    __tablename__ = "customers"
    id: Mapped[uuid.UUID] = pk()
    tenant_id: Mapped[uuid.UUID] = fk("tenants.id")
    code: Mapped[str] = mapped_column(String(30))
    name: Mapped[str] = mapped_column(String(200))
    name_bn: Mapped[str] = mapped_column(String(200), default="")
    phone_e164: Mapped[str | None] = mapped_column(String(20))
    company_name: Mapped[str] = mapped_column(String(200), default="")
    area: Mapped[str] = mapped_column(String(100), default="")
    credit_limit: Mapped[Decimal] = mapped_column(Money, default=Decimal(0))
    default_payment_terms_days: Mapped[int] = mapped_column(Integer, default=15)
    opening_balance: Mapped[Decimal] = mapped_column(Money, default=Decimal(0))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = created()
    __table_args__ = (UniqueConstraint("tenant_id", "code"), UniqueConstraint("tenant_id", "phone_e164"),
                      Index("ix_customers_tenant_name", "tenant_id", "name"))


class Product(Base):
    __tablename__ = "products"
    id: Mapped[uuid.UUID] = pk()
    tenant_id: Mapped[uuid.UUID] = fk("tenants.id")
    sku: Mapped[str] = mapped_column(String(50))
    brand: Mapped[str] = mapped_column(String(100))
    yarn_spec: Mapped[str] = mapped_column(String(100))
    unit: Mapped[str] = mapped_column(String(20), default="bag")
    weight_per_unit_lbs: Mapped[Decimal] = mapped_column(Money, default=Decimal("100"))
    current_stock_units: Mapped[Decimal] = mapped_column(Money, default=Decimal(0))
    low_stock_units: Mapped[Decimal] = mapped_column(Money, default=Decimal(20))
    default_rate_per_lb: Mapped[Decimal] = mapped_column(Money, default=Decimal(0))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = created()
    __table_args__ = (UniqueConstraint("tenant_id", "sku"),
                      CheckConstraint("current_stock_units >= 0", name="ck_stock_nonneg"),
                      CheckConstraint("weight_per_unit_lbs > 0", name="ck_weight_pos"))

    @property
    def label(self) -> str:
        return f"{self.brand} {self.yarn_spec}"


class Transaction(Base):
    __tablename__ = "transactions"
    id: Mapped[uuid.UUID] = pk()
    tenant_id: Mapped[uuid.UUID] = fk("tenants.id")
    voucher_no: Mapped[str | None] = mapped_column(String(30))  # assigned when posted
    type: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(30))
    customer_id: Mapped[uuid.UUID | None] = fk("customers.id")
    product_id: Mapped[uuid.UUID | None] = fk("products.id")
    qty_units: Mapped[Decimal | None] = mapped_column(Money)
    weight_lbs: Mapped[Decimal | None] = mapped_column(Money)
    rate_per_lb: Mapped[Decimal | None] = mapped_column(Money)
    gross_amount: Mapped[Decimal] = mapped_column(Money, default=Decimal(0))
    paid_now_amount: Mapped[Decimal] = mapped_column(Money, default=Decimal(0))
    due_amount: Mapped[Decimal] = mapped_column(Money, default=Decimal(0))
    payment_method: Mapped[str | None] = mapped_column(String(10))
    cheque_number: Mapped[str | None] = mapped_column(String(50))
    cheque_date: Mapped[date | None] = mapped_column(Date)
    entry_date: Mapped[date] = mapped_column(Date)
    due_date: Mapped[date | None] = mapped_column(Date)
    notes: Mapped[str] = mapped_column(Text, default="")
    source: Mapped[str] = mapped_column(String(20), default="WEB_UI")
    raw_input_text: Mapped[str | None] = mapped_column(Text)
    ai_confidence: Mapped[Decimal | None] = mapped_column(Numeric(4, 3))
    created_by: Mapped[uuid.UUID | None] = fk("users.id")
    approved_by: Mapped[uuid.UUID | None] = fk("users.id")
    posted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reversed_transaction_id: Mapped[uuid.UUID | None] = fk("transactions.id", unique=True)
    pdf_path: Mapped[str | None] = mapped_column(String(300))
    created_at: Mapped[datetime] = created()
    customer: Mapped[Customer | None] = relationship()
    product: Mapped[Product | None] = relationship()
    creator: Mapped[User | None] = relationship(foreign_keys=[created_by])
    __table_args__ = (
        UniqueConstraint("tenant_id", "voucher_no"),
        CheckConstraint(one_of("type", TX_TYPES), name="ck_tx_type"),
        CheckConstraint(one_of("status", TX_STATUS), name="ck_tx_status"),
        CheckConstraint(one_of("source", SOURCES), name="ck_tx_source"),
        CheckConstraint("payment_method IS NULL OR " + one_of("payment_method", METHODS), name="ck_tx_method"),
        Index("ix_tx_tenant_date", "tenant_id", "entry_date"),
        Index("ix_tx_tenant_status", "tenant_id", "status"),
        Index("ix_tx_customer", "customer_id"),
    )


class LedgerEntry(Base):
    """Append-only: a database trigger rejects UPDATE and DELETE."""
    __tablename__ = "customer_ledger_entries"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[uuid.UUID] = fk("tenants.id")
    customer_id: Mapped[uuid.UUID] = fk("customers.id")
    transaction_id: Mapped[uuid.UUID] = fk("transactions.id", index=True)
    entry_date: Mapped[date] = mapped_column(Date)
    debit: Mapped[Decimal] = mapped_column(Money, default=Decimal(0))
    credit: Mapped[Decimal] = mapped_column(Money, default=Decimal(0))
    entry_type: Mapped[str] = mapped_column(String(20))
    memo: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = created()
    __table_args__ = (
        CheckConstraint("debit >= 0 AND credit >= 0 AND (debit = 0) <> (credit = 0)", name="ck_ledger_one_side"),
        CheckConstraint(one_of("entry_type", ENTRY_TYPES), name="ck_ledger_type"),
        Index("ix_ledger_customer_date", "tenant_id", "customer_id", "entry_date", "id"),
    )


class PendingAction(Base):
    __tablename__ = "pending_whatsapp_actions"
    id: Mapped[uuid.UUID] = pk()
    tenant_id: Mapped[uuid.UUID] = fk("tenants.id", index=True)
    message_id: Mapped[str] = mapped_column(String(200))
    user_id: Mapped[uuid.UUID] = fk("users.id")
    transaction_id: Mapped[uuid.UUID | None] = fk("transactions.id", index=True)
    parsed_payload_json: Mapped[dict] = mapped_column(JSONB)
    computed_summary_json: Mapped[dict] = mapped_column(JSONB)
    action_state: Mapped[str] = mapped_column(String(20), default="AWAITING_SENDER")
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = created()
    __table_args__ = (CheckConstraint(one_of("action_state", ACTION_STATES), name="ck_action_state"),)


class WebhookEvent(Base):
    __tablename__ = "webhook_events"
    id: Mapped[uuid.UUID] = pk()
    wamid: Mapped[str] = mapped_column(String(200), unique=True)
    payload_json: Mapped[dict] = mapped_column(JSONB)
    status: Mapped[str] = mapped_column(String(20), default="RECEIVED")
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = created()


class OutboundMessage(Base):
    """Everything the bot says. Mock mode stores it here for the simulator chat."""
    __tablename__ = "outbound_messages"
    id: Mapped[uuid.UUID] = pk()
    tenant_id: Mapped[uuid.UUID | None] = fk("tenants.id", index=True)
    to_phone: Mapped[str] = mapped_column(String(20), index=True)
    kind: Mapped[str] = mapped_column(String(20))
    body: Mapped[str] = mapped_column(Text, default="")
    buttons: Mapped[list | None] = mapped_column(JSONB)
    transaction_id: Mapped[uuid.UUID | None] = fk("transactions.id")
    status: Mapped[str] = mapped_column(String(20), default="SENT")
    error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = created()


class ReminderLog(Base):
    __tablename__ = "reminder_logs"
    id: Mapped[uuid.UUID] = pk()
    tenant_id: Mapped[uuid.UUID] = fk("tenants.id", index=True)
    customer_id: Mapped[uuid.UUID] = fk("customers.id", index=True)
    transaction_id: Mapped[uuid.UUID | None] = fk("transactions.id")
    channel: Mapped[str] = mapped_column(String(20), default="WHATSAPP")
    template_name: Mapped[str] = mapped_column(String(100))
    amount_due: Mapped[Decimal] = mapped_column(Money)
    status: Mapped[str] = mapped_column(String(20))
    sent_at: Mapped[datetime] = created()
    error_message: Mapped[str | None] = mapped_column(Text)


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[uuid.UUID] = pk()
    tenant_id: Mapped[uuid.UUID | None] = fk("tenants.id", index=True)
    actor_user_id: Mapped[uuid.UUID | None] = fk("users.id")
    entity_type: Mapped[str] = mapped_column(String(50))
    entity_id: Mapped[str] = mapped_column(String(50))
    action: Mapped[str] = mapped_column(String(50))
    before_json: Mapped[dict | None] = mapped_column(JSONB)
    after_json: Mapped[dict | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = created()
