import re
import uuid
from datetime import date, datetime, time, timezone
from decimal import Decimal
from .config import settings
from .i18n import AppError

BN_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")


def today() -> date:
    return datetime.now(settings.tz).date()


def normalize_phone(raw) -> str:
    """01711223344 / 8801711223344 / +8801711223344 -> +8801711223344"""
    s = re.sub(r"[\s\-().]", "", str(raw or "").translate(BN_DIGITS))
    if s.endswith(".0"):
        s = s[:-2]
    m = re.fullmatch(r"(?:\+?880|0)?(1[3-9]\d{8})", s)
    if not m:
        raise AppError("phone")
    return "+880" + m.group(1)


def ser(v):
    """JSON-safe value. Decimals become strings so money never passes through a float."""
    if isinstance(v, Decimal):
        return str(v)
    if isinstance(v, uuid.UUID):
        return str(v)
    if isinstance(v, datetime):
        return v.astimezone(settings.tz).isoformat()
    if isinstance(v, (date, time)):
        return v.isoformat()
    if isinstance(v, dict):
        return {k: ser(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [ser(x) for x in v]
    return v


def utcnow() -> datetime:
    return datetime.now(timezone.utc)
