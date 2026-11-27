"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

/** "Free Wi-Fi, sponsored by…": a local business pays, the visitor gets a small free package by SMS. */
export default function SponsoredOffer({ onSent }: { onSent?: (to: string) => void }) {
  const [o, setO] = useState<any>(null);
  const [phone, setPhone] = useState("");
  const [msg, setMsg] = useState<{ tone: string; text: string } | null>(null);
  const [open, setOpen] = useState(false);
  useEffect(() => { api("hotspot/sponsored/").then((r) => r?.id && setO(r)).catch(() => {}); }, []);
  if (!o) return null;
  async function claim(e: React.FormEvent) {
    e.preventDefault(); setMsg(null);
    try {
      const r = await api("hotspot/sponsored/claim/", { body: { id: o.id, phone } });
      try { localStorage.setItem("zynet.wifi.phone", phone); } catch {}
      setMsg({ tone: "ok", text: `Your free code is on its way to ${r.sent_to}.` }); onSent?.(r.sent_to);
    } catch (e: any) { setMsg({ tone: "bad", text: e.message }); }
  }
  return (
    <div className="panel stack sponsor">
      <small>Free Wi-Fi, sponsored by</small>
      <strong style={{ fontSize: "1.15rem" }}>{o.name}</strong>
      <span>{o.message}{o.link && <> <a href={o.link} target="_blank" rel="noopener noreferrer sponsored">Visit</a></>}</span>
      {msg ? <div className={`alert ${msg.tone}`} aria-live="polite">{msg.text}</div> : !open ? (
        <button className="btn accent" onClick={() => setOpen(true)}>Get {o.package} free</button>
      ) : (
        <form className="row" onSubmit={claim} style={{ flexWrap: "nowrap" }}>
          <input aria-label="Phone number" required inputMode="tel" placeholder="07XX XXX XXX" value={phone} onChange={(e) => setPhone(e.target.value)} />
          <button className="btn accent">Send code</button>
        </form>
      )}
      <small className="muted">One free package per phone per day. The code works on one device.</small>
    </div>
  );
}
