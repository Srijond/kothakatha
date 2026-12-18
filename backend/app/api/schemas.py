from datetime import date, time
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field

Amount = Annotated[Decimal, Field(max_digits=14, decimal_places=2)]
Pos = Annotated[Decimal, Field(ge=0, max_digits=14, decimal_places=2)]
Lang = Literal["bn", "en"]
Name = Annotated[str, Field(min_length=1, max_length=200)]
Short = Annotated[str, Field(max_length=200)]
Long = Annotated[str, Field(max_length=2000)]


class In(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")


class LoginIn(In):
    login: Short
    password: Short


class MeIn(In):
    preferred_language: Lang | None = None
    current_password: Short | None = None
    new_password: Short | None = None


class CustomerIn(In):
    name: Name
    name_bn: Short = ""
    phone: Short = ""
    company_name: Short = ""
    area: Annotated[str, Field(max_length=100)] = ""
    credit_limit: Pos = Decimal(0)
    default_payment_terms_days: Annotated[int, Field(ge=0, le=3650)] = 15
    opening_balance: Amount = Decimal(0)
    notes: Long = ""


class CustomerPatch(In):
    name: Name | None = None
    name_bn: Short | None = None
    phone: Short | None = None
    company_name: Short | None = None
    area: Annotated[str, Field(max_length=100)] | None = None
    credit_limit: Pos | None = None
    default_payment_terms_days: Annotated[int, Field(ge=0, le=3650)] | None = None
    is_active: bool | None = None
    notes: Long | None = None


class CommitIn(In):
    rows: list[dict]
    decisions: dict[str, Literal["skip", "update", "create"]] = {}


class ProductIn(In):
    brand: Annotated[str, Field(min_length=1, max_length=100)]
    yarn_spec: Annotated[str, Field(min_length=1, max_length=100)]
    sku: Annotated[str, Field(max_length=50)] = ""
    weight_per_unit_lbs: Annotated[Decimal, Field(gt=0, max_digits=14, decimal_places=2)] | None = None
    default_rate_per_lb: Pos = Decimal(0)
    low_stock_units: Pos = Decimal(20)
    opening_stock: Pos = Decimal(0)


class ProductPatch(In):
    brand: Annotated[str, Field(min_length=1, max_length=100)] | None = None
    yarn_spec: Annotated[str, Field(min_length=1, max_length=100)] | None = None
    weight_per_unit_lbs: Annotated[Decimal, Field(gt=0, max_digits=14, decimal_places=2)] | None = None
    default_rate_per_lb: Pos | None = None
    low_stock_units: Pos | None = None
    is_active: bool | None = None


class TxIn(In):
    type: Literal["CREDIT_SALE", "CASH_SALE", "PAYMENT_RECEIVED", "STOCK_IN"]
    customer_id: UUID | None = None
    product_id: UUID | None = None
    qty_units: Pos | None = None
    rate_per_lb: Pos | None = None
    amount: Pos | None = None
    paid_now_amount: Pos = Decimal(0)
    payment_method: Literal["CASH", "BANK", "RTGS", "CHEQUE", "BKASH", "NAGAD"] | None = None
    cheque_number: Annotated[str, Field(max_length=50)] | None = None
    cheque_date: date | None = None
    entry_date: date | None = None
    payment_term_days: Annotated[int, Field(ge=0, le=3650)] | None = None
    notes: Long = ""


class ReasonIn(In):
    reason: Long = ""


class SettingsIn(In):
    name: Name | None = None
    name_bn: Short | None = None
    address: Long | None = None
    phone: Annotated[str, Field(max_length=30)] | None = None
    default_language: Lang | None = None
    approval_threshold_bdt: Pos | None = None
    default_bag_weight_lbs: Annotated[Decimal, Field(gt=0, max_digits=14, decimal_places=2)] | None = None
    evening_digest_time: time | None = None


class UserIn(In):
    full_name: Name
    phone: Short
    email: Short = ""
    password: Short
    role: Literal["OWNER", "MANAGER", "GODOWN_KEEPER"]
    preferred_language: Lang = "bn"


class UserPatch(In):
    full_name: Name | None = None
    phone: Short | None = None
    password: Short | None = None
    role: Literal["OWNER", "MANAGER", "GODOWN_KEEPER"] | None = None
    preferred_language: Lang | None = None
    is_active: bool | None = None


class TenantIn(In):
    name: Name
    name_bn: Short = ""
    address: Long = ""
    phone: Annotated[str, Field(max_length=30)] = ""
    owner_name: Name
    owner_phone: Short
    owner_password: Short


class TenantPatch(In):
    name: Name | None = None
    name_bn: Short | None = None
    address: Long | None = None
    is_active: bool | None = None


class PasswordIn(In):
    password: Short


class ActionIn(In):
    user_id: UUID
    button_id: Annotated[str, Field(max_length=256)]
