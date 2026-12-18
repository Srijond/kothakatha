"use client";
import { useState } from "react";
import { CheckCircle2, Copy, FlaskConical, Pencil, Radio, UserPlus, XCircle } from "lucide-react";
import { Btn, Confirm, Field, Load, Modal, Page } from "@/components/ui";
import { api, useApi, useApp, type Key } from "@/lib/app";
import { phone } from "@/lib/format";
import type { Me, Role, Staff } from "@/lib/types";

interface S { name: string; name_bn: string; address: string; phone: string; default_language: string; approval_threshold_bdt: string; default_bag_weight_lbs: string; evening_digest_time: string; whatsapp: { mode: string; webhook_url: string; credentials_set: boolean; gemini_set: boolean } }
const ROLES: Role[] = ["OWNER", "MANAGER", "GODOWN_KEEPER"];
function StaffForm({ s, onClose }: { s?: Staff; onClose: () => void }) {
  const { t, me, toast, changed, errText } = useApp(), [f, setF] = useState({ full_name: s?.full_name || "", phone: phone(s?.phone_e164), password: "", role: s?.role || "MANAGER", preferred_language: s?.preferred_language || "bn" }), [on, setOn] = useState(s?.is_active ?? true), [err, setErr] = useState(""), [busy, setBusy] = useState(false), self = s?.id === me?.id;
  async function save(e: React.FormEvent) { e.preventDefault(); setBusy(true); const { password, ...r } = f; try { await api(s ? "/users/" + s.id : "/users", { method: s ? "PATCH" : "POST", body: s ? { ...r, is_active: on, ...(password && { password }) } : f }); toast(t("saved")); changed(); onClose(); } catch (x) { setErr(errText(x)); setBusy(false); } }
  return <Modal title={t(s ? "s.staff.edit" : "s.staff.add")} onClose={onClose}><form onSubmit={save} className="space-y-4"><Field label={t("c.name")}><input className="input" required value={f.full_name} onChange={e => setF({ ...f, full_name: e.target.value })} /></Field>
    <Field label={t("c.phone") + " (WhatsApp)"}><input className="input" required inputMode="tel" placeholder="01XXXXXXXXX" value={f.phone} onChange={e => setF({ ...f, phone: e.target.value })} /></Field>
    <fieldset disabled={self} className="space-y-2"><legend className="mb-1 font-medium">{t("s.role")}</legend>{ROLES.map(r => <label key={r} className={`flex cursor-pointer gap-3 rounded-lg border p-3 ${f.role === r ? "border-brand bg-teal-50" : "border-line"}`}><input type="radio" name="role" className="mt-1 size-5 accent-brand" checked={f.role === r} onChange={() => setF({ ...f, role: r })} /><span><b>{t(`role.${r}`)}</b><span className="block text-sm text-soft">{t(`role.${r}.d` as Key)}</span></span></label>)}</fieldset>
    <Field label={t(s ? "s.newpass" : "s.pass")}><input className="input" type="password" autoComplete="new-password" minLength={8} required={!s} value={f.password} onChange={e => setF({ ...f, password: e.target.value })} /></Field>
    {s && !self && <label className="flex min-h-11 items-center gap-3 font-medium"><input type="checkbox" className="size-5 accent-brand" checked={on} onChange={e => setOn(e.target.checked)} />{t("c.active")}</label>}
    {err && <p role="alert" className="rounded-lg bg-red-50 p-3 font-medium text-red-800">{err}</p>}<Btn kind="main" type="submit" busy={busy} className="w-full">{t("save")}</Btn></form></Modal>;
}
function Company({ s }: { s: S }) {
  const { t, toast, fail, setMe } = useApp(), [f, setF] = useState({ name: s.name, name_bn: s.name_bn, address: s.address, phone: s.phone, default_language: s.default_language, approval_threshold_bdt: String(+s.approval_threshold_bdt), default_bag_weight_lbs: String(+s.default_bag_weight_lbs), evening_digest_time: s.evening_digest_time.slice(0, 5) }), [busy, setBusy] = useState(false);
  const inp = (k: keyof typeof f, p: React.InputHTMLAttributes<HTMLInputElement> = {}) => <input className="input" value={f[k]} onChange={e => setF({ ...f, [k]: e.target.value })} {...p} />;
  return <form className="card space-y-5 p-5" onSubmit={async e => { e.preventDefault(); setBusy(true); try { await api("/settings", { method: "PATCH", body: f }); setMe(await api<Me>("/auth/me")); toast(t("saved")); } catch (x) { fail(x); } setBusy(false); }}>
    <h2 className="text-lg font-bold">{t("s.company")}</h2><div className="grid gap-4 sm:grid-cols-2"><Field label={t("s.name")}>{inp("name", { required: true })}</Field><Field label={t("s.name_bn")}>{inp("name_bn")}</Field><Field label={t("s.address")}>{inp("address")}</Field><Field label={t("s.phone")}>{inp("phone")}</Field></div>
    <h2 className="text-lg font-bold">{t("s.rules")}</h2><div className="grid gap-4 sm:grid-cols-2"><Field label={t("s.threshold") + " (৳)"} hint={t("s.threshold.d")}>{inp("approval_threshold_bdt", { type: "number", min: 0, step: "0.01", required: true })}</Field><Field label={t("s.digest")} hint={t("s.digest.d")}>{inp("evening_digest_time", { type: "time", required: true })}</Field><Field label={t("s.bag")}>{inp("default_bag_weight_lbs", { type: "number", min: 0.01, step: "0.01", required: true })}</Field>
      <Field label={t("s.lang")}><select className="input" value={f.default_language} onChange={e => setF({ ...f, default_language: e.target.value })}><option value="bn">বাংলা</option><option value="en">English</option></select></Field></div><Btn kind="main" type="submit" busy={busy}>{t("save")}</Btn></form>;
}
function Password() {
  const { t, toast, fail } = useApp(), [a, setA] = useState(""), [b, setB] = useState("");
  return <form className="card space-y-4 p-5" onSubmit={async e => { e.preventDefault(); try { await api("/auth/me", { method: "PATCH", body: { current_password: a, new_password: b } }); toast(t("saved")); setA(""); setB(""); } catch (x) { fail(x); } }}><h2 className="text-lg font-bold">{t("s.password")}</h2>
    <Field label={t("s.curpass")}><input className="input" type="password" required autoComplete="current-password" value={a} onChange={e => setA(e.target.value)} /></Field><Field label={t("s.pass")}><input className="input" type="password" required minLength={8} autoComplete="new-password" value={b} onChange={e => setB(e.target.value)} /></Field><Btn type="submit">{t("save")}</Btn></form>;
}
export default function P() {
  const { t, toast, fail } = useApp(), s = useApi<S>("/settings"), us = useApi<Staff[]>("/users"), [form, setForm] = useState<Staff | "new" | null>(null), [ask, setAsk] = useState(false), w = s.data?.whatsapp, live = w?.mode === "live";
  const job = async (p: string) => { const r = await api("/jobs/" + p, { method: "POST" }); toast(t("s.sent_n", { n: r.sent })); };
  return <Page title={t("nav.settings")} q={t("q.settings")}><Load data={s.data && us.data} error={s.error || us.error} retry={() => { s.reload(); us.reload(); }}><div className="grid items-start gap-5 xl:grid-cols-2"><div className="space-y-5">
    {s.data && <Company s={s.data} />}<Password /></div><div className="space-y-5">
    <section className="card p-5"><div className="flex items-start justify-between gap-2"><div><h2 className="text-lg font-bold">{t("s.staff")}</h2><p className="text-sm text-soft">{t("s.staff.d")}</p></div><Btn onClick={() => setForm("new")}><UserPlus size={18} />{t("s.staff.add")}</Btn></div>
      <ul className="mt-3 divide-y divide-line">{us.data?.map(u => <li key={u.id} className="flex items-center justify-between gap-2 py-3"><div><div className="font-semibold">{u.full_name} {!u.is_active && <span className="text-sm text-red-700">({t("off")})</span>}</div><div className="text-sm text-soft">{t(`role.${u.role}`)} · {phone(u.phone_e164)}</div></div><Btn sm onClick={() => setForm(u)}><Pencil size={15} />{t("edit")}</Btn></li>)}</ul></section>
    {w && <section className="card space-y-4 p-5"><h2 className="text-lg font-bold">{t("s.wa")}</h2><div className={`flex gap-3 rounded-xl p-4 ${live ? "bg-emerald-50 text-emerald-900" : "bg-amber-100 text-amber-950"}`}>{live ? <Radio /> : <FlaskConical />}<div><b>{t(live ? "s.live" : "s.mock")}</b><div>{t(live ? "s.live.d" : "s.mock.d")}</div></div></div>
      <div className="flex items-center gap-2">{w.gemini_set ? <CheckCircle2 className="text-emerald-700" /> : <XCircle className="text-red-700" />}{t(w.gemini_set ? "s.gemini.ok" : "s.gemini.no")}</div>
      <Field label={t("s.webhook")}><span className="flex gap-2"><input className="input" readOnly value={w.webhook_url} /><Btn onClick={() => navigator.clipboard.writeText(w.webhook_url).then(() => toast(t("s.copied")), fail)}><Copy size={17} />{t("s.copy")}</Btn></span></Field>
      <div><div className="mb-2 font-medium">{t("s.jobs")}</div><div className="flex flex-wrap gap-2"><Btn onClick={() => setAsk(true)}>{t("s.run.remind")}</Btn><Btn onClick={() => job("send-evening-digest").catch(fail)}>{t("s.run.digest")}</Btn></div></div></section>}</div></div></Load>
    {form && <StaffForm s={form === "new" ? undefined : form} onClose={() => setForm(null)} />}{ask && <Confirm kind="main" title={t("s.run.remind")} text={t("s.run.remind.t")} yes={t("c.remind.send")} onClose={() => setAsk(false)} onYes={() => job("send-reminders")} />}</Page>;
}
