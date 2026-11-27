"use client";
import { useState } from "react";
import { useApi, Spinner } from "@/components/ui";
import { dateTime } from "@/lib/format";

export default function Audit() {
  const [prefix, setPrefix] = useState("");
  const { data, loading, error } = useApi<any[]>(`staff/audit/?action=${prefix}`);
  return (
    <div className="stack">
      <h1 style={{ fontSize: "1.9rem" }}>Audit log</h1>
      <p className="muted">Every payment, network action, login and staff change. Entries can't be edited or deleted.</p>
      <select aria-label="Filter" value={prefix} onChange={(e) => setPrefix(e.target.value)} style={{ width: "auto" }}>
        <option value="">Everything</option>{["payment", "subscription", "staff", "auth", "incident", "voucher", "assistant", "privacy"].map((p) => <option key={p}>{p}</option>)}
      </select>
      {error && <div className="alert bad">{error}</div>}
      {loading ? <Spinner /> : (
        <div className="table-wrap" tabIndex={0} role="region" aria-label="Table, scroll sideways for more"><table>
          <thead><tr><th>When</th><th>Who</th><th>Action</th><th>Target</th><th>Details</th><th>IP</th></tr></thead>
          <tbody>{(data || []).map((a, i) => (
            <tr key={i}><td>{dateTime(a.at)}</td><td>{a.who}</td><td>{a.action}</td><td>{a.target}</td><td style={{ whiteSpace: "normal", maxWidth: 360 }}><small>{JSON.stringify(a.data)}</small></td><td>{a.ip || "—"}</td></tr>
          ))}</tbody>
        </table></div>
      )}
    </div>
  );
}
