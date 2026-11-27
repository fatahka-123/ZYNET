"use client";
import { useState } from "react";
import { useApi, Spinner, StatusPill } from "@/components/ui";
import { api, session } from "@/lib/api";
import { date, dateTime } from "@/lib/format";

/** Customers ask to pause while travelling; only admins approve or decline. */
export default function Pauses() {
  const [status, setStatus] = useState("pending");
  const { data, loading, reload } = useApi<any[]>(`staff/pause-requests/?status=${status}`);
  const [notes, setNotes] = useState<Record<number, string>>({});
  const [msg, setMsg] = useState("");
  const canDecide = ["admin", "owner"].includes(session.role() || "");

  async function decide(id: number, decision: "approve" | "reject") {
    setMsg("");
    try {
      const r = await api(`staff/pause-requests/${id}/decide/`, { body: { decision, note: notes[id] || "" } });
      setMsg(r.status === "active" ? "Approved. The plan is paused now and the customer has been told." :
             r.status === "approved" ? "Approved. It starts on the chosen date; the customer has been told." : "Declined. The customer has been told.");
      reload();
    } catch (e: any) { setMsg(e.message); }
  }

  return (
    <div className="stack">
      <h1 style={{ fontSize: "1.9rem" }}>Pause requests</h1>
      <p className="muted">Customers travelling can ask to pause for up to 14 days a year. Their remaining days are kept while paused.{!canDecide && " Only admins can approve or decline."}</p>
      <select aria-label="Show" value={status} onChange={(e) => setStatus(e.target.value)} style={{ width: "auto", alignSelf: "flex-start" }}>
        <option value="pending">Waiting for decision</option><option value="approved">Approved, starting later</option>
        <option value="active">Paused now</option><option value="rejected">Declined</option><option value="all">All</option>
      </select>
      {msg && <div className="alert">{msg}</div>}
      {loading ? <Spinner /> : (data || []).length === 0 ? <p>No requests here.</p> : (
        <div className="table-wrap" tabIndex={0} role="region" aria-label="Table, scroll sideways for more"><table>
          <thead><tr><th>Customer</th><th>From</th><th className="num">Days</th><th>Reason</th><th>Status</th>{canDecide && status === "pending" && <th>Decision</th>}</tr></thead>
          <tbody>{(data || []).map((r) => (
            <tr key={r.id}>
              <td>{r.customer} ({r.account})<br /><small><a href={`tel:+${r.phone}`}>{r.phone}</a>, asked {dateTime(r.created_at)}</small></td>
              <td>{date(r.start_date)}</td>
              <td className="num">{r.days}</td><td style={{ whiteSpace: "normal", minWidth: 160, maxWidth: 260 }}>{r.reason || "—"}</td>
              <td><StatusPill status={r.status === "rejected" ? "failed" : r.status === "active" ? "paused" : r.status} /></td>
              {canDecide && status === "pending" && (
                <td><span className="stack" style={{ ["--gap" as any]: "0.4rem", minWidth: 190 }}>
                  <input aria-label="Note to customer" placeholder="Note to customer (optional)" value={notes[r.id] || ""} onChange={(e) => setNotes({ ...notes, [r.id]: e.target.value })} style={{ minHeight: 34 }} />
                  <span className="row" style={{ flexWrap: "nowrap" }}>
                    <button className="btn small" onClick={() => decide(r.id, "approve")}>Approve</button>
                    <button className="btn small danger" onClick={() => decide(r.id, "reject")}>Decline</button>
                  </span>
                </span></td>
              )}
            </tr>
          ))}</tbody>
        </table></div>
      )}
    </div>
  );
}
