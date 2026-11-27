"use client";
import { useState } from "react";
import { api } from "@/lib/api";

export default function PayFor() {
  const [account, setAccount] = useState("");
  const [name, setName] = useState<string | null>(null);
  const [phone, setPhone] = useState("");
  const [amount, setAmount] = useState(500);
  const [msg, setMsg] = useState<{ tone: string; text: string } | null>(null);

  async function lookup() {
    setMsg(null); setName(null);
    try { const r = await api(`account-lookup/?account=${encodeURIComponent(account.trim())}`); setName(r.name); }
    catch { setMsg({ tone: "bad", text: "We couldn't find that account number. It starts with ZN, e.g. ZN1042." }); }
  }
  async function pay(e: React.FormEvent) {
    e.preventDefault(); setMsg(null);
    try {
      await api("pay-for/", { body: { account_number: account.trim(), phone, amount } });
      setMsg({ tone: "ok", text: "Check your phone and enter your M-Pesa PIN. Their internet switches on automatically once their plan is covered." });
    } catch (e: any) { setMsg({ tone: "bad", text: e.message }); }
  }
  return (
    <section className="section narrow stack">
      <h1>Pay for someone</h1>
      <p className="muted">Family, friends and roommates can each pay a share. Payments add up in their Zynet wallet.</p>
      <div className="row">
        <input aria-label="Their Zynet account number" placeholder="Their account number, e.g. ZN1042" value={account} onChange={(e) => setAccount(e.target.value.toUpperCase())} style={{ flex: 1 }} />
        <button className="btn" onClick={lookup} disabled={!account}>Find</button>
      </div>
      {name && (
        <form className="stack" onSubmit={pay}>
          <div className="alert ok">Paying for <strong>{name}</strong></div>
          <label className="field"><span>Amount (KSh)</span><input type="number" min={10} value={amount} onChange={(e) => setAmount(Number(e.target.value))} /></label>
          <label className="field"><span>Your M-Pesa number</span><input required inputMode="tel" value={phone} onChange={(e) => setPhone(e.target.value)} /></label>
          <button className="btn accent block">Send M-Pesa prompt</button>
        </form>
      )}
      {msg && <div className={`alert ${msg.tone}`} aria-live="polite">{msg.text}</div>}
    </section>
  );
}
