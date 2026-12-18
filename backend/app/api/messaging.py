"""Meta webhook, simulator, scheduled jobs."""
import hmac
import json
from uuid import UUID
from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, Request, UploadFile
from fastapi.responses import PlainTextResponse
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session
from ..config import settings
from ..db import get_db
from ..i18n import AppError
from ..models import OutboundMessage, User, WebhookEvent
from ..security import Owner, current_user
from ..services import accounting as acc, jobs, pipeline, whatsapp as wa
from ..util import ser
from .core import user_out
from .schemas import ActionIn

router = APIRouter()
AUDIO = {"ogg": "audio/ogg", "mp3": "audio/mp3", "wav": "audio/wav", "m4a": "audio/aac"}


@router.get("/webhooks/whatsapp")
def verify(request: Request):
    p, want = request.query_params, settings.meta_webhook_verify_token
    if want and p.get("hub.mode") == "subscribe" and hmac.compare_digest(p.get("hub.verify_token", "").encode(), want.encode()):
        return PlainTextResponse(p.get("hub.challenge", ""))
    raise AppError("forbidden", 403)


@router.post("/webhooks/whatsapp")
async def receive(request: Request, bg: BackgroundTasks, db: Session = Depends(get_db)):
    body = await request.body()
    if not wa.valid_signature(body, request.headers.get("x-hub-signature-256")):
        raise AppError("forbidden", 403)
    for entry in json.loads(body).get("entry", []):
        for ch in entry.get("changes", []):
            for m in ch.get("value", {}).get("messages", []):
                new = db.scalar(insert(WebhookEvent).values(wamid=m["id"], payload_json=m, status="RECEIVED")
                                .on_conflict_do_nothing(index_elements=["wamid"]).returning(WebhookEvent.id))
                db.commit()
                if new:  # a repeat of the same wamid stops here
                    bg.add_task(jobs.process_event, new)
    return {"ok": True}


# ---------- simulator ----------
def actor(db: Session, u: User, user_id) -> User:
    if settings.live:
        raise AppError("mock_only", 403)
    who = acc.owned(db, User, u.tenant_id, user_id)
    if not who.is_active:
        raise AppError("not_found", 404)
    return who


@router.get("/simulator/users")
def sim_users(u: User = Depends(Owner), db: Session = Depends(get_db)):
    return [user_out(x) for x in db.scalars(select(User).where(User.tenant_id == u.tenant_id, User.is_active).order_by(User.created_at))]


@router.get("/simulator/messages/{user_id}")
def sim_messages(user_id: UUID, u: User = Depends(Owner), db: Session = Depends(get_db)):
    who = actor(db, u, user_id)
    ms = db.scalars(select(OutboundMessage).where(OutboundMessage.tenant_id == u.tenant_id, OutboundMessage.to_phone == who.phone_e164)
                    .order_by(OutboundMessage.created_at.desc()).limit(50)).all()
    return ser([{k: getattr(m, k) for k in ("id", "kind", "body", "buttons", "transaction_id", "created_at")} for m in reversed(ms)])


@router.post("/simulator/message")
def sim_message(user_id: UUID = Form(), text: str = Form("", max_length=2000), audio: UploadFile | None = File(None),
                u: User = Depends(Owner), db: Session = Depends(get_db)):
    who = actor(db, u, user_id)
    if audio:
        ext = (audio.filename or "").lower().rsplit(".", 1)[-1]
        if ext not in AUDIO:
            raise AppError("audio_type")
        data = audio.file.read(wa.MAX_AUDIO + 1)
        if len(data) > wa.MAX_AUDIO:
            raise AppError("file_big", 413, mb=10)
        return pipeline.handle_message(db, who, audio=data, mime=AUDIO[ext])
    if not text.strip():
        raise AppError("invalid", field="text")
    return pipeline.handle_message(db, who, text=text.strip())


@router.post("/simulator/action")
def sim_action(d: ActionIn, u: User = Depends(Owner), db: Session = Depends(get_db)):
    return pipeline.handle_action(db, actor(db, u, d.user_id), d.button_id)


# ---------- jobs: cron with X-Job-Secret runs every company; a logged-in owner runs only their own ----------
def job_tenants(request: Request, db: Session = Depends(get_db)):
    secret = request.headers.get("x-job-secret", "")
    if settings.job_secret and hmac.compare_digest(secret.encode(), settings.job_secret.encode()):
        return jobs.active_tenants(db)
    u = current_user(request, db)
    if u.role != "OWNER":
        raise AppError("forbidden", 403)
    return [u.tenant]


@router.post("/jobs/send-reminders")
def run_reminders(ts=Depends(job_tenants), db: Session = Depends(get_db)):
    return {"sent": sum(jobs.remind_tenant(db, x) for x in ts)}


@router.post("/jobs/send-evening-digest")
def run_digest(ts=Depends(job_tenants), db: Session = Depends(get_db)):
    return {"sent": sum(jobs.digest_tenant(db, x) for x in ts)}
