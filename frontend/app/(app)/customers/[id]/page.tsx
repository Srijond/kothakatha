"use client";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";
import { ArrowLeft, BellRing, FileSpreadsheet, FileText, Pencil, Plus, Wallet } from "lucide-react";
import CustomerForm from "@/components/CustomerForm";
import EntryModal, { type EntryKind } from "@/components/EntryModal";
import Limit from "@/components/Limit";
import { Btn, btn, Confirm, Empty, Load, Tabs, usePeriod } from "@/components/ui";
import { api, useApi, useApp, type Key } from "@/lib/app";
import { day, num, phone, taka } from "@/lib/format";
import type { Customer, Lang } from "@/lib/types";

interface Row { id: number; entry_date: string; voucher_no: string; entry_type: string; debit: string; credit: string; balance: string; brand: string | null; yarn_spec: string | null; qty_units: string | null; weight_lbs: string | null; rate_per_lb: string | null; due_date: string | null; payment_method: string | null; memo: string; notes: string; transaction_id: string }
export default function P() {
  const { id } = useParams<{ id: string }>(), { t, lang, pick, toast } = useApp(), period = usePeriod(true);
  const c = useApi<Customer>("/customers/" + id), l = useApi<{ before: string; rows: Row[] }>(`/customers/${id}/ledger?${period.qs}`);
  const [entry, setEntry] = useState<EntryKind | null>(null), [edit, setEdit] = useState(false), [msg, setMsg] = useState<Record<Lang, string> | null>(null), [ml, setMl] = useState<Lang>("bn");
  const { fail } = useApp(), d = c.data;
  const what = (r: Row) => r.entry_type.startsWith("REVERSAL") ? `${t("type.REVERSAL")} (${r.memo})` : r.entry_type === "SALE" ? `${r.brand} ${r.yarn_spec}` : t(r.entry_type === "OPENING" ? "type.OPENING_BALANCE" : "type.PAYMENT_RECEIVED");
  const calc = (r: Row) => r.entry_type === "SALE" ? `${num(r.qty_units)} ${t("stock.bags")} · ${num(r.weight_lbs)} ${t("stock.lbs")} × ${taka(r.rate_per_lb)}` : r.entry_type === "PAYMENT" && r.payment_method ? t(`method.${r.payment_method}` as Key) : "";
  const Card = ({ k, v, c: col = "" }: { k: string; v: React.ReactNode; c?: string }) => <div className="card p-4"><div className="text-soft">{k}</div><div className={`text-xl font-bold ${col}`}>{v}</div></div>;
  return <div className="space-y-5"><Link href="/customers" className="inline-flex items-center gap-1 font-medium text-brand"><ArrowLeft size={18} />{t("nav.customers")}</Link>
    <Load data={d} error={c.error} retry={c.reload}>{d && <>
      <div className="flex flex-wrap items-start justify-between gap-3"><div><h1 className="text-2xl font-bold">{pick(d.name_bn, d.name)}</h1><p className="text-soft">{[d.company_name, d.area, phone(d.phone_e164)].filter(Boolean).join(" · ")}</p></div>
        <div className="flex flex-wrap gap-2"><Btn kind="main" onClick={() => setEntry("sale")}><Plus size={18} />{t("add.sale")}</Btn><Btn kind="jama" onClick={() => setEntry("payment")}><Wallet size={18} />{t("add.payment")}</Btn>
          {+d.remaining > 0 && <Btn onClick={() => { setMl(lang); api<Record<Lang, string>>(`/customers/${id}/reminder`).then(setMsg, fail); }}><BellRing size={18} />{t("c.remind")}</Btn>}<Btn onClick={() => setEdit(true)}><Pencil size={18} />{t("edit")}</Btn></div></div>
      <div className="grid grid-cols-2 gap-3 xl:grid-cols-5"><Card k={t("c.sales")} v={taka(d.total_sales)} /><Card k={t("c.received")} v={taka(d.total_received)} c="text-emerald-700" /><Card k={+d.remaining < 0 ? t("c.advance") : t("c.remaining")} v={taka(+d.remaining < 0 ? d.remaining.slice(1) : d.remaining)} c="text-orange-700" />
        <Card k={t("c.overdue")} v={taka(d.overdue)} c={+d.overdue ? "text-red-700" : ""} /><div className="card p-4"><div className="text-soft">{t("c.limit")}</div><div className="mb-1 text-xl font-bold">{+d.credit_limit ? taka(d.credit_limit) : "—"}</div><Limit c={d} /></div></div></>}</Load>
    <section className="space-y-3"><div className="flex flex-wrap items-center justify-between gap-2"><h2 className="text-lg font-bold">{t("c.statement")}</h2><div className="flex flex-wrap gap-2">{period.ui}
      <a className={btn()} href={`/api/v1/reports/customer-statement/${id}.xlsx?lang=${lang}&${period.qs}`}><FileSpreadsheet size={18} />Excel</a><a className={btn()} target="_blank" rel="noreferrer" href={`/api/v1/customers/${id}/statement.pdf?lang=${lang}&${period.qs}`}><FileText size={18} />PDF</a></div></div>
      <Load data={l.data} error={l.error} retry={l.reload}>{l.data && (!l.data.rows.length ? <Empty title={t("l.empty")} /> : <>
        <div className="card hidden overflow-x-auto lg:block"><table className="w-full"><thead className="border-b border-line bg-page"><tr><th className="th">{t("l.date")}</th><th className="th">{t("l.voucher")}</th><th className="th">{t("l.details")}</th><th className="th !text-right">{t("l.debit")}</th><th className="th !text-right">{t("l.credit")}</th><th className="th !text-right">{t("l.balance")}</th><th className="th">{t("l.due")}</th><th /></tr></thead>
          <tbody className="divide-y divide-line">{!!+l.data.before && <tr><td className="td" colSpan={5}>{t("l.before")}</td><td className="td text-right font-semibold">{taka(l.data.before)}</td><td colSpan={2} /></tr>}
            {l.data.rows.map(r => <tr key={r.id}><td className="td whitespace-nowrap">{day(r.entry_date, lang)}</td><td className="td whitespace-nowrap">{r.voucher_no}</td><td className="td"><div className="font-medium">{what(r)}</div><div className="text-sm text-soft">{[calc(r), r.notes].filter(Boolean).join(" · ")}</div></td><td className="td text-right">{+r.debit ? taka(r.debit) : ""}</td><td className="td text-right text-emerald-700">{+r.credit ? taka(r.credit) : ""}</td><td className="td text-right font-semibold">{taka(r.balance)}</td>
              <td className="td whitespace-nowrap">{r.entry_type === "SALE" && r.due_date ? day(r.due_date, lang) : ""}</td><td className="td"><a className={btn("plain", true)} target="_blank" rel="noreferrer" href={`/api/v1/transactions/${r.transaction_id}/pdf?lang=${lang}`}><FileText size={16} />PDF</a></td></tr>)}</tbody></table></div>
        <ul className="space-y-2 lg:hidden">{l.data.rows.map(r => <li key={r.id} className="card p-3"><div className="flex justify-between gap-2"><span className="font-medium">{what(r)}</span>{+r.debit ? <b>{taka(r.debit)}</b> : <b className="text-emerald-700">−{taka(r.credit)}</b>}</div><div className="text-sm text-soft">{calc(r)}</div><div className="mt-1 flex justify-between text-sm"><a className="py-1 text-brand underline" target="_blank" rel="noreferrer" href={`/api/v1/transactions/${r.transaction_id}/pdf?lang=${lang}`}>{day(r.entry_date, lang)} · {r.voucher_no}</a><span>{t("l.balance")}: <b>{taka(r.balance)}</b></span></div></li>)}</ul></>)}</Load></section>
    {entry && <EntryModal kind={entry} customerId={id} onClose={() => setEntry(null)} />}{edit && d && <CustomerForm c={d} onClose={() => setEdit(false)} />}
    {msg && <Confirm title={t("c.remind")} text={t("c.remind.t")} yes={t("c.remind.send")} kind="main" onClose={() => setMsg(null)} onYes={async () => { const r = await api(`/customers/${id}/reminder?lang=${ml}`, { method: "POST" }); toast(t(r.status === "FAILED" ? "c.remind.fail" : r.status === "MOCK_SENT" ? "c.remind.mock" : "c.remind.ok"), r.status === "FAILED"); }}>
      <Tabs value={ml} onChange={setMl} items={[["bn", "বাংলা"], ["en", "English"]]} /><p className="whitespace-pre-line rounded-xl bg-emerald-50 p-4">{msg[ml]}</p></Confirm>}</div>;
}
