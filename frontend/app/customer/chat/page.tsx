"use client";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { api } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

type Msg = { role: string; content: string; actions?: { action: string; label: string; plan_code?: string }[] };
const routes: Record<string, string> = { pay: "/customer/pay", upgrade: "/customer/plans", borrow_day: "/customer", pause: "/customer/settings", open_doctor: "/customer/doctor" };

export default function Chat() {
  const router = useRouter();
  const { t, lang } = useI18n();
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const end = useRef<HTMLDivElement>(null);
  useEffect(() => { api<Msg[]>("assistant/").then(setMsgs).catch(() => {}); }, []);
  useEffect(() => { end.current?.scrollIntoView({ behavior: "smooth" }); }, [msgs, busy]);

  async function send(e?: React.FormEvent, preset?: string) {
    e?.preventDefault();
    const message = (preset ?? text).trim();
    if (!message) return;
    setMsgs((m) => [...m, { role: "user", content: message }]);
    setText(""); setBusy(true);
    try {
      const r = await api("assistant/", { body: { message } });
      setMsgs((m) => [...m, { role: "assistant", content: r.reply, actions: r.actions }]);
    } catch (e: any) {
      setMsgs((m) => [...m, { role: "assistant", content: e.message }]);
    } finally { setBusy(false); }
  }

  const starters = lang === "sw" ? ["Mtandao uko polepole", "Nalipaje?", "Vifurushi gani vipo?", "Nataka kuongea na mtu"]
    : ["My internet is slow", "How do I pay?", "Which plans do you have?", "Talk to a person"];

  return (
    <div className="stack">
      <h1 style={{ fontSize: "1.8rem" }}>Zyra, your Zynet assistant</h1>
      <p className="muted">Zyra checks your real account and our network before answering. It can't move money; you always confirm payments yourself.</p>
      <div className="chat" aria-live="polite">
        {msgs.length === 0 && <div className="row">{starters.map((s) => <button key={s} className="btn ghost small" onClick={() => send(undefined, s)}>{s}</button>)}</div>}
        {msgs.map((m, i) => (
          <div key={i} className={`bubble ${m.role}`}>
            {m.content}
            {m.actions && m.actions.length > 0 && (
              <div className="row" style={{ marginTop: "0.6rem" }}>
                {m.actions.map((a, j) => <button key={j} className="btn small accent" onClick={() => router.push(routes[a.action] || "/customer")}>{a.label}</button>)}
              </div>
            )}
          </div>
        ))}
        {busy && <div className="bubble assistant"><span className="spinner" style={{ display: "inline-block", verticalAlign: "middle" }} /></div>}
        <div ref={end} />
      </div>
      <form className="row" onSubmit={send} style={{ position: "sticky", bottom: 96, background: "var(--bg)", paddingBlock: "0.5rem" }}>
        <input aria-label="Message" value={text} onChange={(e) => setText(e.target.value)} placeholder={lang === "sw" ? "Andika ujumbe…" : "Type a message…"} style={{ flex: 1 }} maxLength={2000} />
        <button className="btn" disabled={busy || !text.trim()}>{t("send")}</button>
      </form>
    </div>
  );
}
