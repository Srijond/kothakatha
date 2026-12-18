"""Login, own profile, company settings, staff, and the platform Super Admin."""
import time
from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session
from ..config import settings
from ..db import get_db
from ..i18n import AppError
from ..models import Tenant, Transaction, User
from ..security import COOKIE, Owner, SuperAdmin, check_password, current_user, hash_password, make_token
from ..services import accounting as acc
from ..util import normalize_phone, ser
from .schemas import LoginIn, MeIn, PasswordIn, SettingsIn, TenantIn, TenantPatch, UserIn, UserPatch

router = APIRouter()
_fails: dict[str, list[float]] = {}


def user_out(u: User) -> dict:
    return ser({k: getattr(u, k) for k in ("id", "full_name", "phone_e164", "email", "role", "preferred_language", "is_active")})


def me_out(u: User) -> dict:
    tn = u.tenant
    return {**user_out(u), "tenant": ser({"id": tn.id, "name": tn.name, "name_bn": tn.name_bn, "approval_threshold_bdt": tn.approval_threshold_bdt,
                                          "default_bag_weight_lbs": tn.default_bag_weight_lbs}) if tn else None,
            "whatsapp_mode": settings.whatsapp_mode, "voice_ready": bool(settings.gemini_api_key)}


@router.post("/auth/login")
def login(d: LoginIn, req: Request, res: Response, db: Session = Depends(get_db)):
    ident = d.login.lower()
    try:
        ident = normalize_phone(ident)
    except AppError:
        pass
    key = f"{req.client.host if req.client else ''}|{ident}"
    recent = [x for x in _fails.get(key, []) if time.time() - x < 300]
    if len(recent) >= 8:
        raise AppError("too_many", 429)
    u = db.scalar(select(User).where(or_(User.phone_e164 == ident, func.lower(User.email) == ident)))
    if not check_password(d.password, u.password_hash if u else None) or not u.is_active:
        if len(_fails) > 10000:
            _fails.clear()
        _fails[key] = recent + [time.time()]
        raise AppError("bad_login", 401)
    if u.tenant and not u.tenant.is_active:
        raise AppError("tenant_off", 403)
    _fails.pop(key, None)
    token = make_token(u)
    res.set_cookie(COOKIE, token, max_age=settings.jwt_hours * 3600, httponly=True, samesite="lax", secure=settings.cookie_secure)
    return {"access_token": token, "user": me_out(u)}


@router.post("/auth/logout")
def logout(res: Response):
    res.delete_cookie(COOKIE)
    return {"ok": True}


@router.get("/auth/me")
def me(u: User = Depends(current_user)):
    return me_out(u)


@router.patch("/auth/me")
def patch_me(d: MeIn, u: User = Depends(current_user), db: Session = Depends(get_db)):
    if d.preferred_language:
        u.preferred_language = d.preferred_language
    if d.new_password:
        if not check_password(d.current_password or "", u.password_hash):
            raise AppError("bad_login", 403)
        u.password_hash = hash_password(d.new_password)
    db.commit()
    return me_out(u)


SETTING_KEYS = ("name", "name_bn", "address", "phone", "default_language", "approval_threshold_bdt", "default_bag_weight_lbs", "evening_digest_time")


@router.get("/settings")
def get_settings(u: User = Depends(Owner)):
    return {**ser({k: getattr(u.tenant, k) for k in SETTING_KEYS}), "whatsapp": {
        "mode": settings.whatsapp_mode, "webhook_url": settings.public_base_url.rstrip("/") + "/api/v1/webhooks/whatsapp",
        "credentials_set": bool(settings.meta_access_token and settings.meta_phone_number_id and settings.meta_app_secret and settings.meta_webhook_verify_token),
        "gemini_set": bool(settings.gemini_api_key), "gemini_model": settings.gemini_model}}


def patch(obj, d: dict, db, actor, entity) -> None:
    before = {k: getattr(obj, k) for k in d}
    for k, v in d.items():
        setattr(obj, k, v)
    acc.audit(db, actor.tenant_id, actor, entity, obj.id, "UPDATED", before, d)


@router.patch("/settings")
def patch_settings(d: SettingsIn, u: User = Depends(Owner), db: Session = Depends(get_db)):
    patch(u.tenant, d.model_dump(exclude_none=True), db, u, "tenant")
    db.commit()
    return get_settings(u)


