"use client";
import { useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { useApi, Spinner } from "@/components/ui";
import { api } from "@/lib/api";
import { dateTime } from "@/lib/format";

const label: Record<string, string> = { unused: "Not used yet", active: "In use", expired: "Expired", used_up: "Data used up", revoked: "Cancelled" };
const via: Record<string, string> = { mpesa: "M-Pesa", agent: "Agent", batch: "Printed card", reward: "Loyalty reward", gift: "Gift", sponsored: "Sponsored", auto_topup: "Auto top-up" };

/** Help a hotspot customer: find their code by its last 4 characters or their phone, see usage, free the device lock or cancel it. */
function WifiCodes() {
  const params = useSearchParams();
  const [q, setQ] = useState(params.get("q") || "");
  const [status, setStatus] = useState("");
  const { data, loading, reload } = useApi<any>(`staff/wifi-codes/?q=${encodeURIComponent(q)}&status=${status}`, [q, status]);
  async function act(v: any, action: string) {
    if (!window.confirm(action === "revoke" ? `Cancel code ...${v.hint}? It stops working straight away.` : `Free code ...${v.hint} from its device? The customer can then use it on a new phone.`)) return;
    await api("staff/wifi-codes/", { body: { id: v.id, action } }); reload();
  }
  return (
    <div className="stack" style={{ ["--gap" as any]: "1.2rem" }}>
      <h1 style={{ fontSize: "1.9rem", margin: 0 }}>Wi-Fi codes</h1>
      {data && <div className="grid" style={{ ["--min" as any]: "170px" }}>
        <div className="panel"><small>In use now</small><div className="stat">{data.summary.active}</div></div>
        <div className="panel"><small>Sold today</small><div className="stat">{data.summary.sold_today}</div></div>
        <div className="panel"><small>Bought, not used yet</small><div className="stat">{data.summary.unused}</div></div>
      </div>}
      <div className="row">
        <input aria-label="Search" placeholder="Last 4 characters of the code, or buyer's phone" value={q} onChange={(e) => setQ(e.target.value)} style={{ maxWidth: 360 }} />
        <select aria-label="Status" value={status} onChange={(e) => setStatus(e.target.value)} style={{ width: "auto" }}>
          <option value="">Any status</option>{Object.entries(label).map(([k, l]) => <option key={k} value={k}>{l}</option>)}
        </select>
      </div>
      {loading || !data ? <Spinner /> : (
        <div className="table-wrap" tabIndex={0} role="region" aria-label="Table, scroll sideways for more"><table>
          <thead><tr><th>Code ends</th><th>Package</th><th>Buyer</th><th>Sold by</th><th>Data used</th><th>Device</th><th>Status</th><th>Bought</th><th /></tr></thead>
          <tbody>{data.vouchers.map((v: any) => (
            <tr key={v.id}>
              <td><code>…{v.hint}</code></td><td>{v.plan}</td><td>{v.phone || "—"}</td><td>{via[v.via] || v.via}</td>
              <td style={{ minWidth: 120 }}>{v.limit_mb ? <><div className="progress"><span style={{ width: `${Math.min(100, (v.used_mb / v.limit_mb) * 100)}%` }} /></div><small>{v.used_mb} of {v.limit_mb} MB</small></> : `${v.used_mb} MB`}</td>
              <td><small>{v.mac || "Not locked yet"}</small></td>
              <td>{label[v.status] || v.status}</td><td>{dateTime(v.created_at)}</td>
              <td><span className="row" style={{ flexWrap: "nowrap" }}>
                {v.mac && v.status !== "revoked" && <button className="btn ghost small" onClick={() => act(v, "unlock")}>Free device</button>}
                {["unused", "active"].includes(v.status) && <button className="btn danger small" onClick={() => act(v, "revoke")}>Cancel</button>}
              </span></td>
            </tr>
          ))}</tbody>
        </table></div>
      )}
      <small className="muted">Codes themselves are never stored, only their last 4 characters, so nobody can read a customer's code from here.</small>
    </div>
  );
}

export default function Page() { return <Suspense><WifiCodes /></Suspense>; }
