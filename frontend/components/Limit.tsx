"use client";
import { useApp } from "@/lib/app";
import type { Customer } from "@/lib/types";

export default function Limit({ c }: { c: Customer }) {
  const { t } = useApp(); if (!+c.credit_limit) return <span className="text-soft">—</span>;
  const p = Math.max(0, Math.round((+c.remaining / +c.credit_limit) * 100));
  return <div className="min-w-32"><div className="h-2 rounded bg-stone-200"><div className={`h-full rounded ${p > 100 ? "bg-red-600" : p > 80 ? "bg-amber-500" : "bg-brand"}`} style={{ width: `${Math.min(p, 100)}%` }} /></div><div className={`mt-1 text-sm ${p > 100 ? "font-semibold text-red-700" : "text-soft"}`}>{t("c.limit.used", { n: p })}</div></div>;
}
