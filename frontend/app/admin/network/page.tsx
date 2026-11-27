"use client";
import { useState } from "react";
import { useApi, Spinner, StatusPill } from "@/components/ui";
import { api } from "@/lib/api";
import { dateTime } from "@/lib/format";

const emptySite = { name: "", kind: "tower", latitude: "", longitude: "", coverage_radius_km: 3, capacity_mbps: 200, is_public: true };

export default function Network() {
  const sites = useApi<any[]>("staff/sites/");
  const incidents = useApi<any[]>("staff/incidents/");
  const [site, setSite] = useState<any>(emptySite);
  const [inc, setInc] = useState({ title: "", note: "", sites: [] as number[] });
  const [msg, setMsg] = useState("");

  async function saveSite(e: React.FormEvent) {
    e.preventDefault(); setMsg("");
    try { await api("staff/sites/", { body: { ...site, latitude: site.latitude || null, longitude: site.longitude || null } }); setSite(emptySite); sites.reload(); setMsg("Site added. Copy its heartbeat token into the router script."); }
    catch (e: any) { setMsg(e.message); }
  }
  async function token(id: number) { const r = await api(`staff/sites/${id}/heartbeat_token/`); window.prompt("Heartbeat token for zynet-heartbeat.rsc (copy it):", r.token); }
  async function openIncident(e: React.FormEvent) {
    e.preventDefault(); setMsg("");
    try { await api("staff/incidents/", { body: inc }); setInc({ title: "", note: "", sites: [] }); incidents.reload(); setMsg("Incident opened. Affected customers have been notified."); }
    catch (e: any) { setMsg(e.message); }
  }
  async function resolve(id: number) {
    const r = await api(`staff/incidents/${id}/resolve/`, { method: "POST" });
    setMsg(`Resolved. ${r.credited_hours} hour(s) credited to affected customers.`); incidents.reload();
  }

  return (
    <div className="stack" style={{ ["--gap" as any]: "1.5rem" }}>
      <h1 style={{ fontSize: "1.9rem" }}>Network and outages</h1>
      {msg && <div className="alert">{msg}</div>}
      <section className="stack">
        <h2>Sites</h2>
        {sites.loading ? <Spinner /> : (
          <div className="table-wrap" tabIndex={0} role="region" aria-label="Table, scroll sideways for more"><table>
            <thead><tr><th>Site</th><th>Type</th><th>Status</th><th className="num">Load</th><th className="num">Customers</th><th>Power</th><th>Uplink quality</th><th>Last report</th><th /></tr></thead>
            <tbody>{(sites.data || []).map((s) => (
              <tr key={s.id}><td>{s.name}</td><td>{s.kind}</td><td><StatusPill status={s.is_online ? "online" : "offline"} /></td>
                <td className="num">{s.load_percent}%</td><td className="num">{s.customer_count}</td>
                <td>{s.power_source}{s.battery_percent != null ? ` ${s.battery_percent}%` : ""}</td>
                <td>{s.starlink_stats?.latency_ms != null ? `${s.starlink_stats.latency_ms} ms, ${s.starlink_stats.packet_loss_pct ?? 0}% loss` : "—"}</td>
                <td>{dateTime(s.last_seen)}</td><td><button className="btn ghost small" onClick={() => token(s.id)}>Router token</button></td></tr>
            ))}</tbody>
          </table></div>
        )}
        <form className="panel grid" style={{ ["--min" as any]: "150px" }} onSubmit={saveSite}>
          <label className="field"><span>Name</span><input required value={site.name} onChange={(e) => setSite({ ...site, name: e.target.value })} /></label>
          <label className="field"><span>Type</span><select value={site.kind} onChange={(e) => setSite({ ...site, kind: e.target.value })}><option value="core">Core</option><option value="tower">Tower</option><option value="hotspot">Hotspot</option></select></label>
          <label className="field"><span>Latitude</span><input value={site.latitude} onChange={(e) => setSite({ ...site, latitude: e.target.value })} /></label>
          <label className="field"><span>Longitude</span><input value={site.longitude} onChange={(e) => setSite({ ...site, longitude: e.target.value })} /></label>
          <label className="field"><span>Coverage (km)</span><input type="number" step="0.1" value={site.coverage_radius_km} onChange={(e) => setSite({ ...site, coverage_radius_km: e.target.value })} /></label>
          <label className="field"><span>Capacity (Mbps)</span><input type="number" value={site.capacity_mbps} onChange={(e) => setSite({ ...site, capacity_mbps: e.target.value })} /></label>
          <button className="btn">Add site</button>
        </form>
      </section>
      <section className="stack">
        <h2>Incidents</h2>
        <p className="muted">Sites that stop reporting for 5 minutes open an incident automatically, and close it when they're back. Outages over an hour are credited to customers on resolve.</p>
        <div className="table-wrap" tabIndex={0} role="region" aria-label="Table, scroll sideways for more"><table>
          <thead><tr><th>Incident</th><th>Areas</th><th>Started</th><th>Status</th><th>Credited</th><th /></tr></thead>
          <tbody>{(incidents.data || []).map((i) => (
            <tr key={i.id}><td>{i.title}{i.auto ? " (auto)" : ""}</td><td>{i.sites.join(", ")}</td><td>{dateTime(i.started_at)}</td><td><StatusPill status={i.status} /></td>
              <td>{i.credited_hours ? `${i.credited_hours} h` : "—"}</td><td>{i.status !== "resolved" && <button className="btn small" onClick={() => resolve(i.id)}>Resolve</button>}</td></tr>
          ))}</tbody>
        </table></div>
        <form className="panel stack" onSubmit={openIncident}>
          <strong>Report an outage</strong>
          <input aria-label="Title" required placeholder="e.g. Power failure at Kitengela East Tower" value={inc.title} onChange={(e) => setInc({ ...inc, title: e.target.value })} />
          <textarea aria-label="Public note" placeholder="Note shown on the status page (optional)" value={inc.note} onChange={(e) => setInc({ ...inc, note: e.target.value })} />
          <div className="row">{(sites.data || []).map((s) => (
            <label key={s.id} className="check"><input type="checkbox" checked={inc.sites.includes(s.id)} onChange={(e) => setInc({ ...inc, sites: e.target.checked ? [...inc.sites, s.id] : inc.sites.filter((x) => x !== s.id) })} /><span>{s.name}</span></label>
          ))}</div>
          <button className="btn" disabled={!inc.sites.length}>Open incident and notify customers</button>
        </form>
      </section>
    </div>
  );
}
