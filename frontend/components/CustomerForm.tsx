"use client";
import { useState } from "react";
import { api, useApp } from "@/lib/app";
import { phone } from "@/lib/format";
import type { Customer } from "@/lib/types";
import { Btn, Field, Modal } from "./ui";

export default function CustomerForm({ c, onClose }: { c?: Customer; onClose: () => void }) {
  const { t, me, toast, changed, errText } = useApp(), owner = me?.role === "OWNER";
  const [f, setF] = useState({ name: c?.name || "", name_bn: c?.name_bn || "", phone: phone(c?.phone_e164), company_name: c?.company_name || "", area: c?.area || "", credit_limit: String(+(c?.credit_limit || 0)),
    default_payment_terms_days: String(c?.default_payment_terms_days ?? 15), opening_balance: "0", notes: c?.notes || "", is_active: c?.is_active ?? true });
  const [err, setErr] = useState(""), [busy, setBusy] = useState(false);
  const inp = (k: keyof typeof f, p: React.InputHTMLAttributes<HTMLInputElement> = {}) => <input className="input" value={String(f[k])} onChange={e => setF({ ...f, [k]: e.target.value })} {...p} />;
  async function save(e: React.FormEvent) {
    e.preventDefault(); setBusy(true); setErr("");
    const { opening_balance, is_active, credit_limit, ...rest } = f, base = { ...rest, default_payment_terms_days: +f.default_payment_terms_days || 0 };
    try {
      if (c) await api("/customers/" + c.id, { method: "PATCH", body: owner ? { ...base, credit_limit: credit_limit || "0", is_active } : base });
      else await api("/customers", { body: owner ? { ...base, credit_limit: credit_limit || "0", opening_balance: opening_balance || "0" } : base });
      toast(t("saved")); changed(); onClose();
    } catch (x) { setErr(errText(x)); setBusy(false); }
  }
  return <Modal title={t(c ? "c.edit" : "c.add")} onClose={onClose}><form onSubmit={save} className="space-y-4">
    <Field label={t("c.name")}>{inp("name", { required: true, maxLength: 200 })}</Field><Field label={t("c.name_bn")}>{inp("name_bn")}</Field>
    <div className="grid grid-cols-2 gap-3"><Field label={t("c.phone")}>{inp("phone", { inputMode: "tel", placeholder: "01XXXXXXXXX" })}</Field><Field label={t("c.area")}>{inp("area")}</Field></div>
    <Field label={t("c.company")}>{inp("company_name")}</Field>
    <div className="grid grid-cols-2 gap-3">{owner && <Field label={t("c.limit")}>{inp("credit_limit", { type: "number", min: 0, step: "0.01" })}</Field>}<Field label={t("c.terms")}>{inp("default_payment_terms_days", { type: "number", min: 0, max: 3650 })}</Field>
      {owner && !c && <Field label={t("c.opening")}>{inp("opening_balance", { type: "number", step: "0.01" })}</Field>}</div>
    <Field label={t("c.notes")}>{inp("notes")}</Field>
    {c && owner && <label className="flex min-h-11 items-center gap-3 font-medium"><input type="checkbox" className="size-5 accent-brand" checked={f.is_active} onChange={e => setF({ ...f, is_active: e.target.checked })} />{t("c.active")}</label>}
    {err && <p role="alert" className="rounded-lg bg-red-50 p-3 font-medium text-red-800">{err}</p>}<Btn kind="main" type="submit" busy={busy} className="w-full">{t("save")}</Btn></form></Modal>;
}
