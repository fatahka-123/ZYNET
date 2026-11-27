"use client";
import { useState } from "react";
import { useApi, Spinner } from "@/components/ui";
import { api } from "@/lib/api";
import { date, ksh } from "@/lib/format";

/** Router or outdoor unit on instalments: see what's left and pay the next one early if you like. */
export default function Equipment() {
  const { data, loading, reload } = useApi<any[]>("me/equipment/");
  const [msg, setMsg] = useState<{ tone: string; text: string } | null>(null);
  if (loading || !data) return <Spinner />;
  async function pay(id: number) {
    setMsg(null);
    try {
      const r = await api(`me/equipment/${id}/pay/`, { body: {} });
      setMsg({ tone: "ok", text: r.status === "done" ? r.detail : "Check your phone and enter your M-Pesa PIN. The instalment is applied the moment it's paid." });
      setTimeout(reload, r.status === "done" ? 0 : 20000);
    } catch (e: any) { setMsg({ tone: "bad", text: e.message }); }
  }
  return (
    <div className="stack">
      <h1 style={{ fontSize: "1.8rem" }}>My equipment</h1>
      {msg && <div className={`alert ${msg.tone}`} aria-live="polite">{msg.text}</div>}
      {data.length === 0 ? <p className="muted">You have no equipment on instalments. Want a better Wi-Fi router? Ask support and pay for it monthly.</p> : data.map((e) => (
        <div key={e.id} className="panel stack">
          <div className="row between"><strong>{e.item}</strong><span className={`pill ${e.status === "paid" ? "ok" : ""}`}>{e.status === "paid" ? "Fully paid" : `${ksh(e.monthly)} a month`}</span></div>
          <div className="progress" role="progressbar" aria-label={`${e.item} paid`} aria-valuenow={e.progress} aria-valuemin={0} aria-valuemax={100}><span style={{ width: `${e.progress}%` }} /></div>
          <div className="row between"><small>Paid {ksh(e.paid)} of {ksh(e.total)}</small><small>{e.status === "active" ? `Balance ${ksh(e.balance)}` : ""}</small></div>
          {e.status === "active" && <>
            <small>Next instalment due {date(e.next_due)}. It's taken from your Zynet wallet automatically, so any payment to your account covers it.</small>
            <button className="btn small" style={{ alignSelf: "start" }} onClick={() => pay(e.id)}>Pay {ksh(Math.min(Number(e.monthly), Number(e.balance)))} now</button>
          </>}
        </div>
      ))}
    </div>
  );
}
