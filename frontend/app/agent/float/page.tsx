"use client";
import { useEffect, useState } from "react";
import { useApi, Spinner } from "@/components/ui";
import { api } from "@/lib/api";
import { ksh } from "@/lib/format";

/** Top up float with M-Pesa: approve the prompt and the float is there instantly, no waiting for the office. */
export default function Float() {
  const me = useApi<any>("agent/me/");
  const [amount, setAmount] = useState("2000");
  const [phone, setPhone] = useState("");
  const [ref, setRef] = useState("");
  const [state, setState] = useState<"idle" | "waiting" | "paid" | "failed">("idle");
  const [err, setErr] = useState("");
  useEffect(() => {
    if (state !== "waiting" || !ref) return;
    let n = 0;
    const t = setInterval(async () => {
      n++;
      try {
        const r = await api(`agent/float/?ref=${ref}`);
        if (r.status === "paid") { setState("paid"); me.reload(); clearInterval(t); }
        if (r.status === "failed") { setState("failed"); clearInterval(t); }
      } catch {}
      if (n > 40) { clearInterval(t); setState("failed"); }
    }, 3000);
    return () => clearInterval(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [state, ref]);
  if (!me.data) return <Spinner />;
  async function start(e: React.FormEvent) {
    e.preventDefault(); setErr("");
    try { const r = await api("agent/float/", { body: { amount, phone } }); setRef(r.reference); setState("waiting"); }
    catch (e: any) { setErr(e.message); }
  }
  return (
    <div className="stack" style={{ maxWidth: 520 }}>
      <h1 style={{ fontSize: "1.9rem" }}>Top up float</h1>
      <div className="panel"><small>Float now</small><div className="stat">{ksh(me.data.float_balance)}</div></div>
      {state === "waiting" && <div className="alert" aria-live="polite"><Spinner label="Check your phone and enter your M-Pesa PIN" /></div>}
      {state === "paid" && <div className="alert ok">Float added. You can keep selling.</div>}
      {state === "failed" && <div className="alert bad">The payment didn't go through. Try again.</div>}
      {state !== "waiting" && (
        <form className="panel stack" onSubmit={start}>
          <div className="row">{[1000, 2000, 5000, 10000].map((v) => <button type="button" key={v} className={`chip ${amount === String(v) ? "on" : ""}`} onClick={() => setAmount(String(v))}>{ksh(v)}</button>)}</div>
          <label className="field"><span>Amount (KSh)</span><input type="number" min={100} required value={amount} onChange={(e) => setAmount(e.target.value)} /></label>
          <label className="field"><span>M-Pesa number (blank = {me.data.phone || "your number"})</span><input inputMode="tel" value={phone} onChange={(e) => setPhone(e.target.value)} /></label>
          {err && <div className="alert bad">{err}</div>}
          <button className="btn accent block">Send M-Pesa prompt</button>
          <small>You buy float at full price and keep {me.data.commission_percent}% of every sale as commission.</small>
        </form>
      )}
    </div>
  );
}
