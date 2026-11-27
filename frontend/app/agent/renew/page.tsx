"use client";
import { useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { StatusPill } from "@/components/ui";
import { api } from "@/lib/api";
import { date, ksh } from "@/lib/format";

/** Look the customer up first, so cash always lands on the right account. */
function Renew() {
  const params = useSearchParams();
  const [q, setQ] = useState(params.get("account") || "");
  const [c, setC] = useState<any>(null);
  const [amount, setAmount] = useState("");
  const [msg, setMsg] = useState<{ tone: string; text: string } | null>(null);
  const [busy, setBusy] = useState(false);

  async function find(e?: React.FormEvent) {
    e?.preventDefault(); setMsg(null); setC(null);
    try { const r = await api(`agent/lookup/?q=${encodeURIComponent(q.trim())}`); setC(r); setAmount(r.price ? String(Math.round(Number(r.price))) : ""); }
    catch (e: any) { setMsg({ tone: "bad", text: e.message }); }
  }
  useEffect(() => { if (params.get("account")) find(); /* eslint-disable-next-line react-hooks/exhaustive-deps */ }, []);
  async function pay(e: React.FormEvent) {
    e.preventDefault(); setBusy(true); setMsg(null);
    try {
      const r = await api("agent/renew/", { body: { account_number: c.account_number, amount } });
      setMsg({ tone: "ok", text: `Done. ${r.customer}'s internet is ${r.status === "processed" ? "switching on now" : "credited"}. You earned ${ksh(r.commission)}. Float left ${ksh(r.float_balance)}.` });
      setC(null); setQ("");
    } catch (e: any) { setMsg({ tone: "bad", text: e.message }); } finally { setBusy(false); }
  }
  return (
    <div className="stack" style={{ maxWidth: 560 }}>
      <h1 style={{ fontSize: "1.9rem" }}>Renew a customer</h1>
      <form className="row" onSubmit={find} style={{ flexWrap: "nowrap" }}>
        <input aria-label="Account number or phone" placeholder="Account number (ZN…) or phone" value={q} onChange={(e) => setQ(e.target.value)} />
        <button className="btn">Find</button>
      </form>
      {msg && <div className={`alert ${msg.tone}`} aria-live="polite">{msg.text}</div>}
      {c && (
        <form className="panel stack" onSubmit={pay}>
          <div className="row between"><strong>{c.name}</strong><StatusPill status={c.status} /></div>
          <small>{c.account_number}, phone {c.phone}</small>
          <span>{c.plan ? `${c.plan}, ${ksh(c.price)} a month` : "No plan chosen yet"}{c.expires_at ? `. Paid until ${date(c.expires_at)}.` : ""}</span>
          {Number(c.wallet) > 0 && <small>Already in their wallet: {ksh(c.wallet)}</small>}
          <label className="field"><span>Cash received (KSh)</span><input required type="number" min={10} value={amount} onChange={(e) => setAmount(e.target.value)} /></label>
          <button className="btn accent block" disabled={busy}>{busy ? "Crediting…" : `Credit ${amount ? ksh(amount) : ""} to ${c.name.split(" ")[0]}`}</button>
          <small>Their internet switches on as soon as the account has enough for their plan. They get an SMS receipt.</small>
        </form>
      )}
    </div>
  );
}

export default function Page() { return <Suspense><Renew /></Suspense>; }
