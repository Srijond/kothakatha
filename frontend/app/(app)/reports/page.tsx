"use client";
import { useState } from "react";
import { BookOpen, Download, Hourglass, ShoppingCart, Users } from "lucide-react";
import { btn, Page, usePeriod } from "@/components/ui";
import { useApi, useApp, type Key } from "@/lib/app";
import type { Customer } from "@/lib/types";
export default function P() {
  const { t, lang, pick } = useApp(), period = usePeriod(true), cs = useApi<Customer[]>("/customers"), [area, setArea] = useState(""), [cid, setCid] = useState("");
  const areas = [...new Set(cs.data?.map(c => c.area).filter(Boolean))].sort(), base = `lang=${lang}&area=${encodeURIComponent(area)}${cid && "&customer_id=" + cid}`;
  const R: [Key, Key, typeof Users, string | null, Key?][] = [["r.summary", "r.summary.d", Users, `customer-summary.xlsx?${base}&${period.qs}`], ["r.statement", "r.statement.d", BookOpen, cid ? `customer-statement/${cid}.xlsx?lang=${lang}&${period.qs}` : null],
    ["r.register", "r.register.d", ShoppingCart, `sales-collection.xlsx?${base}&${period.qs}`], ["r.aging", "r.aging.d", Hourglass, `overdue-aging.xlsx?${base}`, "r.nodate"]];
  return <Page title={t("nav.reports")} q={t("q.reports")}><section className="card space-y-3 p-4"><h2 className="font-bold">{t("r.filters")}</h2><div className="flex flex-wrap gap-2">{period.ui}
    <select className="input !w-auto" aria-label={t("c.area")} value={area} onChange={e => setArea(e.target.value)}><option value="">{t("c.all_areas")}</option>{areas.map(a => <option key={a}>{a}</option>)}</select>
    <select className="input !w-auto max-w-full" aria-label={t("t.customer")} value={cid} onChange={e => setCid(e.target.value)}><option value="">{t("t.customer")}: {t("c.f.all")}</option>{cs.data?.map(c => <option key={c.id} value={c.id}>{pick(c.name_bn, c.name)}</option>)}</select></div></section>
    <div className="grid gap-4 md:grid-cols-2">{R.map(([k, d, I, href, note]) => <section key={k} className="card flex flex-col gap-3 p-5"><div className="flex gap-3"><I className="shrink-0 text-brand" size={28} /><div><h2 className="text-lg font-bold">{t(k)}</h2><p className="text-soft">{t(d)}</p>{note && <p className="text-sm text-soft">{t(note)}</p>}</div></div>
      {href ? <a className={`${btn("main")} mt-auto self-start`} href={"/api/v1/reports/" + href}><Download size={18} />{t("r.download")}</a> : <p className="mt-auto font-medium text-amber-800">{t("r.pick")}</p>}</section>)}</div></Page>;
}
