"use client";
import { useState } from "react";
import { AlertTriangle, CheckCircle2, Pencil, Plus } from "lucide-react";
import { Btn, Empty, Field, Load, Modal, Page } from "@/components/ui";
import { api, useApi, useApp } from "@/lib/app";
import { num, taka } from "@/lib/format";
import type { Product } from "@/lib/types";

function Form({ p, onClose }: { p?: Product; onClose: () => void }) {
  const { t, me, toast, changed, errText } = useApp();
  const [f, setF] = useState({ brand: p?.brand || "", yarn_spec: p?.yarn_spec || "", weight_per_unit_lbs: String(+(p?.weight_per_unit_lbs || me?.tenant?.default_bag_weight_lbs || 100)), default_rate_per_lb: String(+(p?.default_rate_per_lb || 0)), low_stock_units: String(+(p?.low_stock_units || 20)), opening_stock: "0" });
  const [on, setOn] = useState(p?.is_active ?? true), [err, setErr] = useState(""), [busy, setBusy] = useState(false);
  const inp = (k: keyof typeof f, n = true) => <input className="input" required {...(n ? { type: "number", min: 0, step: "0.01" } : { maxLength: 100 })} value={f[k]} onChange={e => setF({ ...f, [k]: e.target.value })} />;
  async function save(e: React.FormEvent) { e.preventDefault(); setBusy(true); const { opening_stock, ...rest } = f;
    try { await api(p ? "/products/" + p.id : "/products", { method: p ? "PATCH" : "POST", body: p ? { ...rest, is_active: on } : { ...rest, opening_stock } }); toast(t("saved")); changed(); onClose(); } catch (x) { setErr(errText(x)); setBusy(false); } }
  return <Modal title={t(p ? "stock.edit" : "stock.add")} onClose={onClose}><form onSubmit={save} className="space-y-4"><div className="grid grid-cols-2 gap-3"><Field label={t("stock.brand")}>{inp("brand", false)}</Field><Field label={t("stock.spec")}>{inp("yarn_spec", false)}</Field></div>
    <Field label={t("stock.rate")}>{inp("default_rate_per_lb")}</Field><Field label={t("stock.weight")}>{inp("weight_per_unit_lbs")}</Field><Field label={t("stock.lowat")}>{inp("low_stock_units")}</Field>{!p && <Field label={t("stock.opening")}>{inp("opening_stock")}</Field>}
    {p && <label className="flex min-h-11 items-center gap-3 font-medium"><input type="checkbox" className="size-5 accent-brand" checked={on} onChange={e => setOn(e.target.checked)} />{t("c.active")}</label>}
    {err && <p role="alert" className="rounded-lg bg-red-50 p-3 font-medium text-red-800">{err}</p>}<Btn kind="main" type="submit" busy={busy} className="w-full">{t("save")}</Btn></form></Modal>;
}
export default function P() {
  const { t, me } = useApp(), { data, error, reload } = useApi<Product[]>("/products"), [form, setForm] = useState<Product | "new" | null>(null), owner = me?.role === "OWNER";
  const add = owner && <Btn kind="main" onClick={() => setForm("new")}><Plus size={18} />{t("stock.add")}</Btn>;
  return <Page title={t("nav.stock")} q={t("q.stock")} actions={add}><Load data={data} error={error} retry={reload}>{data?.length === 0 ? <Empty title={t("stock.add")}>{add}</Empty> :
    <ul className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">{data?.filter(p => p.is_active || owner).map(p => <li key={p.id} className={`card p-4 ${p.is_active ? "" : "opacity-60"}`}><div className="flex justify-between gap-2"><div className="text-lg font-semibold">{p.label}</div>{owner && <Btn sm onClick={() => setForm(p)}><Pencil size={15} />{t("edit")}</Btn>}</div>
      <div className="mt-1 text-3xl font-bold">{num(p.current_stock_units)} <span className="text-base font-medium text-soft">{t("stock.bags")}</span></div><div className="text-soft">{num(+p.current_stock_units * +p.weight_per_unit_lbs)} {t("stock.lbs")}{p.default_rate_per_lb && ` · ${taka(p.default_rate_per_lb)} / ${t("stock.lbs")}`}</div>
      <div className={`mt-3 inline-flex items-center gap-1 font-medium ${p.low ? "text-red-700" : "text-emerald-700"}`}>{p.low ? <AlertTriangle size={17} /> : <CheckCircle2 size={17} />}{t(p.low ? "stock.low" : "stock.ok")}</div></li>)}</ul>}</Load>
    {form && <Form p={form === "new" ? undefined : form} onClose={() => setForm(null)} />}</Page>;
}
