"use client";
import { useState } from "react";
import { Check, X } from "lucide-react";
import { api, useApi, useApp, type Key } from "@/lib/app";
import { day, num, taka } from "@/lib/format";
import type { Tx } from "@/lib/types";
import { Btn, Confirm, Empty, Load, Source } from "./ui";

export default function Approvals({ limit }: { limit?: number }) {
  const { t, lang, me, pick, toast, fail, changed } = useApp();
  const { data, error, reload } = useApi<Tx[]>("/dashboard/pending-approvals");
  const [busy, setBusy] = useState(""), [no, setNo] = useState<Tx | null>(null);
  async function ok(x: Tx) { setBusy(x.id); try { await api(`/transactions/${x.id}/approve`, { method: "POST" }); toast(t("a.approved")); changed(); } catch (e) { fail(e); reload(); } setBusy(""); }
  return <Load data={data} error={error} retry={reload}>{data?.length === 0 ? <Empty title={t("a.empty")} text={t("a.empty.d")} /> :
    <ul className="grid gap-3 lg:grid-cols-2 2xl:grid-cols-3">{data?.slice(0, limit).map(x => <li key={x.id} className="card flex flex-col gap-3 p-4">
      <div className="flex justify-between gap-2"><div><div className="text-lg font-bold">{pick(x.customer_name_bn, x.customer_name) || t("t.walkin")}</div><div className="text-soft">{t(`type.${x.type}` as Key)} · {day(x.entry_date, lang)}</div></div><Source s={x.source} /></div>
      {x.product && <div>{x.product} · {num(x.qty_units)} {t("stock.bags")} = {num(x.weight_lbs)} {t("stock.lbs")} × {taka(x.rate_per_lb)}</div>}
      <div className="grid grid-cols-3 gap-2 rounded-lg bg-page p-3"><div><div className="text-sm text-soft">{t("t.gross")}</div><b>{taka(x.gross_amount)}</b></div><div><div className="text-sm text-soft">{t("t.paid")}</div><b className="text-emerald-700">{taka(x.paid_now_amount)}</b></div><div><div className="text-sm text-soft">{t("t.due")}</div><b className="text-orange-700">{taka(x.due_amount)}</b></div></div>
      <div className="text-sm text-soft">{t("t.by")}: {x.created_by_name}{x.raw_input_text && <p className="mt-1">{t("a.said")}: “{x.raw_input_text}”</p>}</div>
      {me?.role === "OWNER" ? <div className="mt-auto flex gap-2"><Btn kind="jama" className="flex-1" busy={busy === x.id} onClick={() => ok(x)}><Check size={18} />{t("a.approve")}</Btn><Btn disabled={!!busy} onClick={() => setNo(x)}><X size={18} />{t("a.reject")}</Btn></div> : <p className="text-sm text-soft">{t("a.wait")}</p>}</li>)}</ul>}
    {no && <Confirm title={t("a.reject.t")} text={`${pick(no.customer_name_bn, no.customer_name)} · ${taka(no.gross_amount)}`} yes={t("a.reject")} onClose={() => setNo(null)}
      onYes={async () => { await api(`/transactions/${no.id}/reject`, { method: "POST" }); toast(t("a.rejected")); changed(); }} />}</Load>;
}
