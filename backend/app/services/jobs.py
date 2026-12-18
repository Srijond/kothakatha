"""Reminders, evening digest, and recovery of webhook events left unprocessed by a crash."""
import logging
from datetime import datetime, timedelta
from decimal import Decimal
from sqlalchemy import select, update
from sqlalchemy.orm import Session
from ..config import settings
from ..db import SessionLocal
from ..i18n import AppError, num, t, taka
from ..models import Customer, Product, ReminderLog, Tenant, Transaction, User, WebhookEvent
from ..util import today, utcnow
from . import accounting as acc, pipeline, whatsapp as wa
from .reports import cname

log = logging.getLogger("kothakhata.jobs")


def reminder_text(tenant: Tenant, s: dict, lang: str) -> str:
    over = t("w.reminder_over", lang, a=taka(s["overdue"])) if s["overdue"] else ""
    return t("w.reminder", lang, name=cname(s, lang), tenant=(tenant.name_bn or tenant.name) if lang == "bn" else tenant.name,
             due=taka(s["remaining"]), over=over)


def send_reminder(db: Session, tenant: Tenant, customer_id, lang: str | None = None, tx_id=None) -> ReminderLog:
    s, lang = acc.customer_summary(db, tenant.id, customer_id), lang or tenant.default_language
    if not s["phone_e164"]:
        raise AppError("no_phone")
    if s["remaining"] <= 0:
        raise AppError("no_due")
    m = wa.send_template(db, tenant.id, s["phone_e164"], settings.meta_template_reminder, lang,
                         [cname(s, lang), tenant.name_bn if lang == "bn" and tenant.name_bn else tenant.name, taka(s["remaining"]), taka(s["overdue"])],
                         reminder_text(tenant, s, lang))
    r = ReminderLog(tenant_id=tenant.id, customer_id=customer_id, transaction_id=tx_id, template_name=settings.meta_template_reminder,
                    amount_due=s["remaining"], status=m.status if settings.live else "MOCK_SENT", error_message=m.error)
    db.add(r)
    db.commit()
    return r


def remind_tenant(db: Session, tenant: Tenant) -> int:
    """Due tomorrow or overdue: at most one message per customer per day."""
    start = datetime.combine(today(), datetime.min.time(), settings.tz)
    done = set(db.scalars(select(ReminderLog.customer_id).where(ReminderLog.tenant_id == tenant.id, ReminderLog.sent_at >= start,
                                                                ReminderLog.status != "FAILED")))
    active = {c.id for c in db.scalars(select(Customer).where(Customer.tenant_id == tenant.id, Customer.is_active)) if c.phone_e164}
    n, tomorrow = 0, today() + timedelta(days=1)
    for i in acc.open_items(db, tenant.id):
        if (i["due_date"] == tomorrow or i["due_date"] < today()) and i["customer_id"] in active - done:
            done.add(i["customer_id"])
            try:
                send_reminder(db, tenant, i["customer_id"], tx_id=i["id"])
                n += 1
            except AppError:
                continue
    return n


def digest_text(db: Session, tenant: Tenant, lang: str) -> str:
    txs = db.scalars(select(Transaction).where(Transaction.tenant_id == tenant.id, Transaction.status == "POSTED",
                                               Transaction.entry_date == today(), Transaction.type.in_(acc.SALES + ("PAYMENT_RECEIVED",)))).all()
    add = lambda xs: taka(sum(xs, Decimal(0)))  # noqa: E731
    out = [f"*{t('w.digest', lang, date=f'{today():%d-%m-%Y}')}*",
           f"{t('w.d_sales', lang)}: {add(x.gross_amount for x in txs if x.type in acc.SALES)}",
           f"{t('w.d_cash', lang)}: {add(x.paid_now_amount for x in txs if x.payment_method == 'CASH')}",
           f"{t('w.d_other', lang)}: {add(x.paid_now_amount for x in txs if x.payment_method != 'CASH')}",
           f"{t('w.d_new_baki', lang)}: {add(x.due_amount for x in txs)}", "", f"🔴 {t('w.d_overdue', lang)}:"]
    top = sorted((c for c in acc.customer_summaries(db, tenant.id) if c["overdue"]), key=lambda c: -c["overdue"])[:5]
    out += [f"• {cname(c, lang)}: {taka(c['overdue'])}" for c in top] or [t("w.d_none", lang)]
    low = db.scalars(select(Product).where(Product.tenant_id == tenant.id, Product.is_active,
                                           Product.current_stock_units <= Product.low_stock_units)).all()
    out += ["", f"📦 {t('w.d_low', lang)}:"] + ([f"• {p.label}: {num(p.current_stock_units)}" for p in low] or [t("w.d_none", lang)])
    return "\n".join(out)


def digest_tenant(db: Session, tenant: Tenant) -> int:
    os = pipeline.owners(db, tenant.id)
    for o in os:
        wa.send_text(db, tenant.id, o.phone_e164, digest_text(db, tenant, o.preferred_language))
    return len(os)


def active_tenants(db: Session):
    return db.scalars(select(Tenant).where(Tenant.is_active)).all()


def process_event(event_id):
    """Claims the event first, so a retry or a second worker cannot run it twice."""
    with SessionLocal() as db:
        ev = db.scalar(update(WebhookEvent).where(WebhookEvent.id == event_id, WebhookEvent.status == "RECEIVED")
                       .values(status="PROCESSING").returning(WebhookEvent))
        db.commit()
        if not ev:
            return
        try:
            _route(db, ev.payload_json, ev.wamid)
            status = "DONE"
        except Exception as e:
            db.rollback()
            log.exception("webhook event failed: %s", type(e).__name__)
            status = "FAILED"
        db.execute(update(WebhookEvent).where(WebhookEvent.id == event_id).values(status=status, processed_at=utcnow()))
        db.commit()


def _route(db: Session, msg: dict, wamid: str):
    phone = "+" + msg["from"].lstrip("+")
    user = db.scalar(select(User).where(User.phone_e164 == phone, User.is_active, User.tenant_id.is_not(None)))
    if not user or not user.tenant.is_active:
        wa.send_text(db, None, phone, t("w.unregistered", "bn") + "\n\n" + t("w.unregistered", "en"))
        return
    kind = msg.get("type")
    if kind == "text":
        pipeline.handle_message(db, user, text=msg["text"]["body"][:2000], message_id=wamid)
    elif kind == "audio":
        data, mime = wa.download_media(msg["audio"]["id"])
        pipeline.handle_message(db, user, audio=data, mime=mime, message_id=wamid)
    elif kind == "interactive":
        pipeline.handle_action(db, user, msg["interactive"]["button_reply"]["id"])
    elif kind == "button":  # quick reply on a template
        pipeline.handle_action(db, user, msg["button"]["payload"])
    else:
        pipeline.say(db, user, "only_text")


def tick():
    """Runs every minute inside the API process."""
    with SessionLocal() as db:
        now = datetime.now(settings.tz)
        for tn in active_tenants(db):
            if now.time() >= tn.evening_digest_time and tn.last_digest_on != now.date():
                claimed = db.execute(update(Tenant).where(Tenant.id == tn.id, Tenant.last_digest_on.is_distinct_from(now.date()))
                                     .values(last_digest_on=now.date())).rowcount
                db.commit()
                if claimed:
                    digest_tenant(db, tn)
        stale = db.scalars(select(WebhookEvent.id).where(WebhookEvent.status == "RECEIVED",
                                                         WebhookEvent.created_at < utcnow() - timedelta(minutes=1))).all()
    for e in stale:
        process_event(e)
