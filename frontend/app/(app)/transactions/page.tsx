"use client";
import { useDeferredValue, useState } from "react";
import TxTable from "@/components/TxTable";
import { Btn, Load, Page, usePeriod } from "@/components/ui";
import { useApi, useApp, type Key } from "@/lib/app";
import type { Tx } from "@/lib/types";
const TYPES = ["CREDIT_SALE", "CASH_SALE", "PAYMENT_RECEIVED", "STOCK_IN", "REVERSAL", "OPENING_BALANCE"];
export default function P() {
  const { t, me } = useApp(), period = usePeriod(true);
  const [q, setQ] = useState(""), [type, setType] = useState(""), [n, setN] = useState(50), dq = useDeferredValue(q);
  const { data, error, reload } = useApi<Tx[]>(`/transactions?limit=${n}&q=${encodeURIComponent(dq)}${type && "&type=" + type}&${period.qs}`);
  return <Page title={t("nav.transactions")} q={t("q.transactions")}><div className="flex flex-wrap gap-2">
    {me?.role !== "GODOWN_KEEPER" && <><input className="input !w-64" type="search" placeholder={t("t.search")} aria-label={t("t.search")} value={q} onChange={e => setQ(e.target.value)} />
      <select className="input !w-48" aria-label={t("t.all_types")} value={type} onChange={e => setType(e.target.value)}><option value="">{t("t.all_types")}</option>{TYPES.map(x => <option key={x} value={x}>{t(`type.${x}` as Key)}</option>)}</select></>}{period.ui}</div>
    <Load data={data} error={error} retry={reload}>{data && <TxTable rows={data} reverse />}{data && data.length >= n && n < 200 && <div className="text-center"><Btn onClick={() => setN(n + 50)}>{t("t.more")}</Btn></div>}</Load></Page>;
}
