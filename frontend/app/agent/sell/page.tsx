"use client";
import { useState } from "react";
import { useApi, Spinner } from "@/components/ui";
import { api } from "@/lib/api";
import { ksh } from "@/lib/format";

/** Sell a hotspot package for cash: the code shows here and goes to the buyer by SMS. */
export default function Sell() {
  const plans = useApi<any[]>("plans/?hotspot=1");
  const me = useApi<any>("agent/me/");
  const [plan, setPlan] = useState("");
  const [phone, setPhone] = useState("");
  const [busy, setBusy] = useState(false);
  const [out, setOut] = useState<any>(null);
  const [err, setErr] = useState("");
  if (!plans.data || !me.data) return <Spinner />;
  const chosen = plans.data.find((p) => p.code === plan);
  const earn = chosen ? Number(chosen.price) * Number(me.data.commission_percent) / 100 : 0;

  async function sell(e: React.FormEvent) {
    e.preventDefault(); setBusy(true); setErr("");
    try { setOut(await api("agent/sell-voucher/", { body: { plan, buyer_phone: phone } })); me.reload(); }
    catch (e: any) { setErr(e.message); } finally { setBusy(false); }
  }
  if (out) return (
    <div className="stack" style={{ maxWidth: 520 }}>
      <h1 style={{ fontSize: "1.9rem" }}>Sold</h1>
      <div className="panel stack" style={{ textAlign: "center" }}>
        <small>Give the customer this code{phone ? " (also sent to them by SMS)" : ""}</small>
        <div className="code" style={{ fontSize: "2rem", letterSpacing: "0.12em" }}>{out.code}</div>
        <span>{out.plan}. Works on one device.</span>
        <small>You earned {ksh(out.commission)}. Float left {ksh(out.float_balance)}.</small>
      </div>
      <div className="row"><button className="btn accent" onClick={() => { setOut(null); setPhone(""); }}>Sell another</button><button className="btn ghost" onClick={() => window.print()}>Print code</button></div>
    </div>
  );
  return (
    <form className="stack" style={{ maxWidth: 640 }} onSubmit={sell}>
      <h1 style={{ fontSize: "1.9rem" }}>Sell Wi-Fi</h1>
      <small>Collect cash first. Float available: {ksh(me.data.float_balance)}.</small>
      <fieldset className="pkg-grid" style={{ border: 0, padding: 0, margin: 0 }}>
        <legend className="visually-hidden">Package</legend>
        {plans.data.map((p) => (
          <label key={p.code} className={`pkg ${plan === p.code ? "on" : ""}`}>
            <input type="radio" name="plan" value={p.code} checked={plan === p.code} onChange={() => setPlan(p.code)} className="visually-hidden" />
            <span className="pkg-price">{ksh(p.price)}</span><span className="pkg-data">{p.data_cap_mb ? (p.data_cap_mb >= 1024 ? `${(p.data_cap_mb / 1024).toFixed(1).replace(".0", "")} GB` : `${p.data_cap_mb} MB`) : "Unlimited"}</span>
            <span className="pkg-meta">{p.download_mbps} Mbps, {p.name}</span>
          </label>
        ))}
      </fieldset>
      <label className="field"><span>Buyer's phone (optional, sends them the code)</span><input inputMode="tel" value={phone} onChange={(e) => setPhone(e.target.value)} placeholder="07XX XXX XXX" /></label>
      {err && <div className="alert bad">{err}</div>}
      <button className="btn accent block" disabled={!plan || busy}>{chosen ? `Collect ${ksh(chosen.price)} and get code (you earn ${ksh(earn)})` : "Choose a package"}</button>
    </form>
  );
}
