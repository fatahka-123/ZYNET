"use client";
import { useState } from "react";
import { session } from "@/lib/api";

const reports: [string, string, string][] = [
  ["payments", "Payments", "Every payment: channel, M-Pesa or bank code, amount, who paid, which customer, how it was matched."],
  ["customers", "Customers", "All customers with plan, status, paid-until date, wallet, site and join date."],
  ["vouchers", "Hotspot sales", "Every Wi-Fi package sold: package, price, how it was sold and data used."],
  ["agent-sales", "Agent sales", "Every agent sale with commission, for paying agents and checking float."],
];

/** Download spreadsheets (CSV, opens in Excel or Google Sheets) for accounting and planning. */
export default function Reports() {
  const [days, setDays] = useState(30);
  const [busy, setBusy] = useState("");
  const [err, setErr] = useState("");
  async function download(kind: string) {
    setBusy(kind); setErr("");
    try {
      const r = await fetch(`/api/staff/reports/${kind}/?days=${days}`, { headers: { Authorization: `Token ${session.token()}` } });
      if (!r.ok) throw new Error(r.status === 403 ? "Only admins and finance can download reports." : "The report couldn't be made. Try again.");
      const blob = await r.blob();
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = `zynet-${kind}-${new Date().toISOString().slice(0, 10)}.csv`;
      a.click();
      URL.revokeObjectURL(a.href);
    } catch (e: any) { setErr(e.message); } finally { setBusy(""); }
  }
  return (
    <div className="stack" style={{ ["--gap" as any]: "1.2rem", maxWidth: 820 }}>
      <div className="row between">
        <h1 style={{ fontSize: "1.9rem", margin: 0 }}>Reports</h1>
        <select aria-label="Period" value={days} onChange={(e) => setDays(Number(e.target.value))} style={{ width: "auto" }}>
          <option value={7}>Last 7 days</option><option value={30}>Last 30 days</option><option value={90}>Last 90 days</option><option value={365}>Last 12 months</option>
        </select>
      </div>
      {err && <div className="alert bad">{err}</div>}
      <div className="grid" style={{ ["--min" as any]: "300px" }}>
        {reports.map(([k, t, d]) => (
          <div key={k} className="panel stack">
            <strong>{t}</strong><small className="muted">{d}</small>
            <button className="btn small" style={{ alignSelf: "start" }} disabled={!!busy} onClick={() => download(k)}>{busy === k ? "Preparing…" : "Download spreadsheet"}</button>
          </div>
        ))}
      </div>
      <small className="muted">The customer list includes everyone regardless of period. Downloads are recorded in the audit log.</small>
    </div>
  );
}
