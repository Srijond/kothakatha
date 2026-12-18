"use client";
import { useState } from "react";
import { AlertTriangle } from "lucide-react";
import { api, useApi, useApp, type Key } from "@/lib/app";
import { num, taka, todayBD } from "@/lib/format";
import type { Customer, Product, Tx } from "@/lib/types";
import { Btn, Field, Load, Modal } from "./ui";

export type EntryKind = "sale" | "payment" | "stock";
const METHODS = ["CASH", "BANK", "BKASH", "NAGAD", "RTGS", "CHEQUE"];
const round = (n: number) => Math.round(n * 100) / 100;

export default function EntryModal({ kind, customerId, onClose }: { kind: EntryKind; customerId?: string; onClose: () => void }) {
  const { t, me, pick, toast, changed, errText } = useApp();
  const cs = useApi<Customer[]>(kind === "stock" ? null : "/customers"), ps = useApi<Product[]>(kind === "payment" ? null : "/products");
  const [f, setF] = useState({ customer: customerId || "", product: "", qty: "", rate: "", paid: "", terms: "", amount: "", method: "CASH", chq: "", chqDate: "", date: todayBD(), notes: "", full: false });
  const [busy, setBusy] = useState(false), [err, setErr] = useState("");
  const set = (v: Partial<typeof f>) => setF(x => ({ ...x, ...v }));
  const c = cs.data?.find(x => x.id === f.customer), p = ps.data?.find(x => x.id === f.product);
  // Preview only. The server computes the amounts that are saved.
  const gross = kind === "sale" ? round(round(+f.qty * +(p?.weight_per_unit_lbs || 0)) * +f.rate) : +f.amount;
  const paid = f.full ? gross : +f.paid, due = round(gross - paid);
  const moneyIn = kind === "payment" || (kind === "sale" && paid > 0);
  const limit = me?.tenant?.approval_threshold_bdt || "0", needs = me?.role === "MANAGER" && gross > +limit;

  async function save(e: React.FormEvent) {
    e.preventDefault(); setBusy(true); setErr("");
    try {
      const tx = await api<Tx>("/transactions", { body: { type: kind === "sale" ? (f.full ? "CASH_SALE" : "CREDIT_SALE") : kind === "payment" ? "PAYMENT_RECEIVED" : "STOCK_IN",
        customer_id: f.customer || null, product_id: f.product || null, qty_units: f.qty || null, rate_per_lb: f.rate || null, amount: f.amount || null, paid_now_amount: f.full ? "0" : f.paid || "0",
        payment_method: moneyIn ? f.method : null, cheque_number: f.chq || null, cheque_date: f.chqDate || null, entry_date: f.date, payment_term_days: f.terms === "" ? null : +f.terms, notes: f.notes } });
      toast(tx.status === "POSTED" ? t("e.saved", { v: tx.voucher_no || "" }) : t("e.sent")); changed(); onClose();
    } catch (x) { setErr(errText(x)); setBusy(false); }
  }
  const money = (k: "qty" | "rate" | "paid" | "amount", req = true) => <input className="input" type="number" inputMode="decimal" min="0" step="0.01" required={req} value={f[k]} onChange={e => set({ [k]: e.target.value })} />;
  const ready = (kind === "stock" || cs.data) && (kind === "payment" || ps.data);
  return <Modal title={t(`add.${kind}.t` as Key)} onClose={onClose}><Load data={ready} error={cs.error || ps.error} retry={() => { cs.reload(); ps.reload(); }}>
    <form onSubmit={save} className="space-y-4">
      {kind !== "stock" && <Field label={t(kind === "payment" ? "e.customer_pay" : "e.customer")} hint={c && t("e.now_due", { n: taka(c.remaining) })}>
        <select className="input" required={!f.full} value={f.customer} onChange={e => set({ customer: e.target.value })}><option value="">{f.full ? t("t.walkin") : t("e.choose")}</option>
          {cs.data?.filter(x => x.is_active || x.id === customerId).sort((a, b) => a.name.localeCompare(b.name)).map(x => <option key={x.id} value={x.id}>{pick(x.name_bn, x.name)} ({x.area || phoneEnd(x)})</option>)}</select></Field>}
      {kind !== "payment" && <><Field label={t("e.product")} hint={p && t("e.in_stock", { n: num(p.current_stock_units) })}>
        <select className="input" required value={f.product} onChange={e => { const n = ps.data?.find(x => x.id === e.target.value); set({ product: e.target.value, rate: n?.default_rate_per_lb && +n.default_rate_per_lb ? String(+n.default_rate_per_lb) : "" }); }}>
          <option value="">{t("e.choose")}</option>{ps.data?.filter(x => x.is_active).map(x => <option key={x.id} value={x.id}>{x.label}</option>)}</select></Field>
        <div className="grid grid-cols-2 gap-3"><Field label={t("e.qty")}>{money("qty")}</Field>{kind === "sale" && <Field label={t("e.rate")}>{money("rate")}</Field>}</div></>}
      {kind === "sale" && <><label className="flex min-h-11 items-center gap-3 font-medium"><input type="checkbox" className="size-5 accent-brand" checked={f.full} onChange={e => set({ full: e.target.checked })} />{t("e.full_cash")}</label>
        {!f.full && <div className="grid grid-cols-2 gap-3"><Field label={t("e.paid")}>{money("paid", false)}</Field>
          <Field label={t("e.terms")}><input className="input" type="number" min="0" max="3650" placeholder={String(c?.default_payment_terms_days ?? 15)} value={f.terms} onChange={e => set({ terms: e.target.value })} /></Field></div>}</>}
      {kind === "payment" && <Field label={t("e.amount")}>{money("amount")}</Field>}
      {moneyIn && <fieldset><legend className="mb-1 font-medium">{t("e.method")}</legend><div className="grid grid-cols-3 gap-2">{METHODS.map(m =>
        <button type="button" key={m} aria-pressed={f.method === m} onClick={() => set({ method: m })} className={`min-h-11 rounded-lg border font-medium ${f.method === m ? "border-brand bg-teal-50 text-brand-dark" : "border-line"}`}>{t(`method.${m}` as Key)}</button>)}</div></fieldset>}
      {moneyIn && f.method === "CHEQUE" && <div className="grid grid-cols-2 gap-3"><Field label={t("e.cheque_no")}><input className="input" required maxLength={50} value={f.chq} onChange={e => set({ chq: e.target.value })} /></Field>
        <Field label={t("e.cheque_date")}><input className="input" type="date" required value={f.chqDate} onChange={e => set({ chqDate: e.target.value })} /></Field></div>}
      <div className="grid grid-cols-2 gap-3"><Field label={t("e.date")}><input className="input" type="date" required max={todayBD()} value={f.date} onChange={e => set({ date: e.target.value })} /></Field>
        <Field label={t("e.notes")}><input className="input" value={f.notes} onChange={e => set({ notes: e.target.value })} /></Field></div>
      {gross > 0 && <div className="space-y-1 rounded-xl bg-page p-4">
        {kind === "sale" && <><Row a={t("e.bill")} b={taka(gross)} /><Row a={t("t.paid")} b={taka(paid)} c="text-emerald-700" /><Row a={t("e.will_due")} b={taka(due)} c="text-orange-700 text-lg font-bold" /></>}
        {kind === "payment" && c && <Row a={t("e.after")} b={taka(round(+c.remaining - gross))} c="text-orange-700 text-lg font-bold" />}</div>}
      {needs && <p className="flex gap-2 rounded-lg bg-amber-100 p-3 text-amber-950"><AlertTriangle className="shrink-0" size={20} />{t("e.needs_owner", { n: taka(limit) })}</p>}
      {err && <p role="alert" className="rounded-lg bg-red-50 p-3 font-medium text-red-800">{err}</p>}
      <Btn kind={kind === "payment" ? "jama" : "main"} type="submit" busy={busy} className="w-full">{t("e.save")}</Btn>
    </form></Load></Modal>;
}
const phoneEnd = (c: Customer) => c.phone_e164?.slice(-4) || c.code;
const Row = ({ a, b, c = "" }: { a: string; b: string; c?: string }) => <div className="flex items-baseline justify-between"><span>{a}</span><span className={`font-semibold ${c}`}>{b}</span></div>;
