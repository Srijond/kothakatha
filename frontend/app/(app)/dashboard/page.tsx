"use client";
import Link from "next/link";
import { useState } from "react";
import { AlertTriangle, ArrowDownCircle, ChevronRight, ClipboardCheck, Hourglass, ShoppingCart } from "lucide-react";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import Approvals from "@/components/Approvals";
import TxTable from "@/components/TxTable";
import { Load, Page, Tabs, usePeriod } from "@/components/ui";
import { useApi, useApp } from "@/lib/app";
import { day, num, short, taka } from "@/lib/format";
import type { Tx } from "@/lib/types";

const SALES = "#2563eb", JAMA = "#12936a"; // checked for colour-blind separation
interface Sum { sales: string; received: string; remaining: string; overdue: string; overdue_customers: number; pending: number; stock: { id: string; label: string; units: string; low: boolean }[] }
interface Charts { daily: { date: string; sales: string; received: string }[]; top: { id: string; name: string; name_bn: string; remaining: string; overdue: string }[] }

export default function Dashboard() {
  const { t, lang, pick } = useApp(), period = usePeriod();
  const [days, setDays] = useState<"7" | "30">("7");
  const s = useApi<Sum>("/dashboard/summary?" + period.qs), c = useApi<Charts>("/dashboard/charts?days=" + days), tx = useApi<Tx[]>("/transactions?limit=8");
  const d = s.data, max = Math.max(...(c.data?.top.map(x => +x.remaining) || [1]));
  const Kpi = ({ I, label, v, color, sub }: { I: typeof Hourglass; label: string; v: string; color: string; sub?: string }) =>
    <div className="card p-4"><div className={`flex items-center gap-2 font-medium ${color}`}><I size={20} />{label}</div><div className="mt-1 text-2xl font-bold">{v}</div>{sub && <div className="text-sm text-soft">{sub}</div>}</div>;
  return <Page title={t("nav.dashboard")} q={t("q.dashboard")} actions={period.ui}>
    <Load data={d} error={s.error} retry={s.reload}>{d && <>
      {d.pending > 0 && <Link href="/approvals" className="flex items-center gap-3 rounded-xl bg-amber-100 p-4 font-semibold text-amber-950 hover:bg-amber-200"><ClipboardCheck />{t("kpi.pending", { n: d.pending })}<span className="ml-auto flex items-center">{t("kpi.see")}<ChevronRight /></span></Link>}
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <Kpi I={ShoppingCart} label={t("kpi.sales")} v={taka(d.sales)} color="text-blue-700" />
        <Kpi I={ArrowDownCircle} label={t("kpi.received")} v={taka(d.received)} color="text-emerald-700" />
        <Kpi I={Hourglass} label={t("kpi.remaining")} v={taka(d.remaining)} color="text-orange-700" sub={t("kpi.now")} />
        <Kpi I={AlertTriangle} label={t("kpi.overdue")} v={taka(d.overdue)} color="text-red-700" sub={t("kpi.overdue_n", { n: d.overdue_customers })} /></div></>}</Load>
    <div className="grid gap-4 xl:grid-cols-[3fr_2fr]">
      <section className="card min-w-0 p-4"><div className="mb-3 flex flex-wrap items-center justify-between gap-2"><h2 className="text-lg font-bold">{t("chart.daily")}</h2>
        <Tabs value={days} onChange={setDays} items={[["7", t("chart.days", { n: 7 })], ["30", t("chart.days", { n: 30 })]]} /></div>
        {c.data && <><div className="h-64"><ResponsiveContainer width="100%" height="100%"><BarChart data={c.data.daily.map(x => ({ ...x, sales: +x.sales, received: +x.received }))} barGap={2} margin={{ left: 0, right: 4 }}>
          <CartesianGrid vertical={false} stroke="#e8eeec" /><XAxis dataKey="date" tickFormatter={v => day(v, lang, false)} tickLine={false} axisLine={{ stroke: "#cfd9d6" }} tick={{ fill: "#55635f", fontSize: 13 }} minTickGap={16} />
          <YAxis tickFormatter={v => short(v, lang)} width={64} tickLine={false} axisLine={false} tick={{ fill: "#55635f", fontSize: 13 }} />
          <Tooltip cursor={{ fill: "#f0f4f3" }} labelFormatter={v => day(String(v), lang)} formatter={(v, n) => [taka(Number(v)), n]} itemStyle={{ color: "#17211f" }} />
          <Legend itemSorter={null} formatter={v => <span style={{ color: "#17211f" }}>{v}</span>} />
          <Bar dataKey="sales" name={t("kpi.sales")} fill={SALES} radius={[4, 4, 0, 0]} maxBarSize={22} /><Bar dataKey="received" name={t("kpi.received")} fill={JAMA} radius={[4, 4, 0, 0]} maxBarSize={22} /></BarChart></ResponsiveContainer></div>
          <details className="mt-2"><summary className="cursor-pointer text-sm text-soft">{t("chart.table")}</summary><table className="mt-2 w-full text-sm"><thead><tr><th className="th">{t("l.date")}</th><th className="th !text-right">{t("kpi.sales")}</th><th className="th !text-right">{t("kpi.received")}</th></tr></thead>
            <tbody>{c.data.daily.map(x => <tr key={x.date} className="border-t border-line"><td className="px-3 py-1">{day(x.date, lang)}</td><td className="px-3 text-right">{taka(x.sales)}</td><td className="px-3 text-right">{taka(x.received)}</td></tr>)}</tbody></table></details></>}
      </section>
      <section className="card p-4"><h2 className="mb-3 text-lg font-bold">{t("chart.top")}</h2><ol className="space-y-3">{c.data?.top.map(x => <li key={x.id}><Link href={`/customers/${x.id}`} className="block rounded-lg hover:bg-page" title={`${t("c.overdue")}: ${taka(x.overdue)}`}>
        <div className="flex justify-between gap-2"><span className="font-medium">{pick(x.name_bn, x.name)}</span><b>{taka(x.remaining)}</b></div><div className="mt-1 h-2.5 rounded bg-page"><div className="h-full rounded bg-orange-600" style={{ width: `${(+x.remaining / max) * 100}%` }} /></div></Link></li>)}</ol></section>
    </div>
    {!!d?.pending && <section className="space-y-3"><h2 className="text-lg font-bold">{t("nav.approvals")}</h2><Approvals limit={3} /></section>}
    <div className="grid gap-4 2xl:grid-cols-[1fr_19rem]">
      <section className="min-w-0 space-y-3"><div className="flex items-center justify-between"><h2 className="text-lg font-bold">{t("recent")}</h2><Link href="/transactions" className="font-semibold text-brand">{t("see_all")}</Link></div>
        <Load data={tx.data} error={tx.error} retry={tx.reload}>{tx.data && <TxTable rows={tx.data} />}</Load></section>
      <section className="space-y-3"><div className="flex items-center justify-between"><h2 className="text-lg font-bold">{t("nav.stock")}</h2><Link href="/stock" className="font-semibold text-brand">{t("see_all")}</Link></div>
        <ul className="card divide-y divide-line">{d?.stock.map(x => <li key={x.id} className="flex items-center justify-between gap-2 px-4 py-3"><span>{x.label}{x.low && <span className="mt-0.5 flex items-center gap-1 text-sm font-medium text-red-700"><AlertTriangle size={14} />{t("stock.low")}</span>}</span><b className="whitespace-nowrap">{num(x.units)} {t("stock.bags")}</b></li>)}</ul></section></div>
  </Page>;
}
