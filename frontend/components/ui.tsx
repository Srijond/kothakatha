"use client";
import { useEffect, useRef, useState } from "react";
import { AlertTriangle, CheckCircle2, Clock, FileSpreadsheet, Globe, Loader2, MessageCircle, Mic, RotateCcw, X, XCircle } from "lucide-react";
import { useApp, type Key } from "@/lib/app";
import { addDays, todayBD } from "@/lib/format";

type BtnKind = "main" | "plain" | "danger" | "jama";
const KIND: Record<BtnKind, string> = { main: "bg-brand text-white hover:bg-brand-dark", plain: "border border-line bg-white hover:bg-page", danger: "bg-red-700 text-white hover:bg-red-800", jama: "bg-emerald-700 text-white hover:bg-emerald-800" };
export const btn = (k: BtnKind = "plain", sm = false) => `inline-flex items-center justify-center gap-2 rounded-lg font-semibold whitespace-nowrap ${sm ? "min-h-9 px-3 text-sm" : "min-h-11 px-4"} ${KIND[k]}`;

export function Btn({ kind = "plain", sm, busy, children, className = "", ...p }: React.ButtonHTMLAttributes<HTMLButtonElement> & { kind?: BtnKind; sm?: boolean; busy?: boolean }) {
  return <button type="button" {...p} disabled={busy || p.disabled} className={`${btn(kind, sm)} ${className}`}>{busy && <Loader2 className="animate-spin" size={18} />}{children}</button>;
}
export function Page({ title, q, actions, children }: { title: string; q: string; actions?: React.ReactNode; children: React.ReactNode }) {
  return <div className="space-y-5"><div className="flex flex-wrap items-center justify-between gap-3">
    <div><h1 className="text-2xl font-bold">{title}</h1><p className="text-soft">{q}</p></div><div className="flex flex-wrap gap-2">{actions}</div></div>{children}</div>;
}
export function Field({ label, hint, children }: { label: string; hint?: React.ReactNode; children: React.ReactNode }) {
  return <label className="block"><span className="mb-1 block font-medium">{label}</span>{children}{hint && <span className="mt-1 block text-sm text-soft">{hint}</span>}</label>;
}
export function Modal({ title, onClose, children, wide }: { title: string; onClose: () => void; children: React.ReactNode; wide?: boolean }) {
  const ref = useRef<HTMLDialogElement>(null);
  const { t } = useApp();
  useEffect(() => { const d = ref.current; if (d && !d.open) d.showModal(); }, []);
  return <dialog ref={ref} onCancel={e => { e.preventDefault(); onClose(); }} aria-label={title}
    className={`max-h-[94dvh] w-[min(96vw,${wide ? "46rem" : "32rem"})] rounded-2xl bg-white p-0 shadow-2xl`} style={{ width: `min(96vw, ${wide ? "46rem" : "32rem"})` }}>
    <div className="sticky top-0 z-10 flex items-center justify-between border-b border-line bg-white px-5 py-3"><h2 className="text-lg font-bold">{title}</h2>
      <button type="button" onClick={onClose} aria-label={t("close")} className="grid size-10 place-items-center rounded-lg hover:bg-page"><X /></button></div>
    <div className="p-5">{children}</div></dialog>;
}
export function Confirm({ title, text, yes, kind = "danger", onYes, onClose, children }: { title: string; text?: string; yes: string; kind?: BtnKind; onYes: () => Promise<unknown>; onClose: () => void; children?: React.ReactNode }) {
  const { t, fail } = useApp();
  const [busy, setBusy] = useState(false);
  return <Modal title={title} onClose={onClose}><div className="space-y-4">{text && <p>{text}</p>}{children}
    <div className="flex justify-end gap-2"><Btn onClick={onClose}>{t("cancel")}</Btn>
      <Btn kind={kind} busy={busy} onClick={async () => { setBusy(true); try { await onYes(); onClose(); } catch (e) { fail(e); setBusy(false); } }}>{yes}</Btn></div></div></Modal>;
}
/** Loading, error and empty handling for every data block. */
export function Load({ data, error, retry, children }: { data: unknown; error: unknown; retry: () => void; children: React.ReactNode }) {
  const { t, errText } = useApp();
  if (error && !data) return <div className="card flex flex-col items-center gap-3 p-8 text-center"><AlertTriangle className="text-red-700" /><p>{errText(error)}</p><Btn onClick={retry}>{t("retry")}</Btn></div>;
  if (!data) return <div className="card flex items-center justify-center gap-2 p-10 text-soft"><Loader2 className="animate-spin" />{t("loading")}</div>;
  return <>{children}</>;
}
export function Empty({ title, text, children }: { title: string; text?: string; children?: React.ReactNode }) {
  return <div className="card flex flex-col items-center gap-2 px-6 py-12 text-center"><p className="text-lg font-semibold">{title}</p>{text && <p className="max-w-md text-soft">{text}</p>}<div className="mt-3 flex flex-wrap justify-center gap-2">{children}</div></div>;
}
const ST: Record<string, [string, typeof Clock]> = { POSTED: ["bg-emerald-50 text-emerald-800", CheckCircle2], PENDING_OWNER_APPROVAL: ["bg-amber-100 text-amber-900", Clock],
  PENDING_USER_CONFIRM: ["bg-amber-100 text-amber-900", Clock], CANCELLED: ["bg-stone-100 text-stone-700", XCircle], REVERSED: ["bg-red-50 text-red-800", RotateCcw] };
