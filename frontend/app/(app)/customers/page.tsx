"use client";
import Link from "next/link";
import { useMemo, useState } from "react";
import { AlertTriangle, FileUp, UserPlus, Wallet } from "lucide-react";
import CustomerForm from "@/components/CustomerForm";
import Limit from "@/components/Limit";
import EntryModal from "@/components/EntryModal";
import { Btn, btn, Empty, Load, Page, Tabs } from "@/components/ui";
import { useApi, useApp, type Key } from "@/lib/app";
import { day, phone, taka } from "@/lib/format";
import type { Customer } from "@/lib/types";

type F = "all" | "baki" | "overdue" | "inactive";
type S = "remaining" | "overdue" | "total_sales" | "total_received" | "name" | "last_payment";
export default function P() {
  const { t, lang, me, pick } = useApp(), { data, error, reload } = useApi<Customer[]>("/customers");
  const [q, setQ] = useState(""), [area, setArea] = useState(""), [f, setFl] = useState<F>("all"), [sort, setSort] = useState<S>("remaining"), [add, setAdd] = useState(false), [pay, setPay] = useState("");
  const areas = useMemo(() => [...new Set(data?.map(c => c.area).filter(Boolean))].sort(), [data]);
  const rows = useMemo(() => (data || []).filter(c => (f === "inactive" ? !c.is_active : c.is_active) && (!area || c.area === area) && (f !== "baki" || +c.remaining > 0) && (f !== "overdue" || +c.overdue > 0)
    && `${c.name} ${c.name_bn} ${c.company_name} ${c.area} ${phone(c.phone_e164)}`.toLowerCase().includes(q.trim().toLowerCase()))
    .sort((a, b) => sort === "name" ? a.name.localeCompare(b.name) : sort === "last_payment" ? (a.last_payment || "").localeCompare(b.last_payment || "") : +b[sort] - +a[sort]), [data, q, area, f, sort]);
  const buttons = <>{me?.role === "OWNER" && <Link href="/customers/import" className={btn()}><FileUp size={18} />{t("c.import")}</Link>}<Btn kind="main" onClick={() => setAdd(true)}><UserPlus size={18} />{t("c.add")}</Btn></>;
  const sorts: [S, Key][] = [["remaining", "c.remaining"], ["overdue", "c.overdue"], ["total_sales", "c.sales"], ["total_received", "c.received"], ["last_payment", "c.last"], ["name", "c.name"]];
  const late = (c: Customer) => +c.overdue > 0 ? <span className="inline-flex items-center gap-1 font-semibold text-red-700"><AlertTriangle size={15} />{taka(c.overdue)}</span> : <span className="text-soft">—</span>;
  return <Page title={t("nav.customers")} q={t("q.customers")} actions={buttons}>
    <Load data={data} error={error} retry={reload}>{data?.length === 0 ? <Empty title={t("c.empty")} text={t("c.empty.d")}>{buttons}</Empty> : <>
      <div className="flex flex-wrap items-center gap-2"><input type="search" className="input sm:!w-72" placeholder={t("c.search")} aria-label={t("c.search")} value={q} onChange={e => setQ(e.target.value)} />
        <Tabs value={f} onChange={setFl} items={[["all", t("c.f.all")], ["baki", t("c.f.baki")], ["overdue", t("c.f.overdue")], ["inactive", t("c.f.inactive")]]} />
        <select className="input !w-auto" aria-label={t("c.area")} value={area} onChange={e => setArea(e.target.value)}><option value="">{t("c.all_areas")}</option>{areas.map(a => <option key={a}>{a}</option>)}</select>
        <select className="input !w-auto" aria-label={t("c.sort")} value={sort} onChange={e => setSort(e.target.value as S)}>{sorts.map(([v, k]) => <option key={v} value={v}>{t("c.sort")}: {t(k)}</option>)}</select></div>
      {!rows.length && <Empty title={t("c.none")} />}
      {!!rows.length && <div className="card hidden overflow-x-auto lg:block"><table className="w-full"><thead className="border-b border-line bg-page"><tr><th className="th">{t("c.name")}</th>{(["c.opening", "c.sales", "c.received", "c.remaining", "c.overdue"] as Key[]).map(k => <th key={k} className="th !text-right">{t(k)}</th>)}<th className="th">{t("c.limit")}</th><th className="th">{t("c.last")}</th><th /></tr></thead>
        <tbody className="divide-y divide-line">{rows.map(c => <tr key={c.id} className="hover:bg-page"><td className="td"><Link href={`/customers/${c.id}`} className="font-semibold text-brand-dark hover:underline">{pick(c.name_bn, c.name)}</Link><div className="text-sm text-soft">{phone(c.phone_e164)}</div><div className="text-sm text-soft">{c.area}</div></td>
          <td className="td text-right">{taka(c.opening)}</td><td className="td text-right">{taka(c.total_sales)}</td><td className="td text-right text-emerald-700">{taka(c.total_received)}</td><td className="td text-right font-bold text-orange-700">{taka(c.remaining)}</td><td className="td text-right">{late(c)}</td>
          <td className="td"><Limit c={c} /></td><td className="td whitespace-nowrap">{day(c.last_payment, lang)}</td><td className="td"><Btn sm onClick={() => setPay(c.id)}><Wallet size={16} />{t("add.payment")}</Btn></td></tr>)}</tbody></table></div>}
      <ul className="space-y-3 lg:hidden">{rows.map(c => <li key={c.id} className="card p-4"><Link href={`/customers/${c.id}`} className="block"><div className="flex justify-between gap-2"><span className="text-lg font-semibold">{pick(c.name_bn, c.name)}</span><b className="text-lg text-orange-700">{taka(c.remaining)}</b></div>
        <div className="flex justify-between text-sm text-soft"><span>{c.area} · {phone(c.phone_e164)}</span><span>{t("c.remaining")}</span></div>{+c.overdue > 0 && <div className="mt-2">{t("c.overdue")}: {late(c)}</div>}</Link><Btn sm className="mt-3" onClick={() => setPay(c.id)}><Wallet size={16} />{t("add.payment")}</Btn></li>)}</ul></>}</Load>
    {add && <CustomerForm onClose={() => setAdd(false)} />}{pay && <EntryModal kind="payment" customerId={pay} onClose={() => setPay("")} />}</Page>;
}
