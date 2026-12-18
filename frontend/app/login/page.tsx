"use client";
import { useState } from "react";
import LangSwitch from "@/components/LangSwitch";
import { Btn, Field } from "@/components/ui";
import { api, useApp } from "@/lib/app";

export default function Login() {
  const { t, errText, lang } = useApp();
  const [f, setF] = useState({ login: "", password: "" }), [err, setErr] = useState(""), [busy, setBusy] = useState(false);
  async function go(e: React.FormEvent) {
    e.preventDefault(); setBusy(true); setErr("");
    try { const r = await api("/auth/login", { body: f }); location.href = r.user.role === "SUPER_ADMIN" ? "/admin" : r.user.role === "GODOWN_KEEPER" ? "/stock" : "/dashboard"; }
    catch (x) { setErr(errText(x)); setBusy(false); }
  }
  return <main className="grid min-h-dvh place-items-center p-4"><div className="w-full max-w-sm space-y-6">
    <div className="flex items-center gap-3"><img src="/icon.svg" alt="" className="size-14" /><div><div className="text-2xl font-bold">{lang === "bn" ? "কথাখাতা" : "KothaKhata"}</div><div className="text-soft">{t("login.tag")}</div></div></div>
    <form onSubmit={go} className="card space-y-4 p-6"><div className="flex items-center justify-between"><h1 className="text-xl font-bold">{t("login.title")}</h1><LangSwitch /></div>
      <Field label={t("login.id")}><input className="input" autoFocus required autoComplete="username" value={f.login} onChange={e => setF({ ...f, login: e.target.value })} /></Field>
      <Field label={t("login.password")}><input className="input" type="password" required autoComplete="current-password" value={f.password} onChange={e => setF({ ...f, password: e.target.value })} /></Field>
      {err && <p role="alert" className="rounded-lg bg-red-50 p-3 font-medium text-red-800">{err}</p>}
      <Btn kind="main" type="submit" busy={busy} className="w-full">{t("login.button")}</Btn></form></div></main>;
}
