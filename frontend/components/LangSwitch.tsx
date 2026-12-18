"use client";
import { useApp } from "@/lib/app";

export default function LangSwitch() {
  const { lang, setLang } = useApp();
  return <div role="group" aria-label="Language" className="flex rounded-lg border border-line bg-white p-0.5">{([["bn", "বাংলা"], ["en", "EN"]] as const).map(([l, n]) =>
    <button key={l} type="button" aria-pressed={lang === l} onClick={() => setLang(l)} className={`min-h-9 rounded-md px-3 text-sm font-semibold ${lang === l ? "bg-ink text-white" : "text-soft"}`}>{n}</button>)}</div>;
}
