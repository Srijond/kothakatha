"""One WhatsApp conversation engine, shared by the Meta webhook and the simulator."""
import logging
import re
import uuid
from datetime import timedelta
from decimal import Decimal
from rapidfuzz import fuzz
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from ..config import settings
from ..i18n import AppError, num, t, taka
from ..models import Customer, PendingAction, Product, Tenant, Transaction, User
from ..util import ser, utcnow
from . import accounting as acc, parser, pdf, whatsapp as wa
from .parser import Parsed

log = logging.getLogger("kothakhata.pipeline")
TTL = timedelta(minutes=30)
NOISE = {"bhai", "saheb", "shaheb", "mia", "er", "r", "ke", "ভাই", "সাহেব", "এর", "কে", "the", "ring", "yarn", "suta"}


def words(s: str) -> list[str]:
    return [x for x in re.findall(r"\d+|[^\W\d_]+(?:[\u0980-\u09ff]+[^\W\d_]*)*", (s or "").lower().replace("é", "e")) if x not in NOISE]


def rank(query: str, options: list[tuple[object, str, str]]) -> list[tuple[float, object]]:
    """Average best match of each spoken word. options: (row, main words, extra words such as area)."""
    qs, out = words(query), []
    if not qs:
        return []
    for row, main, extra in options:
        m, e = words(main), words(extra)
        if not m:
            continue

        def best(x, pool):
            return max((100.0 * (x == y) if x.isdigit() or y.isdigit() else fuzz.ratio(x, y) for y in pool), default=0)
        if max(best(x, m) for x in qs) >= 75:
            out.append((sum(max(best(x, m), best(x, e)) for x in qs) / len(qs), row))
    return sorted(out, key=lambda x: -x[0])


def pick(ranked, cutoff=78, gap=6):
    """-> (match, choices). A close second place means ask, never guess."""
    good = [r for r in ranked if r[0] >= cutoff]
    if not good:
        return None, []
    close = [r[1] for r in good if good[0][0] - r[0] < gap]
    return (close[0], []) if len(close) == 1 else (None, close[:3])


def catalog(db: Session, tid):
    cs = db.scalars(select(Customer).where(Customer.tenant_id == tid, Customer.is_active).limit(500)).all()
    ps = db.scalars(select(Product).where(Product.tenant_id == tid, Product.is_active)).all()
    return cs, ps


def dec(v) -> Decimal | None:
    return None if v is None else Decimal(str(v))


def say(db, user: User, key: str, **kw):
    return wa.send_text(db, user.tenant_id, user.phone_e164, t("w." + key, user.preferred_language, **kw))


def handle_message(db: Session, user: User, text=None, audio=None, mime=None, message_id="") -> dict:
    """Returns the extracted JSON and computed maths for the simulator's inspector."""
    lang = user.preferred_language
    user.last_inbound_at = utcnow()
    db.commit()
    customers, products = catalog(db, user.tenant_id)
    try:
        p = parser.parse(text, audio, mime, customers, products)
    except parser.VoiceNeedsKey:
        say(db, user, "voice_needs_key")
        return {}
    except parser.ParserDown:
        say(db, user, "ai_down")
        return {}
    parsed = p.model_dump()
    if user.role == "GODOWN_KEEPER" and p.intent not in ("STOCK_IN", "CHECK_STOCK", "UNKNOWN"):
        say(db, user, "role_denied")
        return {"parsed": parsed}
    ask = p.clarification_needed_bn if lang == "bn" else p.clarification_needed_en
    if p.intent == "UNKNOWN":
        wa.send_text(db, user.tenant_id, user.phone_e164, ask or t("w.unknown", lang))
        return {"parsed": parsed}
    act = PendingAction(tenant_id=user.tenant_id, message_id=message_id or str(uuid.uuid4()), user_id=user.id,
                        parsed_payload_json={**parsed, "_source": "WHATSAPP_VOICE" if audio else "WHATSAPP_TEXT",
                                             "_raw": p.transcript if audio else text},
                        computed_summary_json={}, expires_at=utcnow() + TTL)
    db.add(act)
    db.flush()
    return {"parsed": parsed, "computed": advance(db, user, act)}