export function Status({ s }: { s: string }) {
  const { t } = useApp(); const [c, I] = ST[s] || ST.CANCELLED;
  return <span className={`inline-flex items-center gap-1 whitespace-nowrap rounded-full px-2.5 py-1 text-sm font-medium ${c}`}><I size={14} />{t(`status.${s}` as Key)}</span>;
}
const SRC: Record<string, typeof Mic> = { WHATSAPP_VOICE: Mic, WHATSAPP_TEXT: MessageCircle, WEB_UI: Globe, BULK_IMPORT: FileSpreadsheet };
export function Source({ s }: { s: string }) {
  const { t } = useApp(); const I = SRC[s] || Globe;
  return <span className="inline-flex items-center gap-1 whitespace-nowrap text-sm text-soft"><I size={15} />{t(`source.${s}` as Key)}</span>;
}
export function Tabs<T extends string>({ value, onChange, items }: { value: T; onChange: (v: T) => void; items: [T, string][] }) {
  return <div role="group" className="flex flex-wrap gap-1 rounded-lg border border-line bg-white p-1">{items.map(([v, l]) =>
    <button key={v} type="button" aria-pressed={v === value} onClick={() => onChange(v)} className={`min-h-9 rounded-md px-3 font-medium ${v === value ? "bg-brand text-white" : "hover:bg-page"}`}>{l}</button>)}</div>;
}
export type Range = { from: string; to: string };
export function usePeriod(all = false) {
  const { t } = useApp();
  type P = "today" | "week" | "month" | "custom" | "all";
  const [p, setP] = useState<P>(all ? "all" : "today");
  const now = todayBD();
  const [c, setC] = useState<Range>({ from: addDays(now, -29), to: now });
  const dow = (new Date(now + "T00:00:00Z").getUTCDay() + 1) % 7; // the business week starts on Saturday
  const range: Range = p === "all" ? { from: "", to: "" } : p === "custom" ? c : { to: now, from: p === "today" ? now : p === "week" ? addDays(now, -dow) : now.slice(0, 8) + "01" };
  const items: [P, string][] = [...(all ? [["all", t("period.all")] as [P, string]] : []), ["today", t("period.today")], ["week", t("period.week")], ["month", t("period.month")], ["custom", t("period.custom")]];
  const ui = <div className="flex flex-wrap items-center gap-2"><Tabs value={p} onChange={setP} items={items} />
    {p === "custom" && <span className="flex items-center gap-2"><input aria-label={t("from")} type="date" className="input !w-40" max={c.to} value={c.from} onChange={e => setC({ ...c, from: e.target.value })} />–
      <input aria-label={t("to")} type="date" className="input !w-40" min={c.from} value={c.to} onChange={e => setC({ ...c, to: e.target.value })} /></span>}</div>;
  return { range, qs: `date_from=${range.from}&date_to=${range.to}`.replace(/date_\w+=(&|$)/g, ""), ui };
}
