from datetime import timedelta
import bcrypt
import jwt
from fastapi import Depends, Request
from sqlalchemy.orm import Session
from .config import settings
from .db import get_db
from .i18n import AppError
from .models import User
from .util import utcnow

COOKIE = "kk_token"
_DUMMY = bcrypt.hashpw(b"not-a-real-password", bcrypt.gensalt()).decode()


def hash_password(p: str) -> str:
    if len(p) < 8:
        raise AppError("password")
    return bcrypt.hashpw(p.encode()[:72], bcrypt.gensalt()).decode()


def check_password(p: str, h: str | None) -> bool:
    ok = bcrypt.checkpw(p.encode()[:72], (h or _DUMMY).encode())  # same time for unknown users
    return ok and h is not None


def make_token(u: User) -> str:
    return jwt.encode({"sub": str(u.id), "exp": utcnow() + timedelta(hours=settings.jwt_hours)},
                      settings.jwt_secret, algorithm="HS256")


def current_user(request: Request, db: Session = Depends(get_db)) -> User:
    auth = request.headers.get("authorization", "")
    token = auth[7:] if auth.lower().startswith("bearer ") else request.cookies.get(COOKIE)
    if not token:
        raise AppError("not_logged_in", 401)
    try:
        uid = jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])["sub"]
    except jwt.PyJWTError:
        raise AppError("not_logged_in", 401)
    u = db.get(User, uid)
    if not u or not u.is_active:
        raise AppError("not_logged_in", 401)
    if u.tenant and not u.tenant.is_active:
        raise AppError("tenant_off", 403)
    return u


def role(*allowed: str):
    def dep(u: User = Depends(current_user)) -> User:
        if u.role not in allowed:
            raise AppError("forbidden", 403)
        return u
    return dep


Owner = role("OWNER")
Office = role("OWNER", "MANAGER")
Staff = role("OWNER", "MANAGER", "GODOWN_KEEPER")
SuperAdmin = role("SUPER_ADMIN")