@router.get("/users")
def users(u: User = Depends(Owner), db: Session = Depends(get_db)):
    return [user_out(x) for x in db.scalars(select(User).where(User.tenant_id == u.tenant_id).order_by(User.created_at))]


@router.post("/users", status_code=201)
def add_user(d: UserIn, u: User = Depends(Owner), db: Session = Depends(get_db)):
    n = User(tenant_id=u.tenant_id, full_name=d.full_name, phone_e164=normalize_phone(d.phone), email=d.email.lower() or None,
             password_hash=hash_password(d.password), role=d.role, preferred_language=d.preferred_language)
    db.add(n)
    db.flush()
    acc.audit(db, u.tenant_id, u, "user", n.id, "CREATED", after={"role": n.role})
    db.commit()
    return user_out(n)


@router.patch("/users/{id}")
def edit_user(id: str, d: UserPatch, u: User = Depends(Owner), db: Session = Depends(get_db)):
    n = acc.owned(db, User, u.tenant_id, id)
    c = d.model_dump(exclude_none=True)
    if n.id == u.id and (c.get("is_active") is False or c.get("role", "OWNER") != "OWNER"):
        raise AppError("self_lock")
    if "password" in c:
        n.password_hash = hash_password(c.pop("password"))
    if "phone" in c:
        c["phone_e164"] = normalize_phone(c.pop("phone"))
    patch(n, c, db, u, "user")
    db.commit()
    return user_out(n)


# ---------- Super Admin: companies only, never their accounts ----------
@router.get("/admin/tenants")
def tenants(u: User = Depends(SuperAdmin), db: Session = Depends(get_db)):
    people: dict = {}
    for x in db.scalars(select(User).where(User.tenant_id.is_not(None)).order_by(User.created_at)):
        people.setdefault(x.tenant_id, []).append(x)
    last = dict(db.execute(select(Transaction.tenant_id, func.max(Transaction.created_at)).group_by(Transaction.tenant_id)).all())
    out = []
    for tn in db.scalars(select(Tenant).order_by(Tenant.created_at.desc())):
        own = next((x for x in people.get(tn.id, []) if x.role == "OWNER"), None)
        out.append(ser({"id": tn.id, "name": tn.name, "name_bn": tn.name_bn, "address": tn.address, "is_active": tn.is_active,
                        "created_at": tn.created_at, "staff_count": len(people.get(tn.id, [])), "last_entry_at": last.get(tn.id),
                        "owner_name": own and own.full_name, "owner_phone": own and own.phone_e164}))
    return out


@router.post("/admin/tenants", status_code=201)
def add_tenant(d: TenantIn, u: User = Depends(SuperAdmin), db: Session = Depends(get_db)):
    tn = Tenant(name=d.name, name_bn=d.name_bn, address=d.address, phone=d.phone)
    db.add(tn)
    db.flush()
    db.add(User(tenant_id=tn.id, full_name=d.owner_name, phone_e164=normalize_phone(d.owner_phone), role="OWNER",
                password_hash=hash_password(d.owner_password)))
    db.flush()
    acc.audit(db, tn.id, u, "tenant", tn.id, "CREATED", after={"name": tn.name})
    db.commit()
    return {"id": str(tn.id)}


def get_tenant(db, id) -> Tenant:
    tn = db.get(Tenant, id)
    if not tn:
        raise AppError("not_found", 404)
    return tn


@router.patch("/admin/tenants/{id}")
def edit_tenant(id: str, d: TenantPatch, u: User = Depends(SuperAdmin), db: Session = Depends(get_db)):
    tn = get_tenant(db, id)
    c = d.model_dump(exclude_none=True)
    before = {k: getattr(tn, k) for k in c}
    for k, v in c.items():
        setattr(tn, k, v)
    acc.audit(db, tn.id, u, "tenant", tn.id, "UPDATED", before, c)
    db.commit()
    return {"ok": True}


@router.post("/admin/tenants/{id}/reset-owner-password")
def reset_owner(id: str, d: PasswordIn, u: User = Depends(SuperAdmin), db: Session = Depends(get_db)):
    tn = get_tenant(db, id)
    own = db.scalar(select(User).where(User.tenant_id == tn.id, User.role == "OWNER").order_by(User.created_at).limit(1))
    if not own:
        raise AppError("not_found", 404)
    own.password_hash = hash_password(d.password)
    acc.audit(db, tn.id, u, "user", own.id, "OWNER_PASSWORD_RESET")
    db.commit()
    return {"ok": True}
