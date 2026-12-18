"""WhatsApp adapter. Mock mode stores messages for the simulator; live mode also calls the Meta Cloud API."""
import hashlib
import hmac
import logging
import httpx
from sqlalchemy.orm import Session
from ..config import settings
from ..models import OutboundMessage

log = logging.getLogger("kothakhata.whatsapp")
MAX_AUDIO = 10 * 1024 * 1024


def _url(path: str) -> str:
    return f"https://graph.facebook.com/{settings.meta_graph_api_version}/{path}"


def _auth() -> dict:
    return {"Authorization": f"Bearer {settings.meta_access_token}"}


def valid_signature(body: bytes, header: str | None) -> bool:
    if not settings.meta_app_secret or not header:
        return False
    want = "sha256=" + hmac.new(settings.meta_app_secret.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(want, header)


def _send(db: Session, tenant_id, to: str, kind: str, body: str, payload, buttons=None, tx_id=None) -> OutboundMessage:
    m = OutboundMessage(tenant_id=tenant_id, to_phone=to, kind=kind, body=body, buttons=buttons, transaction_id=tx_id)
    if settings.live:
        try:
            data = payload() if callable(payload) else payload
            r = httpx.post(_url(f"{settings.meta_phone_number_id}/messages"), headers=_auth(), timeout=20,
                           json={"messaging_product": "whatsapp", "to": to.lstrip("+"), **data})
            r.raise_for_status()
        except httpx.HTTPStatusError as e:
            m.status, m.error = "FAILED", f"Meta HTTP {e.response.status_code}"
        except Exception as e:
            m.status, m.error = "FAILED", type(e).__name__
        if m.error:
            log.error("WhatsApp send failed: %s", m.error)
    db.add(m)
    db.commit()
    return m


def send_text(db, tenant_id, to, body):
    return _send(db, tenant_id, to, "text", body, {"type": "text", "text": {"body": body[:4096]}})


def send_buttons(db, tenant_id, to, body, buttons: list[tuple[str, str]], tx_id=None):
    """buttons: (id, title), at most 3. Meta limits titles to 20 characters."""
    bs = [{"id": i, "title": t[:20]} for i, t in buttons[:3]]
    return _send(db, tenant_id, to, "buttons", body, {"type": "interactive", "interactive": {
        "type": "button", "body": {"text": body[:1024]},
        "action": {"buttons": [{"type": "reply", "reply": b} for b in bs]}}}, bs, tx_id)


def send_template(db, tenant_id, to, name, lang, params: list[str], preview: str, payloads: list[str] = (), buttons=None, tx_id=None):
    """Pre-approved template: the only thing Meta delivers more than 24 hours after the last inbound message."""
    # Meta rejects newlines in template parameters
    comps = [{"type": "body", "parameters": [{"type": "text", "text": " ".join(p.split())} for p in params]}]
    comps += [{"type": "button", "sub_type": "quick_reply", "index": str(i), "parameters": [{"type": "payload", "payload": p}]}
              for i, p in enumerate(payloads)]
    return _send(db, tenant_id, to, "template", preview, {"type": "template", "template": {
        "name": name, "language": {"code": lang}, "components": comps}}, buttons, tx_id)


def send_pdf(db, tenant_id, to, path, filename, caption, tx_id):
    def payload():
        with open(path, "rb") as f:
            r = httpx.post(_url(f"{settings.meta_phone_number_id}/media"), headers=_auth(), timeout=30,
                           data={"messaging_product": "whatsapp"}, files={"file": (filename, f, "application/pdf")})
        r.raise_for_status()
        return {"type": "document", "document": {"id": r.json()["id"], "filename": filename, "caption": caption}}
    return _send(db, tenant_id, to, "document", filename, payload, None, tx_id)


def download_media(media_id: str) -> tuple[bytes, str]:
    """Audio stays in memory only and is never written to disk or logs."""
    with httpx.Client(headers=_auth(), timeout=30, follow_redirects=True) as c:
        info = c.get(_url(media_id))
        info.raise_for_status()
        info = info.json()
        if int(info.get("file_size", 0)) > MAX_AUDIO:
            raise ValueError("audio too large")
        r = c.get(info["url"])
        r.raise_for_status()
        if len(r.content) > MAX_AUDIO:
            raise ValueError("audio too large")
        return r.content, info.get("mime_type", "audio/ogg").split(";")[0]
