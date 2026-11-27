"use client";
import { useState } from "react";
import { api } from "@/lib/api";
import { dateTime, ksh } from "@/lib/format";
import { useApi, StatusPill } from "./ui";

/** Paid by bank? Enter the transaction ID; it's checked straight away and the internet switches on once confirmed. */
export default function BankClaim({ onVerified }: { onVerified: () => void }) {
  const claims = useApi<any[]>("payments/bank/claim/");
  const [txn, setTxn] = useState("");
  const [amount, setAmount] = useState("");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ tone: string; text: string } | null>(null);

  async function submit(e: React.FormEvent) {
    e.preventDefault(); setBusy(true); setMsg(null);
    try {
      const r = await api("payments/bank/claim/", { body: { txn_id: txn, amount } });
      setMsg({ tone: r.status === "verified" ? "ok" : "", text: r.message });
      if (r.status === "verified") { setTxn(""); setAmount(""); onVerified(); }
      claims.reload();
    } catch (e: any) { setMsg({ tone: "bad", text: e.message }); } finally { setBusy(false); }
  }

  return (
    <form className="panel stack" onSubmit={submit}>
      <h3>Paid by bank? Enter the transaction ID</h3>
      <p className="muted" style={{ margin: 0 }}>Find it on your bank's SMS or app receipt. We check it with the bank straight away and switch your internet on as soon as it's confirmed.</p>
      <label className="field"><span>Transaction ID / reference</span>
        <input required minLength={6} maxLength={80} autoCapitalize="characters" value={txn} onChange={(e) => setTxn(e.target.value.toUpperCase())} placeholder="e.g. FT26331ABC9" /></label>
      <label className="field"><span>Amount paid (KSh)</span>
        <input required type="number" min={1} inputMode="numeric" value={amount} onChange={(e) => setAmount(e.target.value)} /></label>
      {msg && <div className={`alert ${msg.tone}`} aria-live="polite">{msg.text}</div>}
      <button className="btn" disabled={busy}>{busy ? "Checking with the bank…" : "Verify my payment"}</button>
      {(claims.data || []).length > 0 && (
        <div className="stack" style={{ ["--gap" as any]: "0.4rem" }}>
          <small>Recent bank payments</small>
          {(claims.data || []).map((c, i) => (
            <div key={i} className="row between"><span>{c.txn_id}, {ksh(c.amount)} <small>{dateTime(c.at)}</small></span>
              <StatusPill status={c.status === "verified" ? "paid" : c.status === "rejected" ? "failed" : "pending"} /></div>
          ))}
        </div>
      )}
    </form>
  );
}
