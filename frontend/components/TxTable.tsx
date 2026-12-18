"use client";
import { useState } from "react";
import { FileText, RotateCcw } from "lucide-react";
import { api, useApp, type Key } from "@/lib/app";
import { day, num, taka } from "@/lib/format";
import type { Tx } from "@/lib/types";
import { Btn, btn, Confirm, Empty, Field, Source, Status } from "./ui";

export default function TxTable({ rows, reverse }: { rows: Tx[]; reverse?: boolean }) {
  const { t, lang, me, pick, changed, toast } = useApp();
  const [rev, setRev] = useState<Tx | null>(null), [why, setWhy] = useState("");
  if (!rows.length) return <Empty title={t("l.empty")} />;
  const who = (x: Tx) => pick(x.customer_name_bn, x.customer_name) || (x.type === "CASH_SALE" ? t("t.walkin") : "");
  const what = (x: Tx) => x.product ? `${x.product}, ${num(x.qty_units)} ${t("stock.bags")}` : x.payment_method ? t(`method.${x.payment_method}` as Key) : "";
  const pay = (x: Tx) => x.type === "PAYMENT_RECEIVED", cash = (v: string, x: Tx) => +v ? (x.type === "REVERSAL" ? taka(v.startsWith("-") ? v.slice(1) : "-" + v) : taka(v)) : "—";
  const acts = (x: Tx) => <div className="flex justify-end gap-2">
    {x.voucher_no && <a className={btn("plain", true)} target="_blank" rel="noreferrer" href={`/api/v1/transactions/${x.id}/pdf?lang=${lang}`}><FileText size={16} />{t("t.pdf")}</a>}
    {reverse && me?.role === "OWNER" && x.status === "POSTED" && x.type !== "REVERSAL" && <Btn sm onClick={() => { setWhy(""); setRev(x); }}><RotateCcw size={16} />{t("t.reverse")}</Btn>}</div>;
  return <>
    <div className="card hidden overflow-x-auto lg:block"><table className="w-full"><thead className="border-b border-line bg-page"><tr>
      <th className="th">{t("l.voucher")}</th><th className="th">{t("t.customer")}</th><th className="th">{t("l.details")}</th><th className="th !text-right">{t("t.gross")}</th><th className="th !text-right">{t("t.paid")}</th><th className="th !text-right">{t("t.due")}</th><th className="th">{t("t.status")}</th><th /></tr></thead>
      <tbody className="divide-y divide-line">{rows.map(x => <tr key={x.id} className={x.status === "REVERSED" || x.status === "CANCELLED" ? "text-soft" : ""}>
        <td className="td whitespace-nowrap"><div className="font-medium">{x.voucher_no || "—"}</div><div className="text-sm text-soft">{day(x.entry_date, lang)}</div></td>
        <td className="td font-medium">{who(x) || "—"}</td><td className="td"><div>{t(`type.${x.type}` as Key)}</div><div className="text-sm text-soft">{what(x)}</div></td>
        <td className="td text-right">{pay(x) ? "—" : cash(x.gross_amount, x)}</td><td className="td text-right text-emerald-700">{cash(x.paid_now_amount, x)}</td><td className="td text-right text-orange-700">{cash(x.due_amount, x)}</td>
        <td className="td"><Status s={x.status} /><div className="mt-1"><Source s={x.source} /></div></td><td className="td">{acts(x)}</td></tr>)}</tbody></table></div>
    <ul className="space-y-3 lg:hidden">{rows.map(x => <li key={x.id} className="card space-y-2 p-4">
      <div className="flex items-start justify-between gap-2"><div><div className="font-semibold">{who(x) || t(`type.${x.type}` as Key)}</div><div className="text-sm text-soft">{t(`type.${x.type}` as Key)} · {what(x)}</div></div><Status s={x.status} /></div>
      {x.type !== "STOCK_IN" && <div className="flex flex-wrap gap-x-5 gap-y-1">{!pay(x) && <span>{t("t.gross")} <b>{cash(x.gross_amount, x)}</b></span>}<span className="text-emerald-700">{t("t.paid")} <b>{cash(x.paid_now_amount, x)}</b></span>{!pay(x) && <span className="text-orange-700">{t("t.due")} <b>{cash(x.due_amount, x)}</b></span>}</div>}
      <div className="flex flex-wrap items-center justify-between gap-2"><span className="text-sm text-soft">{x.voucher_no} · {day(x.entry_date, lang)} · <Source s={x.source} /></span>{acts(x)}</div></li>)}</ul>
    {rev && <Confirm title={t("t.reverse.t")} text={t("t.reverse.d")} yes={t("t.reverse")} onClose={() => setRev(null)}
      onYes={async () => { const r = await api<Tx>(`/transactions/${rev.id}/reverse`, { body: { reason: why } }); toast(t("e.saved", { v: r.voucher_no || "" })); changed(); }}>
      <p className="rounded-lg bg-page p-3 font-medium">{rev.voucher_no} · {who(rev)} · {what(rev)} {+rev.gross_amount ? `· ${taka(rev.gross_amount)}` : ""}</p>
      <Field label={t("t.reason")}><input className="input" value={why} onChange={e => setWhy(e.target.value)} /></Field></Confirm>}
  </>;
}
