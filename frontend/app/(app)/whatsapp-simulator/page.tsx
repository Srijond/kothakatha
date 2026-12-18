"use client";
import { useEffect, useRef, useState } from "react";
import { FileText, Info, Mic, Paperclip, Send, Square } from "lucide-react";
import { Btn, Empty, Page, Tabs } from "@/components/ui";
import { api, useApi, useApp, type Key } from "@/lib/app";
import type { Staff } from "@/lib/types";
import { toWav } from "@/lib/wav";

interface Msg { id: string; kind: string; body: string; buttons: { id: string; title: string }[] | null; transaction_id: string | null; created_at: string; mine?: boolean }
const EX = ["Fatullah-r Rifat-ke Badsha 30 combed 20 bag, dor 338, 15 din baki, 2 lakh cash jama", "রিফাত ৫০ হাজার টাকা জমা দিছে বিকাশে", "Karim ke Envoy 26 combed 5 bag na sorry 8 bag dor 330 ponero din baki", "Rifat-er baki koto?", "Badsha 30 stock koto?", "Square 30 carded 50 bag asche"];
export default function P() {
  const { t, me, fail, toast, changed, lang } = useApp(), mock = me?.whatsapp_mode !== "live", us = useApi<Staff[]>(mock ? "/simulator/users" : null);
  const [uid, setUid] = useState(""), [mine, setMine] = useState<Record<string, Msg[]>>({}), [text, setText] = useState(""), [busy, setBusy] = useState(false), [rec, setRec] = useState<MediaRecorder | null>(null), [res, setRes] = useState<{ parsed?: object; computed?: object } | null>(null);
  const id = uid || us.data?.[0]?.id || "", chat = useApi<Msg[]>(id ? "/simulator/messages/" + id : null), end = useRef<HTMLDivElement>(null);
  const all = [...(chat.data || []), ...(mine[id] || [])].sort((a, b) => Date.parse(a.created_at) - Date.parse(b.created_at));
  useEffect(() => { end.current?.scrollTo({ top: end.current.scrollHeight }); }, [all.length, id]);
  const say = (body: string) => setMine(m => ({ ...m, [id]: [...(m[id] || []), { id: crypto.randomUUID(), kind: "text", body, buttons: null, transaction_id: null, created_at: new Date().toISOString(), mine: true }] }));
  async function run(shown: string, f: () => Promise<any>) { setBusy(true); say(shown); try { const r = await f(); if (r.parsed || r.computed) setRes(old => ({ ...(r.parsed ? {} : old), ...r })); } catch (e) { fail(e); } changed(); setBusy(false); }
  const send = (s: string) => { if (!s.trim() || busy) return; setText(""); const b = new FormData(); b.append("user_id", id); b.append("text", s); run(s, () => api("/simulator/message", { body: b })); };
  const voice = (f: File) => { const b = new FormData(); b.append("user_id", id); b.append("audio", f); run("🎤 " + t("w.voice"), () => api("/simulator/message", { body: b })); };
  async function record() {
    if (rec) { rec.stop(); setRec(null); return; }
    try { const st = await navigator.mediaDevices.getUserMedia({ audio: true }), r = new MediaRecorder(st), parts: Blob[] = []; r.ondataavailable = e => parts.push(e.data);
      r.onstop = async () => { st.getTracks().forEach(x => x.stop()); try { voice(await toWav(new Blob(parts, { type: r.mimeType }))); } catch { fail(null); } }; r.start(); setRec(r); } catch { toast(t("w.mic"), true); }
  }
  if (!mock) return <Empty title={t("w.live")} />;
  const show = (o?: object) => <dl className="divide-y divide-line rounded-lg border border-line">{Object.entries(o || {}).filter(([, v]) => v !== null && v !== false && v !== "").map(([k, v]) => <div key={k} className="flex justify-between gap-4 px-3 py-1.5 text-sm"><dt className="font-mono text-soft">{k}</dt><dd className="break-words text-right font-medium">{String(v)}</dd></div>)}</dl>;
  return <Page title={t("nav.simulator")} q={t("q.simulator")}>{!me?.voice_ready && <p className="flex gap-2 rounded-xl bg-amber-100 p-3 text-amber-950"><Info className="shrink-0" />{t("w.demo")}</p>}
    <div className="grid gap-4 xl:grid-cols-[1.3fr_1fr]"><section className="card flex h-[72dvh] flex-col overflow-hidden"><div className="space-y-1 border-b border-line p-3"><div className="font-medium">{t("w.as")}</div>{us.data && <Tabs value={id} onChange={v => { setUid(v); setRes(null); }} items={us.data.map(u => [u.id, `${u.full_name} (${t(`role.${u.role}` as Key)})`])} />}</div>
      <div ref={end} className="flex-1 space-y-2 overflow-y-auto bg-[#efe9e1] p-4">{!all.length && <p className="text-center text-soft">{t("w.empty")}</p>}{all.map(m => <div key={m.id} className={`flex ${m.mine ? "justify-end" : ""}`}><div className={`max-w-[85%] rounded-xl p-3 shadow-sm ${m.mine ? "bg-[#d9fdd3]" : "bg-white"}`}>
        {m.kind === "document" ? <a className="flex items-center gap-2 font-semibold text-brand underline" target="_blank" rel="noreferrer" href={`/api/v1/transactions/${m.transaction_id}/pdf?lang=${lang}`}><FileText />{m.body}</a> : <p className="whitespace-pre-line break-words">{m.body.split("*").map((x, i) => i % 2 ? <b key={i}>{x}</b> : x)}</p>}
        {m.buttons && <div className="mt-2 flex flex-wrap gap-2 border-t border-line pt-2">{m.buttons.map(b => <Btn key={b.id} sm disabled={busy} onClick={() => run(b.title, () => api("/simulator/action", { body: { user_id: id, button_id: b.id } }))}>{b.title}</Btn>)}</div>}</div></div>)}</div>
      <form className="flex items-center gap-2 border-t border-line p-3" onSubmit={e => { e.preventDefault(); send(text); }}><input className="input" placeholder={t("w.type")} aria-label={t("w.type")} value={text} maxLength={2000} onChange={e => setText(e.target.value)} />
        <label className={`grid size-11 shrink-0 place-items-center rounded-lg border border-line ${me?.voice_ready ? "cursor-pointer" : "opacity-40"}`} title={t("w.upload")}><Paperclip size={19} /><input type="file" className="sr-only" disabled={!me?.voice_ready || busy} aria-label={t("w.upload")} accept=".ogg,.mp3,.wav,.m4a" onChange={e => { const f = e.target.files?.[0]; if (f) voice(f); e.target.value = ""; }} /></label>
        <Btn kind={rec ? "danger" : "plain"} disabled={!me?.voice_ready || busy} onClick={record} title={t(rec ? "w.stop" : "w.record")} aria-label={t(rec ? "w.stop" : "w.record")}>{rec ? <Square size={19} /> : <Mic size={19} />}</Btn><Btn kind="main" type="submit" busy={busy} aria-label={t("w.send")}><Send size={19} /></Btn></form></section>
      <div className="space-y-4"><section className="card space-y-2 p-4"><h2 className="font-bold">{t("w.try")}</h2>{EX.map(x => <button key={x} type="button" disabled={busy} onClick={() => send(x)} className="block w-full rounded-lg border border-line px-3 py-2.5 text-left hover:bg-page">{x}</button>)}</section>
        <section className="card space-y-3 p-4"><h2 className="font-bold">{t("w.inspect")}</h2>{!res ? <p className="text-soft">{t("w.none")}</p> : <><h3 className="text-sm font-semibold text-soft">{t("w.ai")}</h3>{show(res.parsed)}{res.computed && Object.keys(res.computed).length > 0 && <><h3 className="text-sm font-semibold text-soft">{t("w.math")}</h3>{show(res.computed)}</>}</>}</section></div></div></Page>;
}