def advance(db: Session, user: User, act: PendingAction) -> dict:
    """Resolve names, then answer a query, ask one question, or show the confirm card."""
    data = act.parsed_payload_json
    p, lang = Parsed.model_validate(data), user.preferred_language
    customers, products = catalog(db, user.tenant_id)

    def stop(key=None, **kw):
        act.action_state = "CANCELLED"
        if key:
            say(db, user, key, **kw)
        db.commit()
        return {}

    def choose(key, kind, options, label, **kw):
        wa.send_buttons(db, user.tenant_id, user.phone_e164, t("w." + key, lang, **kw) + "\n" + "\n".join(f"• {label(o)}" for o in options),
                        [(f"{kind}:{act.id}:{o.id}", o.label if kind == "product" else (o.name_bn or o.name) if lang == "bn" else o.name)
                         for o in options])
        return {}

    if p.intent == "REVERSE_VOUCHER":
        if user.role != "OWNER":
            return stop("rev_owner_only")
        vno = (p.voucher_no or "").strip().upper()
        if not vno:
            return stop("voucher_missing")
        tx = db.scalar(select(Transaction).where(Transaction.tenant_id == user.tenant_id, func.upper(Transaction.voucher_no) == vno))
        if not tx:
            return stop("voucher_none", v=vno)
        if tx.status != "POSTED" or tx.type == "REVERSAL":
            return stop("voucher_already_rev", v=tx.voucher_no)
        res = {"reverse_tx_id": str(tx.id), "voucher_no": tx.voucher_no}
        act.computed_summary_json = ser(res)
        wa.send_buttons(db, user.tenant_id, user.phone_e164,
                        f"*{t('w.rev_check', lang)}*\n🔖 {tx.voucher_no}\n" + tx_card(tx, lang),
                        [(f"confirm:{act.id}", t("w.b_rev_confirm", lang)), (f"cancel:{act.id}", t("w.b_cancel", lang))])
        return ser(res)

    customer = product = None
    if data.get("_customer"):
        customer = acc.owned(db, Customer, user.tenant_id, data["_customer"])
    elif p.party_query:
        customer, close = pick(rank(p.party_query, [(c, f"{c.name} {c.name_bn} {c.company_name}", c.area) for c in customers]))
        if close:
            return choose("party_pick", "party", close, lambda c: f"{c.name} ({c.area})", q=p.party_query)
        if not customer and p.intent not in ("STOCK_IN", "CHECK_STOCK"):
            return stop("party_none", q=p.party_query)
    if not customer and p.intent in ("CREDIT_SALE", "PAYMENT_RECEIVED", "CHECK_BALANCE"):
        return stop("party_missing")

    want = f"{p.brand or ''} {p.yarn_spec or ''}".strip()
    if p.intent == "CHECK_STOCK":
        hits = [r for s, r in rank(want, [(x, x.label, "") for x in products]) if s >= 78] if want else products
        wa.send_text(db, user.tenant_id, user.phone_e164, "\n".join(
            "📦 " + t("w.stock_line", lang, p=x.label, bags=num(x.current_stock_units), lbs=num(x.current_stock_units * x.weight_per_unit_lbs))
            for x in hits) or t("w.stock_none", lang))
        return stop()
    if p.intent == "CHECK_BALANCE":
        s = acc.customer_summary(db, user.tenant_id, customer.id)
        wa.send_text(db, user.tenant_id, user.phone_e164, f"👤 *{name(customer, lang)}*\n" + "\n".join(
            f"{t('l.' + a, lang)}: {taka(s[b])}" for a, b in (("total_sales", "total_sales"), ("total_received", "total_received"),
                                                             ("remaining", "remaining"), ("overdue", "overdue"))))
        return stop()

    if p.intent != "PAYMENT_RECEIVED":
        if p.unit_type and p.unit_type.lower() not in ("bag", "bags", "bosta", "বস্তা", "ব্যাগ"):
            return stop("unit")
        if data.get("_product"):
            product = acc.owned(db, Product, user.tenant_id, data["_product"])
        else:
            product, close = pick(rank(want, [(x, x.label, "") for x in products]))
            if close:
                return choose("product_pick", "product", close, lambda x: x.label)
            if not product:
                return stop("product_none")
        if not p.qty_units or p.qty_units <= 0:
            return stop("qty_missing")
    default_rate = False
    if p.intent in acc.SALES and not p.rate_per_lb:
        if not product.default_rate_per_lb:
            return stop("rate_missing")
        default_rate = True
    amount = dec(p.total_amount_override or p.paid_now_amount)
    if p.intent == "PAYMENT_RECEIVED" and not amount:
        return stop("amount_missing")

    entry = dict(type=p.intent, customer_id=customer and customer.id, product_id=product and product.id, qty_units=dec(p.qty_units),
                 rate_per_lb=product.default_rate_per_lb if default_rate else dec(p.rate_per_lb), amount=amount,
                 paid_now_amount=dec(p.paid_now_amount) or Decimal(0), payment_method=p.payment_method,
                 cheque_number=p.cheque_number, cheque_date=parser.as_date(p.cheque_date), payment_term_days=p.payment_term_days)
    try:
        calc = acc.compute(acc.Entry(**entry), customer, product)
    except AppError as e:
        stop()
        wa.send_text(db, user.tenant_id, user.phone_e164, "⚠️ " + e.text(lang))
        return {}
    act.computed_summary_json = ser({"entry": entry, "calc": calc})
    tenant = db.get(Tenant, user.tenant_id)
    notes = []
    if default_rate:
        notes.append(t("w.default_rate", lang))
    if p.confidence < 0.6:
        notes.append(t("w.low_conf", lang))
    if ask := (p.clarification_needed_bn if lang == "bn" else p.clarification_needed_en):
        notes.append("⚠️ " + ask)
    if customer and customer.credit_limit and calc["due_amount"] and \
            acc.customer_summary(db, user.tenant_id, customer.id)["remaining"] + calc["due_amount"] > customer.credit_limit:
        notes.append(t("w.over_credit", lang, limit=taka(customer.credit_limit)))
    if acc.needs_approval(tenant, user, calc["gross_amount"]):
        notes.append(t("w.needs_owner", lang, limit=taka(tenant.approval_threshold_bdt)))
    wa.send_buttons(db, user.tenant_id, user.phone_e164, f"*{t('w.check', lang)}*\n" + card(p.intent, customer, product, calc, lang)
                    + ("\n\n" + "\n".join(notes) if notes else ""),
                    [(f"confirm:{act.id}", t("w.b_confirm", lang)), (f"cancel:{act.id}", t("w.b_cancel", lang))])
    return ser(calc)


