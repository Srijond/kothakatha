"use client";
import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { CheckCircle2, XCircle } from "lucide-react";
import bn from "@/locales/bn.json";
import en from "@/locales/en.json";
import type { Lang, Me } from "./types";

export type Key = keyof typeof en;
const DICT: Record<Lang, Record<Key, string>> = { bn, en };

export class ApiError extends Error {
  constructor(public status: number, public bn: string, public en: string) { super(en); }
}
export async function api<T = any>(path: string, opt: { method?: string; body?: unknown } = {}): Promise<T> {
  const form = opt.body instanceof FormData;
  let r: Response;
  try {
    r = await fetch("/api/v1" + path, { method: opt.method || (opt.body ? "POST" : "GET"), body: form ? (opt.body as FormData) : opt.body ? JSON.stringify(opt.body) : undefined,
      headers: form || !opt.body ? {} : { "Content-Type": "application/json" } });
  } catch { throw new ApiError(0, bn.neterr, en.neterr); }
  if (!r.ok) {
    const e = await r.json().catch(() => null);
    if (r.status === 401 && !path.startsWith("/auth/") && location.pathname !== "/login") location.href = "/login";
    throw new ApiError(r.status, e?.bn || bn.neterr, e?.en || en.neterr);
  }
  return r.json();
}

interface Ctx { lang: Lang; setLang: (l: Lang) => void; t: (k: Key, v?: Record<string, string | number>) => string; me: Me | null | undefined; setMe: (m: Me | null) => void;
  toast: (msg: string, bad?: boolean) => void; fail: (e: unknown) => void; errText: (e: unknown) => string; pick: (bnText: string | null | undefined, enText: string | null | undefined) => string;
  version: number; changed: () => void }
const C = createContext<Ctx>(null!);
export const useApp = () => useContext(C);

export function AppProvider({ children }: { children: React.ReactNode }) {
  const [lang, setL] = useState<Lang>("bn");
  const [me, setMeRaw] = useState<Me | null | undefined>(undefined);
  const [msg, setMsg] = useState<{ text: string; bad?: boolean; id: number } | null>(null);
  const [version, setVersion] = useState(0);
  const apply = useCallback((l: Lang) => { setL(l); document.documentElement.lang = l; localStorage.setItem("kk_lang", l); }, []);
  const setMe = useCallback((m: Me | null) => { setMeRaw(m); if (m) apply(m.preferred_language); }, [apply]);
  useEffect(() => {
    if (localStorage.getItem("kk_lang") === "en") apply("en");
    api<Me>("/auth/me").then(setMe).catch(() => setMeRaw(null));
  }, [apply, setMe]);
  useEffect(() => { if (msg) { const x = setTimeout(() => setMsg(null), msg.bad ? 7000 : 3500); return () => clearTimeout(x); } }, [msg]);
  const toast = useCallback((text: string, bad?: boolean) => setMsg({ text, bad, id: Date.now() }), []);
  const value = useMemo<Ctx>(() => {
    const errText = (e: unknown) => e instanceof ApiError ? e[lang] : DICT[lang].neterr;
    return { lang, me, setMe, toast, version, changed: () => setVersion(v => v + 1), errText, fail: e => toast(errText(e), true),
      setLang: l => { apply(l); if (me) api<Me>("/auth/me", { method: "PATCH", body: { preferred_language: l } }).then(setMeRaw).catch(() => {}); },
      t: (k, v) => Object.entries(v || {}).reduce((s, [a, b]) => s.replace(`{${a}}`, String(b)), DICT[lang][k] ?? k),
      pick: (b, e) => (lang === "bn" ? b || e : e || b) || "" };
  }, [lang, me, setMe, toast, apply, version]);
  return <C.Provider value={value}>{children}
    {/* popover keeps the toast above open dialogs */}
    <div ref={el => { if (el && msg) { try { el.hidePopover(); } catch {} el.showPopover?.(); } }} popover="manual" role="status" aria-live="polite"
      className="fixed inset-x-0 top-auto bottom-24 m-auto w-fit max-w-[92vw] bg-transparent p-0 md:bottom-8">
      {msg && <div className={`flex items-center gap-2 rounded-xl px-4 py-3 font-medium text-white shadow-lg ${msg.bad ? "bg-red-700" : "bg-ink"}`}>
        {msg.bad ? <XCircle size={20} /> : <CheckCircle2 size={20} />}{msg.text}</div>}
    </div></C.Provider>;
}

/** Loads on mount, on path change, and after any saved entry. */
export function useApi<T = any>(path: string | null) {
  const { version } = useApp();
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [n, setN] = useState(0);
  useEffect(() => {
    if (!path) return;
    let live = true;
    api<T>(path).then(d => { if (live) { setData(d); setError(null); } }, e => { if (live) setError(e); });
    return () => { live = false; };
  }, [path, n, version]);
  return { data, error, reload: useCallback(() => setN(x => x + 1), []), setData };
}
