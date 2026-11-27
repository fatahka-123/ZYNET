"use client";
import Link from "next/link";
import { useState } from "react";
import { useMe } from "@/components/MeContext";
import BankClaim from "@/components/BankClaim";
import PaySheet from "@/components/PaySheet";
import { Spinner } from "@/components/ui";
import { api } from "@/lib/api";
import { ksh } from "@/lib/format";

export default function Pay() {
  const { me, reload } = useMe();
  const [open, setOpen] = useState<"renew" | "topup" | null>(null);
  const [code, setCode] = useState("");
  const [msg, setMsg] = useState("");
  if (!me) return <Spinner />;
  const sub = me.subscription;
  async function freeTime(e: React.FormEvent) {
    e.preventDefault(); setMsg("");
    try { await api("coupons/free-time/", { body: { code } }); setMsg("Free time added to your plan."); reload(); } catch (e: any) { setMsg(e.message); }
  }
  return (
    <div className="stack" style={{ ["--gap" as any]: "1.1rem" }}>
      <h1 style={{ fontSize: "1.8rem" }}>Pay</h1>
      <div className="panel stack">
        <h3>Pay in the app</h3>
        <p className="muted">We send an M-Pesa prompt to your phone. Your wallet ({ksh(me.wallet_balance)}) is used first.</p>
        <div className="row">
          {sub && <button className="btn accent" onClick={() => setOpen("renew")}>Renew {sub.plan_name}</button>}
          <button className="btn ghost" onClick={() => setOpen("topup")}>Top up wallet</button>
        </div>
      </div>
      <div className="panel stack">
        <h3>Pay with Paybill or your bank</h3>
        <p>M-Pesa, Lipa na M-Pesa, Paybill <strong>{me.how_to_pay.paybill}</strong>, account <strong>{me.account_number}</strong>.</p>
        <p className="muted">From a bank app, choose "Pay to M-Pesa Paybill" with the same details. For a bank transfer, use <strong>{me.account_number}</strong> as the reference. Every method is recognised automatically.</p>
      </div>
      <BankClaim onVerified={reload} />
      <div className="panel stack">
        <h3>Someone paying for you?</h3>
        <p className="muted">Share your account number, or send them this link. Several people can each pay a share.</p>
        <Link className="btn ghost" href="/pay">Open "Pay for someone"</Link>
      </div>
      <form className="panel stack" onSubmit={freeTime}>
        <h3>Have a free-time code?</h3>
        <div className="row"><input aria-label="Free-time code" value={code} onChange={(e) => setCode(e.target.value.toUpperCase())} placeholder="e.g. STORM1DAY" style={{ flex: 1 }} /><button className="btn" disabled={!code}>Redeem</button></div>
        {msg && <div className="alert" aria-live="polite">{msg}</div>}
      </form>
      <PaySheet open={open === "renew"} onClose={() => setOpen(null)} onDone={reload} purpose="subscription" defaultPhone={me.phone}
        plan={sub ? { code: sub.scheduled_plan || sub.plan, name: sub.plan_name, price: sub.price } : null} />
      <PaySheet open={open === "topup"} onClose={() => setOpen(null)} onDone={reload} purpose="topup" defaultPhone={me.phone} title="Top up wallet" />
    </div>
  );
}