def name(c: Customer, lang: str) -> str:
    return (c.name_bn or c.name) if lang == "bn" else c.name


def card(kind, customer, product, calc: dict, lang: str) -> str:
    L = lambda k: t("l." + k, lang)  # noqa: E731
    out = [f"📝 {t('type.' + kind, lang)}"]
    if customer:
        out.append(f"👤 {name(customer, lang)}" + (f" ({customer.area})" if customer.area else ""))
    if product:
        out.append(f"🧵 {product.label}: {num(calc['qty_units'])} {L('bags')} = {num(calc['weight_lbs'])} lbs")
    if calc["rate_per_lb"]:
        out += [f"{L('rate')}: {taka(calc['rate_per_lb'])}", f"{L('gross')}: *{taka(calc['gross_amount'])}*"]
    if calc["paid_now_amount"]:
        out.append(f"{L('paid')}: {taka(calc['paid_now_amount'])} ({t('method.' + calc['payment_method'], lang)})")
    if calc["due_amount"]:
        out += [f"{L('due')}: *{taka(calc['due_amount'])}*", f"{L('due_date')}: {calc['due_date']:%d-%m-%Y}"]
    return "\n".join(out)


def tx_card(tx: Transaction, lang: str) -> str:
    return card(tx.type, tx.customer, tx.product, {k: getattr(tx, k) for k in (
        "qty_units", "weight_lbs", "rate_per_lb", "gross_amount", "paid_now_amount", "due_amount", "due_date", "payment_method")}, lang)


def owners(db: Session, tenant_id) -> list[User]:
    return list(db.scalars(select(User).where(User.tenant_id == tenant_id, User.role == "OWNER", User.is_active)))


def send_posted(db: Session, tx: Transaction, to: User, key="posted"):
    say(db, to, key, v=tx.voucher_no)
    try:
        path = pdf.voucher_file(db, tx, to.preferred_language)
        db.commit()
        wa.send_pdf(db, tx.tenant_id, to.phone_e164, path, f"{tx.voucher_no}.pdf", tx.voucher_no, tx.id)
    except Exception as e:  # the entry is already posted; a PDF problem must not look like a failed sale
        db.rollback()
        log.exception("PDF failed for %s: %s", tx.id, type(e).__name__)


