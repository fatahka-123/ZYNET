"use client";
import { useState } from "react";
import { useApi, Spinner } from "@/components/ui";
import { api } from "@/lib/api";
import { dateTime, ksh } from "@/lib/format";

export default function AgentHome() {
  const me = useApi<any>("agent/me/");
  const plans = useApi<any[]>("plans/?hotspot=1");
  const [voucher, setVoucher] = useState({ plan: "", buyer_phone: "" });
  const [renew, setRenew] = useState({ account_number: "", amount: "" });
  const [reg, setReg] = useState({ full_name: "", phone: "", address: "" });
  const [out, setOut] = useState<{ tone: string; text: string; code?: string } | null>(null);
  if (me.loading || !me.data) return <Spinner />;
  const a = me.data;

  const run = (fn: () => Promise<any>) => async (e: React.FormEvent) => {
    e.preventDefault(); setOut(null);
    try { await fn(); me.reload(); } catch (err: any) { setOut({ tone: "bad", text: err.message }); }
  };

  return (
    <div className="stack" style={{ ["--gap" as any]: "1.25rem", maxWidth: 720 }}>
      <h1 style={{ fontSize: "1.9rem" }}>{a.business_name}</h1>
      <div className="grid" style={{ ["--min" as any]: "180px" }}>
        <div className="panel"><small>Float available</small><div className="stat">{ksh(a.float_balance)}</div></div>
        <div className="panel"><small>Commission earned ({a.commission_percent}%)</small><div className="stat">{ksh(a.commission_earned)}</div></div>
      </div>
      {out && <div className={`alert ${out.tone}`} aria-live="polite">{out.text}{out.code && <div className="code" style={{ marginTop: 8 }}>{out.code}</div>}</div>}
      <form className="panel stack" onSubmit={run(async () => {
        const r = await api("agent/sell-voucher/", { body: voucher });
        setOut({ tone: "ok", text: `Sold ${r.plan}. Give the customer this code (also sent by SMS if you entered a number). You earned ${ksh(r.commission)}.`, code: r.code });
      })}>
        <h2>Sell hotspot Wi-Fi</h2>
        <select aria-label="Package" required value={voucher.plan} onChange={(e) => setVoucher({ ...voucher, plan: e.target.value })}>
          <option value="">Choose package</option>{(plans.data || []).map((p) => <option key={p.code} value={p.code}>{p.name}: {ksh(p.price)}</option>)}</select>
        <input aria-label="Buyer phone" placeholder="Buyer's phone (optional, to SMS the code)" value={voucher.buyer_phone} onChange={(e) => setVoucher({ ...voucher, buyer_phone: e.target.value })} />
        <button className="btn accent">Collect cash and get code</button>
      </form>
      <form className="panel stack" onSubmit={run(async () => {
        const r = await api("agent/renew/", { body: renew });
        setOut({ tone: "ok", text: `${r.customer}'s account was credited and their internet is switching on. You earned ${ksh(r.commission)}.` });
        setRenew({ account_number: "", amount: "" });
      })}>
        <h2>Renew a home customer</h2>
        <input aria-label="Account number" required placeholder="Account number (ZN…)" value={renew.account_number} onChange={(e) => setRenew({ ...renew, account_number: e.target.value.toUpperCase() })} />
        <input aria-label="Amount" required type="number" min={10} placeholder="Cash received (KSh)" value={renew.amount} onChange={(e) => setRenew({ ...renew, amount: e.target.value })} />
        <button className="btn">Credit customer</button>
      </form>
      <form className="panel stack" onSubmit={run(async () => {
        const r = await api("agent/register/", { body: reg });
        setOut({ tone: "ok", text: `Registered. Account number ${r.account_number} was sent to them by SMS.` });
        setReg({ full_name: "", phone: "", address: "" });
      })}>
        <h2>Sign up a new customer</h2>
        <input aria-label="Full name" required placeholder="Full name" value={reg.full_name} onChange={(e) => setReg({ ...reg, full_name: e.target.value })} />
        <input aria-label="Phone" required placeholder="Phone" value={reg.phone} onChange={(e) => setReg({ ...reg, phone: e.target.value })} />
        <input aria-label="Address" placeholder="Home address or landmark" value={reg.address} onChange={(e) => setReg({ ...reg, address: e.target.value })} />
        <button className="btn">Register</button>
      </form>
      <section className="stack">
        <h2>Recent sales</h2>
        <div className="table-wrap"><table>
          <thead><tr><th>When</th><th>What</th><th>Reference</th><th className="num">Amount</th><th className="num">Commission</th></tr></thead>
          <tbody>{a.recent_sales.map((s: any, i: number) => <tr key={i}><td>{dateTime(s.at)}</td><td>{s.kind}</td><td>{s.reference}</td><td className="num">{ksh(s.amount)}</td><td className="num">{ksh(s.commission)}</td></tr>)}</tbody>
        </table></div>
      </section>
    </div>
  );
}
