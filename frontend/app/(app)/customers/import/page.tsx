"use client";
import Link from "next/link";
import { useState } from "react";
import { AlertTriangle, ArrowLeft, CheckCircle2, Download, Loader2, UploadCloud, XCircle } from "lucide-react";
import { Btn, btn, Page } from "@/components/ui";
import { api, useApp, type Key } from "@/lib/app";
import { phone, taka } from "@/lib/format";

type Msg = { bn: string; en: string };
interface R { row: number; data: Record<string, string>; errors: Msg[]; warnings: Msg[]; duplicate_id: string | null; status: "valid" | "warning" | "error" }
interface Done { created: number; updated: number; skipped: number; failed: unknown[]; error_csv: string | null }
const LOOK = { valid: ["bg-emerald-50 text-emerald-800", CheckCircle2], warning: ["bg-amber-100 text-amber-900", AlertTriangle], error: ["bg-red-50 text-red-800", XCircle] } as const;

export default function P() {
  const { t, lang, fail } = useApp();
  const [rows, setRows] = useState<{ rows: R[]; counts: Record<R["status"], number> } | null>(null), [dec, setDec] = useState<Record<string, string>>({}), [done, setDone] = useState<Done | null>(null), [busy, setBusy] = useState(false), [over, setOver] = useState(false);
  async function up(f?: File) { if (!f) return; setBusy(true); const b = new FormData(); b.append("file", f); try { setRows(await api("/customers/import/preview", { body: b })); setDec({}); } catch (e) { fail(e); } setBusy(false); }
  async function go() { setBusy(true); try { setDone(await api(`/customers/import/commit?lang=${lang}`, { body: { rows: rows!.rows.map(r => ({ row: r.row, data: r.data })), decisions: dec } })); } catch (e) { fail(e); } setBusy(false); }
  function dl() { const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([done!.error_csv!], { type: "text/csv" })); a.download = "failed_rows.csv"; a.click(); URL.revokeObjectURL(a.href); }
  const choice = (r: R) => dec[r.row] || (r.duplicate_id ? "skip" : "create"), n = rows?.rows.filter(r => r.status !== "error" && choice(r) !== "skip").length || 0;
  const Step = ({ i, title, text, children }: { i: number; title: string; text: string; children: React.ReactNode }) => <section className="card p-5"><div className="mb-3 flex gap-3"><span className="grid size-8 shrink-0 place-items-center rounded-full bg-brand font-bold text-white">{i}</span><div><h2 className="text-lg font-bold">{title}</h2><p className="text-soft">{text}</p></div></div>{children}</section>;
  return <Page title={t("i.title")} q="" actions={<Link href="/customers" className={btn()}><ArrowLeft size={18} />{t("nav.customers")}</Link>}>
    {done ? <section className="card space-y-5 p-6 text-center"><CheckCircle2 className="mx-auto text-emerald-700" size={44} /><h2 className="text-xl font-bold">{t("i.done")}</h2>
      <div className="mx-auto grid max-w-xl grid-cols-2 gap-3 sm:grid-cols-4">{([["i.created", done.created], ["i.updated", done.updated], ["i.skipped", done.skipped], ["i.failed", done.failed.length]] as [Key, number][]).map(([k, v]) => <div key={k} className="rounded-xl bg-page p-3"><div className="text-2xl font-bold">{v}</div>{t(k)}</div>)}</div>
      <div className="flex flex-wrap justify-center gap-2">{done.error_csv && <Btn onClick={dl}><Download size={18} />{t("i.errors_dl")}</Btn>}<Btn onClick={() => { setDone(null); setRows(null); }}>{t("i.again")}</Btn><Link className={btn("main")} href="/customers">{t("i.go")}</Link></div></section>
    : !rows ? <><Step i={1} title={t("i.s1")} text={t("i.s1.d")}><div className="flex gap-2">{["xlsx", "csv"].map(x => <a key={x} className={btn()} href={`/api/v1/customers/import/template?format=${x}&lang=${lang}`}><Download size={18} />{x === "xlsx" ? "Excel" : "CSV"}</a>)}</div></Step>
      <Step i={2} title={t("i.s2")} text=""><label onDragOver={e => { e.preventDefault(); setOver(true); }} onDragLeave={() => setOver(false)} onDrop={e => { e.preventDefault(); setOver(false); up(e.dataTransfer.files[0]); }}
        className={`flex cursor-pointer flex-col items-center gap-2 rounded-xl border-2 border-dashed p-10 text-center focus-within:border-brand ${over ? "border-brand bg-teal-50" : "border-line"}`}>{busy ? <Loader2 className="animate-spin" size={36} /> : <UploadCloud size={36} className="text-brand" />}{t("i.s2.d")}
        <input type="file" className="sr-only" accept=".xlsx,.csv" disabled={busy} onChange={e => { up(e.target.files?.[0]); e.target.value = ""; }} /></label></Step></>
    : <Step i={3} title={t("i.s3")} text={t("i.s3.d")}><div className="mb-4 flex flex-wrap gap-2">{(["valid", "warning", "error"] as const).map(s => { const [c, I] = LOOK[s]; return <span key={s} className={`inline-flex items-center gap-2 rounded-lg px-3 py-2 font-semibold ${c}`}><I size={18} />{rows.counts[s]} {t(`i.${s}`)}</span>; })}</div>
      <div className="overflow-x-auto rounded-lg border border-line"><table className="w-full"><thead className="bg-page"><tr><th className="th">#</th><th className="th">{t("t.status")}</th><th className="th">{t("c.name")}</th><th className="th">{t("c.phone")}</th><th className="th">{t("c.area")}</th><th className="th !text-right">{t("c.opening")}</th><th className="th">{t("i.problem")}</th><th className="th">{t("i.dup")}</th></tr></thead>
        <tbody className="divide-y divide-line">{rows.rows.map(r => { const [c, I] = LOOK[r.status]; return <tr key={r.row}><td className="td text-soft">{r.row}</td><td className="td"><span className={`inline-flex items-center gap-1 whitespace-nowrap rounded-full px-2 py-1 text-sm font-medium ${c}`}><I size={14} />{t(`i.${r.status}`)}</span></td><td className="td font-medium">{r.data.name}<div className="text-sm text-soft">{r.data.name_bn}</div></td><td className="td">{phone(r.data.phone)}</td><td className="td">{r.data.area}</td><td className="td text-right">{isNaN(+r.data.opening) ? r.data.opening : taka(r.data.opening)}</td>
          <td className="td text-sm">{[...r.errors, ...r.warnings].map((m, i) => <div key={i}>{m[lang]}</div>)}</td><td className="td">{r.duplicate_id && r.status !== "error" && <select className="input !w-auto" aria-label={t("i.dup")} value={choice(r)} onChange={e => setDec({ ...dec, [r.row]: e.target.value })}>{["skip", "update", ...(r.warnings.some(w => w.en.startsWith("Phone already")) ? [] : ["create"])].map(x => <option key={x} value={x}>{t(`i.${x}` as Key)}</option>)}</select>}</td></tr>; })}</tbody></table></div>
      <div className="mt-4 flex flex-wrap justify-end gap-2"><Btn onClick={() => setRows(null)}>{t("i.again")}</Btn><Btn kind="main" busy={busy} disabled={!n} onClick={go}>{t("i.confirm", { n })}</Btn></div></Step>}</Page>;
}