def ask_owners(db: Session, tx: Transaction, sender: User):
    """Approval card for every owner. Outside Meta's 24-hour window only a template is delivered."""
    for o in owners(db, tx.tenant_id):
        lang = o.preferred_language
        head = t("w.owner_ask", lang, who=sender.full_name)
        body = head + "\n" + tx_card(tx, lang)
        ids = [f"approve:{tx.id}", f"reject:{tx.id}"]
        btns = list(zip(ids, (t("w.b_approve", lang), t("w.b_reject", lang))))
        fresh = o.last_inbound_at and utcnow() - o.last_inbound_at < timedelta(hours=23, minutes=50)
        if settings.live and not fresh:
            wa.send_template(db, tx.tenant_id, o.phone_e164, settings.meta_template_approval, lang,
                             [sender.full_name, tx_card(tx, lang)], body, ids, [{"id": i, "title": x} for i, x in btns], tx.id)
        else:
            wa.send_buttons(db, tx.tenant_id, o.phone_e164, body, btns, tx.id)


def submitted(db: Session, tx: Transaction, sender: User):
    """Call after commit for web entries that now wait for an owner."""
    if tx.status == "PENDING_OWNER_APPROVAL":
        ask_owners(db, tx, sender)


def decide(db: Session, owner: User, tx_id, ok: bool) -> Transaction:
    """Owner decision from the dashboard or WhatsApp. The sender is always told."""
    tx = (acc.approve if ok else acc.reject)(db, owner, tx_id)
    act = db.scalar(select(PendingAction).where(PendingAction.transaction_id == tx.id))
    if act:
        act.action_state = "CONFIRMED" if ok else "CANCELLED"
    db.commit()
    sender = tx.creator
    if sender and sender.id != owner.id:
        if ok:
            send_posted(db, tx, sender, "approved")
        else:
            say(db, sender, "rejected", sum=tx_card(tx, sender.preferred_language))
    return tx


def handle_action(db: Session, user: User, button_id: str) -> dict:
    lang = user.preferred_language
    user.last_inbound_at = utcnow()
    db.commit()
    parts = button_id.split(":")
    try:
        verb, ref = parts[0], uuid.UUID(parts[1])
        extra = str(uuid.UUID(parts[2])) if verb in ("party", "product") else None
    except (IndexError, ValueError):
        raise AppError("not_found", 404)
    try:
        if verb in ("approve", "reject"):
            tx = decide(db, user, ref, verb == "approve")
            send_posted(db, tx, user) if verb == "approve" else say(db, user, "reject_ok")
            return {"transaction_id": str(tx.id)}
        act = db.scalar(select(PendingAction).where(PendingAction.id == ref, PendingAction.user_id == user.id)
                        .with_for_update().execution_options(populate_existing=True))
        if not act:
            raise AppError("not_found", 404)
        if act.action_state != "AWAITING_SENDER":
            say(db, user, "expired" if act.action_state == "EXPIRED" else "done_already")
            return {}
        if act.expires_at < utcnow():
            act.action_state = "EXPIRED"
            say(db, user, "expired")
            return {}
        if verb == "cancel":
            act.action_state = "CANCELLED"
            say(db, user, "cancelled")
        elif verb in ("party", "product"):
            act.parsed_payload_json = {**act.parsed_payload_json, "_customer" if verb == "party" else "_product": extra}
            return {"computed": advance(db, user, act)}
        elif verb == "confirm" and act.computed_summary_json:
            src = act.parsed_payload_json
            if rev_id := act.computed_summary_json.get("reverse_tx_id"):
                rev = acc.reverse(db, user, uuid.UUID(rev_id), reason=src.get("_raw") or "WhatsApp reversal")
                act.transaction_id = rev.id
                act.action_state = "CONFIRMED"
                db.commit()
                say(db, user, "rev_done", v=act.computed_summary_json["voucher_no"], rv=rev.voucher_no)
                return {"transaction_id": str(rev.id)}
            e = dict(act.computed_summary_json["entry"])
            for k in ("qty_units", "rate_per_lb", "amount", "paid_now_amount"):
                e[k] = dec(e[k])
            e["cheque_date"] = parser.as_date(e["cheque_date"])
            tx = acc.create(db, user, acc.Entry(**e), src["_source"], src["_raw"],
                            dec(min(max(src.get("confidence") or 0, 0), 1)))
            act.transaction_id = tx.id
            act.action_state = "CONFIRMED" if tx.status == "POSTED" else "AWAITING_OWNER"
            db.commit()
            if tx.status == "POSTED":
                send_posted(db, tx, user)
            else:
                say(db, user, "sent_owner")
                ask_owners(db, tx, user)
            return {"transaction_id": str(tx.id)}
        return {}
    except AppError as e:
        db.rollback()
        wa.send_text(db, user.tenant_id, user.phone_e164, "⚠️ " + e.text(lang))
        return {}
