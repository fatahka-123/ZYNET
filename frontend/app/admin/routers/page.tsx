"use client";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { Spinner, useApi } from "@/components/ui";
import { api } from "@/lib/api";
import { dateTime } from "@/lib/format";

const tiles: [string, string, string][] = [
  ["online", "Working", "ok"], ["attention", "Need attention", "warn"], ["offline", "Offline", "bad"], ["tower_down", "Tower offline", "bad"], ["never", "Not connected yet", ""],
];
const tone: Record<string, string> = { online: "ok", unstable: "warn", weak: "warn", offline: "bad", tower_down: "bad", never: "" };

function ago(s?: string | null) {
  if (!s) return "";
  const m = Math.max(0, Math.round((Date.now() - new Date(s).getTime()) / 60000));
  return m < 60 ? `${m} min` : m < 1440 ? `${Math.floor(m / 60)}h ${m % 60}m` : `${Math.floor(m / 1440)} days`;
}

/** Every paying customer's router: working, keeps dropping, weak signal or offline, with what's being done about it. */
function Routers() {
  const params = useSearchParams();
  const [status, setStatus] = useState(params.get("status") || "");
  const [site, setSite] = useState("");
  const [q, setQ] = useState("");
  const [d, setD] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const sites = useApi<any[]>("staff/sites/");
  const path = `staff/routers/?status=${status}&site=${site}&q=${encodeURIComponent(q)}`;
  useEffect(() => {
    let alive = true;
    const load = () => api(path).then((r) => alive && setD(r)).catch(() => {});
    load();
    const t = setInterval(load, 30000);
    return () => { alive = false; clearInterval(t); };
  }, [path]);
  async function checkNow() { setBusy(true); try { setD(await api(path, { body: {} })); } finally { setBusy(false); } }
  async function openJob(l: any) {
    if (!window.confirm(`Book a technician to check ${l.name}'s router?`)) return;
    await api("staff/jobs/", { body: { account_number: l.account, kind: "repair", notes: `Router ${l.status_label.toLowerCase()}${l.signal_dbm ? `, signal ${l.signal_dbm} dBm` : ""}.` } }).catch((e) => window.alert(e.message));
    checkNow();
  }
  if (!d) return <Spinner label="Checking customer routers" />;
  const s = d.summary;
  const count = (k: string) => k === "attention" ? (s.unstable || 0) + (s.weak || 0) : s[k] || 0;

  return (
    <div className="stack" style={{ ["--gap" as any]: "1.3rem" }}>
      <div className="row between">
        <h1 style={{ fontSize: "1.9rem", margin: 0 }}>Customer routers</h1>
        <span className="row muted" style={{ gap: 10 }}><span className="live-dot" aria-hidden /> Checked {new Date(d.checked_at).toLocaleTimeString("en-KE")}
          <button className="btn ghost small" onClick={checkNow} disabled={busy}>{busy ? "Checking…" : "Check now"}</button></span>
      </div>
      <div className="grid" style={{ ["--min" as any]: "150px" }}>
        {tiles.map(([k, l, t]) => (
          <button key={k} className="panel" onClick={() => setStatus(status === k ? "" : k)} aria-pressed={status === k}
                  style={{ textAlign: "left", cursor: "pointer", font: "inherit", color: "inherit", borderColor: status === k ? "var(--accent)" : t && count(k) ? `var(--${t})` : undefined }}>
            <small>{l}</small><div className="stat">{count(k)}</div>
          </button>
        ))}
      </div>
      <div className="row">
        <input aria-label="Search" placeholder="Name, account or phone" value={q} onChange={(e) => setQ(e.target.value)} style={{ maxWidth: 280 }} />
        <select aria-label="Tower" value={site} onChange={(e) => setSite(e.target.value)} style={{ width: "auto" }}>
          <option value="">All towers</option>{(sites.data || []).map((x) => <option key={x.id} value={x.id}>{x.name}</option>)}
        </select>
        {status && <button className="btn ghost small" onClick={() => setStatus("")}>Show all</button>}
      </div>
      {d.links.length === 0 ? <div className="alert ok">No routers {status ? "in this group" : "to show"}.</div> : (
        <div className="table-wrap" tabIndex={0} role="region" aria-label="Table, scroll sideways for more"><table>
          <thead><tr><th>Customer</th><th>Tower</th><th>Status</th><th>For</th><th>Signal</th><th className="num">Drops (24h)</th><th>Last seen</th><th>Action taken</th><th /></tr></thead>
          <tbody>{d.links.map((l: any) => (
            <tr key={l.customer_id}>
              <td><Link href={`/admin/customers/${l.customer_id}`}>{l.name}</Link><br /><small className="muted">{l.account}, {l.plan}</small></td>
              <td>{l.site || "—"}</td>
              <td><span className={`pill ${tone[l.status] || ""}`}>{l.status_label}</span></td>
              <td>{ago(l.since)}</td>
              <td>{l.signal_dbm != null ? <span style={{ color: l.signal_dbm <= -75 ? "var(--bad)" : l.signal_dbm <= -68 ? "var(--warn)" : undefined }}>{l.signal_dbm} dBm{l.ccq ? `, ${l.ccq}%` : ""}</span> : <small className="muted">No reading</small>}</td>
              <td className="num">{l.reconnects_24h}</td>
              <td>{l.status === "online" || l.status === "weak" || l.status === "unstable" ? "Now" : l.last_seen ? dateTime(l.last_seen) : "Never"}</td>
              <td><small>{[l.customer_told && "Customer texted", l.job && <Link key="j" href="/admin/jobs">Repair job #{l.job}</Link>].filter(Boolean).reduce((a: any[], x: any, i: number) => (i ? [...a, ", ", x] : [x]), []) }</small></td>
              <td><span className="row" style={{ flexWrap: "nowrap" }}>
                <a className="btn ghost small" href={`tel:+${l.phone}`}>Call</a>
                {l.status !== "online" && !l.job && <button className="btn small" onClick={() => openJob(l)}>Send technician</button>}
              </span></td>
            </tr>
          ))}</tbody>
        </table></div>
      )}
      <details className="panel">
        <summary><strong>How this works</strong></summary>
        <p className="muted" style={{ marginBottom: 0 }}>Every 3 minutes each paying customer's router is checked through its network sign-in, so it works with any router.
          Offline for 30 minutes: the customer gets an SMS with simple checks and you get an alert. Offline for 2 hours: a repair job opens and goes to the least busy technician.
          Three or more customers on one working tower dropping together raises one "sector" alert. Signal readings come from the tower access points (see network/mikrotik/zynet-cpe-signal.rsc)
          and from the technician's reading at installation. Change the times in Settings.</p>
      </details>
    </div>
  );
}

export default function Page() { return <Suspense><Routers /></Suspense>; }
