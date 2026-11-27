"use client";
import { useState } from "react";
import { useMe } from "@/components/MeContext";
import PaySheet from "@/components/PaySheet";
import PlansGrid from "@/components/PlansGrid";
import { Sheet, Spinner } from "@/components/ui";
import { api } from "@/lib/api";
import { dateTime, ksh } from "@/lib/format";

export default function Plans() {
  const { me, reload } = useMe();
  const [picked, setPicked] = useState<any>(null);
  const [quote, setQuote] = useState<any>(null);
  const [mode, setMode] = useState<"upgrade" | "downgrade" | "buy" | null>(null);
  const [payOpen, setPayOpen] = useState(false);
  const [msg, setMsg] = useState("");
  if (!me) return <Spinner />;
  const sub = me.subscription;

  async function pick(p: any) {
    setPicked(p); setQuote(null); setMsg("");
    if (!sub || sub.status !== "active") { setMode("buy"); setPayOpen(true); return; }
    if (Number(p.price) > Number(sub.price) && p.duration === "month") {
      setMode("upgrade");
      try { setQuote(await api(`billing/upgrade-preview/?plan=${p.code}`)); } catch (e: any) { setMsg(e.message); }
    } else setMode("downgrade");
  }
  async function downgrade() {
    try { const r = await api("billing/downgrade/", { body: { plan: picked.code } }); setMsg(`Scheduled. ${picked.name} starts on ${dateTime(r.takes_effect)}.`); reload(); }
    catch (e: any) { setMsg(e.message); }
  }

  return (
    <div className="stack">
      <h1 style={{ fontSize: "1.8rem" }}>Plans</h1>
      {sub && <p className="muted">You're on {sub.plan_name} ({sub.download_mbps} Mbps).{sub.scheduled_plan ? ` Changing to ${sub.scheduled_plan} at renewal.` : ""}</p>}
      <PlansGrid current={sub?.plan} onPick={pick} />
      <Sheet open={mode === "upgrade" || mode === "downgrade"} onClose={() => setMode(null)} title={mode === "upgrade" ? "Upgrade now" : "Change at renewal"}>
        {mode === "upgrade" && quote && quote.allowed && (
          <div className="stack">
            <table><tbody>
              <tr><td>Days left on {sub?.plan_name}</td><td className="num">{quote.remaining_days}</td></tr>
              <tr><td>Unused credit</td><td className="num">{ksh(quote.unused_credit)}</td></tr>
              <tr><td>{picked.name} for those days</td><td className="num">{ksh(quote.new_plan_cost_for_remaining)}</td></tr>
              <tr><td><strong>You pay now</strong></td><td className="num"><strong>{ksh(quote.amount_to_pay)}</strong></td></tr>
            </tbody></table>
            <small>Your renewal date stays {dateTime(quote.renewal_date_unchanged)}. The new speed applies the moment payment is confirmed.</small>
            <button className="btn accent block" onClick={() => { setMode(null); setPayOpen(true); }}>Pay {ksh(quote.amount_to_pay)} and upgrade</button>
          </div>
        )}
        {mode === "downgrade" && (
          <div className="stack">
            <p>{picked?.name} will start when your current plan renews, so you keep the speed you've paid for.</p>
            <button className="btn block" onClick={downgrade}>Schedule {picked?.name}</button>
          </div>
        )}
        {msg && <div className="alert" aria-live="polite">{msg}</div>}
      </Sheet>
      {msg && mode === null && <div className="alert">{msg}</div>}
      <PaySheet open={payOpen} onClose={() => setPayOpen(false)} onDone={reload} purpose={mode === "upgrade" ? "upgrade" : "subscription"}
        plan={picked} defaultPhone={me.phone} title={mode === "upgrade" ? "Pay for upgrade" : "Buy plan"} />
    </div>
  );
}
