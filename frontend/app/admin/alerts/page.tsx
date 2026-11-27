"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { Spinner } from "@/components/ui";
import { api } from "@/lib/api";
import { dateTime } from "@/lib/format";

/** Everything that needs attention. Critical alerts are also sent to admins by SMS and email (see Settings). */
export default function Alerts() {
  const [status, setStatus] = useState("active");
  const [d, setD] = useState<any>(null);
  const load = () => api(`staff/alerts/?status=${status}`).then(setD).catch(() => {});
  useEffect(() => {
    load();
    const t = setInterval(load, 20000);
    return () => clearInterval(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [status]);
  async function act(id: number, action: string) { await api(`staff/alerts/${id}/`, { body: { action } }); load(); }

  return (
    <div className="stack">
      <div className="row between">
        <h1 style={{ fontSize: "1.9rem", margin: 0 }}>Alerts</h1>
        <select aria-label="Show" value={status} onChange={(e) => setStatus(e.target.value)} style={{ width: "auto" }}>
          <option value="active">Needs attention</option><option value="resolved">Resolved</option><option value="all">All</option>
        </select>
      </div>
      <p className="muted">Raised automatically: sites offline or overloaded, low batteries, poor internet links, unmatched payments, missed M-Pesa confirmations, password-guessing, code sharing, customer faults and pause requests. Critical ones also go to admins by SMS and email.</p>
      {!d ? <Spinner /> : d.alerts.length === 0 ? <div className="alert ok">All clear. Nothing needs attention right now.</div> : (
        <div className="panel" style={{ padding: 0 }}>
          {d.alerts.map((a: any) => (
            <div key={a.id} className="list-link alert-row" style={{ alignItems: "start" }}>
              <span className={`sev ${a.severity}`} role="img" aria-label={`${a.severity} alert`} />
              <div className="stack" style={{ ["--gap" as any]: "0.25rem" }}>
                <strong>{a.title}{a.count > 1 ? ` (${a.count} times)` : ""}</strong>
                {a.detail && <span className="muted">{a.detail}</span>}
                <small>{a.severity}, first {dateTime(a.created_at)}, last {dateTime(a.last_seen_at)}{a.acknowledged_by ? `, seen by ${a.acknowledged_by}` : ""}</small>
              </div>
              <div className="row" style={{ flexWrap: "nowrap" }}>
                {a.link && <Link className="btn ghost small" href={a.link}>Open</Link>}
                {a.status === "open" && <button className="btn ghost small" onClick={() => act(a.id, "acknowledge")}>I'm on it</button>}
                {a.status !== "resolved" && <button className="btn small" onClick={() => act(a.id, "resolve")}>Resolve</button>}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
