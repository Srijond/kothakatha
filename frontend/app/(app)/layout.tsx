"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { BarChart3, Boxes, ClipboardCheck, FileSpreadsheet, ListOrdered, LogOut, MessageCircle, MoreHorizontal, PackagePlus, Plus, Settings, Users, Wallet } from "lucide-react";
import EntryModal, { type EntryKind } from "@/components/EntryModal";
import LangSwitch from "@/components/LangSwitch";
import { Btn } from "@/components/ui";
import { api, useApi, useApp, type Key } from "@/lib/app";
import type { Role } from "@/lib/types";

const O: Role[] = ["OWNER"], M: Role[] = ["OWNER", "MANAGER"], A: Role[] = ["OWNER", "MANAGER", "GODOWN_KEEPER"];
const NAV: [string, Key, typeof Users, Role[]][] = [
  ["/dashboard", "nav.dashboard", BarChart3, M], ["/approvals", "nav.approvals", ClipboardCheck, M], ["/customers", "nav.customers", Users, M], ["/stock", "nav.stock", Boxes, A],
  ["/transactions", "nav.transactions", ListOrdered, A], ["/reports", "nav.reports", FileSpreadsheet, M], ["/whatsapp-simulator", "nav.simulator", MessageCircle, O], ["/settings", "nav.settings", Settings, O]];

export default function Shell({ children }: { children: React.ReactNode }) {
  const { me, t, pick } = useApp(), path = usePathname(), router = useRouter();
  const [entry, setEntry] = useState<EntryKind | null>(null), [more, setMore] = useState(false);
  const office = me?.role === "OWNER" || me?.role === "MANAGER";
  const pend = useApi<unknown[]>(office ? "/dashboard/pending-approvals" : null);
  const items = NAV.filter(n => me && n[3].includes(me.role));
  const allowed = items.some(n => path.startsWith(n[0]));
  useEffect(() => {
    if (me === null) router.replace("/login");
    else if (me?.role === "SUPER_ADMIN") router.replace("/admin");
    else if (me && !allowed) router.replace("/stock");
  }, [me, allowed, router]);
  useEffect(() => { setMore(false); }, [path]);
  useEffect(() => { if (!office) return; const i = setInterval(pend.reload, 20000); return () => clearInterval(i); }, [office, pend.reload]);
  if (!me || !allowed) return <div className="grid min-h-dvh place-items-center text-soft">{t("loading")}</div>;
  const n = pend.data?.length || 0;
  const badge = (h: string) => h === "/approvals" && n > 0 && <span className="ml-auto rounded-full bg-amber-400 px-2 text-sm font-bold text-ink">{n}</span>;
  const link = ([h, k, I]: (typeof NAV)[number]) => <Link key={h} href={h} aria-current={path.startsWith(h) ? "page" : undefined}
    className={`flex min-h-11 items-center gap-3 rounded-lg px-3 font-medium ${path.startsWith(h) ? "bg-teal-50 text-brand-dark" : "hover:bg-page"}`}><I size={20} />{t(k)}{badge(h)}</Link>;
  const out = async () => { await api("/auth/logout", { method: "POST" }).catch(() => {}); location.href = "/login"; };
  return <div className="md:grid md:grid-cols-[15rem_1fr]">
    <aside className="sticky top-0 hidden h-dvh flex-col border-r border-line bg-white p-3 md:flex">
      <div className="flex items-center gap-2 px-2 py-3"><img src="/icon.svg" alt="" className="size-9" /><div className="min-w-0"><div className="font-bold">KothaKhata</div><div className="truncate text-sm text-soft">{pick(me.tenant?.name_bn, me.tenant?.name)}</div></div></div>
      <nav className="mt-2 flex-1 space-y-1 overflow-y-auto">{items.map(link)}</nav>
      <div className="border-t border-line pt-3"><div className="px-3 font-medium">{me.full_name}</div><div className="px-3 text-sm text-soft">{t(`role.${me.role}`)}</div>
        <button type="button" onClick={out} className="mt-1 flex min-h-11 w-full items-center gap-3 rounded-lg px-3 hover:bg-page"><LogOut size={18} />{t("logout")}</button></div>
    </aside>
    <div className="min-w-0">
      <header className="sticky top-0 z-20 flex items-center gap-2 border-b border-line bg-white/95 px-4 py-2.5 backdrop-blur">
        <img src="/icon.svg" alt="KothaKhata" className="size-8 md:hidden" />
        <div className="hidden gap-2 md:flex">{office && <><Btn kind="main" onClick={() => setEntry("sale")}><Plus size={18} />{t("add.sale")}</Btn><Btn kind="jama" onClick={() => setEntry("payment")}><Wallet size={18} />{t("add.payment")}</Btn></>}
          <Btn onClick={() => setEntry("stock")}><PackagePlus size={18} />{t("add.stock")}</Btn></div>
        <div className="ml-auto"><LangSwitch /></div></header>
      <main className="mx-auto max-w-7xl p-4 pb-40 md:p-6 md:pb-10">{children}</main>
    </div>
    <div className="fixed inset-x-0 bottom-0 z-20 border-t border-line bg-white pb-[env(safe-area-inset-bottom)] md:hidden">
      <div className="flex gap-2 p-2">{office && <><Btn kind="main" className="flex-1 !px-2" onClick={() => setEntry("sale")}><Plus size={18} />{t("add.sale")}</Btn><Btn kind="jama" className="flex-1 !px-2" onClick={() => setEntry("payment")}><Wallet size={18} />{t("add.payment")}</Btn></>}
        {!office && <Btn kind="main" className="flex-1" onClick={() => setEntry("stock")}><PackagePlus size={18} />{t("add.stock")}</Btn>}</div>
      <nav className="flex">{items.slice(0, 4).map(([h, k, I]) => <Link key={h} href={h} aria-current={path.startsWith(h) ? "page" : undefined} className={`relative flex flex-1 flex-col items-center gap-0.5 py-1.5 text-xs font-medium ${path.startsWith(h) ? "text-brand" : "text-soft"}`}>
        <I size={22} />{t(k)}{h === "/approvals" && n > 0 && <span className="absolute right-1/4 top-0 rounded-full bg-amber-400 px-1.5 text-xs font-bold text-ink">{n}</span>}</Link>)}
        <button type="button" aria-expanded={more} onClick={() => setMore(!more)} className="flex flex-1 flex-col items-center gap-0.5 py-1.5 text-xs font-medium text-soft"><MoreHorizontal size={22} />{t("nav.more")}</button></nav>
      {more && <div className="absolute bottom-full right-2 mb-2 w-60 rounded-xl border border-line bg-white p-2 shadow-xl">{items.slice(4).map(link)}
        <button type="button" className="flex min-h-11 w-full items-center gap-3 rounded-lg px-3 font-medium" onClick={() => { setMore(false); setEntry("stock"); }}><PackagePlus size={20} />{t("add.stock")}</button>
        <button type="button" className="flex min-h-11 w-full items-center gap-3 rounded-lg px-3 font-medium" onClick={out}><LogOut size={20} />{t("logout")}</button></div>}
    </div>
    {entry && <EntryModal kind={entry} onClose={() => setEntry(null)} />}
  </div>;
}
