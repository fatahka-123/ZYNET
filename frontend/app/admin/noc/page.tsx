"use client";
import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import Sparkline from "@/components/Sparkline";
import { Spinner, StatusPill } from "@/components/ui";
import { api } from "@/lib/api";
import { dateTime } from "@/lib/format";

/** Live network: every site, every online customer and their speed, refreshed every 15 seconds. */
export default function Noc() {
  const [d, setD] = useState<any>(null);
  const [err, setErr] = useState("");
  const [q, setQ] = useState("");
  const [sort, setSort] = useState<"down" | "data" | "since">("down");
  useEffect(() => {
    let alive = true;
    const load = () => api("staff/noc/").then((r) => { if (alive) { setD(r); setErr(""); } }).catch((e) => alive && setErr(e.message));
    load();
    const t = setInterval(load, 15000);
    return () => { alive = false; clearInterval(t); };
  }, []);
  const sessions = useMemo(() => {
    const rows = (d?.sessions || []).filter((s: any) => !q || `${s.customer} ${s.account} ${s.ip} ${s.site}`.toLowerCase().includes(q.toLowerCase()));
    return [...rows].sort((a: any, b: any) => sort === "down" ? b.down_mbps - a.down_mbps : sort === "data" ? b.data_gb - a.data_gb : +new Date(a.since) - +new Date(b.since));
  }, [d, q, sort]);
  if (!d) return err ? <div className="alert bad">{err}</div> : <Spinner label="Connecting to the network" />;
  const t = d.totals;

  return (
    <div className="stack" style={{ ["--gap" as any]: "1.4rem" }}>
      <div className="row between">
        <h1 style={{ fontSize: "1.9rem", margin: 0 }}>Live network</h1>
        <span className="row muted" style={{ gap: 8 }}><span className="live-dot" aria-hidden /> Live, updated {new Date(d.generated_at).toLocaleTimeString("en-KE")}</span>
      </div>
      {t.open_incidents > 0 && <div className="alert bad">{t.open_incidents} outage{t.open_incidents > 1 ? "s" : ""} in progress. <Link href="/admin/network">Open outages</Link></div>}
      <div className="grid" style={{ ["--min" as any]: "170px" }}>
        <div className="panel"><small>Sites online</small><div className="stat">{t.sites_online} / {t.sites_total}</div></div>
        <div className="panel"><small>People online now</small><div className="stat">{t.sessions}</div><small>{t.home_online} home, {t.hotspot_online} hotspot</small></div>
        <div className="panel"><small>Total download</small><div className="stat">{t.down_mbps} <small style={{ fontSize: "1rem" }}>Mbps</small></div></div>
        <div className="panel"><small>Total upload</small><div className="stat">{t.up_mbps} <small style={{ fontSize: "1rem" }}>Mbps</small></div></div>
      </div>

      <section className="stack">
        <h2>Sites</h2>
        <div className="grid" style={{ ["--min" as any]: "300px" }}>
          {d.sites.map((s: any) => (
            <div key={s.id} className="panel stack" style={{ ["--gap" as any]: "0.5rem", borderColor: !s.online ? "var(--bad)" : s.load_percent >= 85 ? "var(--warn)" : undefined }}>
              <div className="row between"><strong>{s.name}</strong><StatusPill status={s.online ? "online" : "offline"} /></div>
              <Sparkline points={s.history} max={s.capacity_mbps} label={`${s.name} traffic over the last 6 hours, capacity ${s.capacity_mbps} Mbps`} />
              <div className="row between"><span><strong>{s.load_mbps}</strong> / {s.capacity_mbps} Mbps ({s.load_percent}%)</span><small>{s.online_now} online of {s.customers}</small></div>
              <small>
                {s.latency_ms != null ? `Internet link ${s.latency_ms} ms, ${s.loss_pct ?? 0}% loss. ` : ""}
                Power: {s.power}{s.battery != null ? ` (battery ${s.battery}%)` : ""}. Last report {dateTime(s.last_seen)}.
              </small>
            </div>
          ))}
        </div>
        <small className="muted">The dashed red line is each site's capacity. Red marks are minutes the site was offline.</small>
      </section>

      <section className="stack">
        <div className="row between">
          <h2 style={{ margin: 0 }}>Who's online</h2>
          <div className="row">
            <input aria-label="Search" placeholder="Name, account, IP or site" value={q} onChange={(e) => setQ(e.target.value)} style={{ width: 240 }} />
            <select aria-label="Sort" value={sort} onChange={(e) => setSort(e.target.value as any)} style={{ width: "auto" }}>
              <option value="down">Fastest now</option><option value="data">Most data</option><option value="since">Longest online</option>
            </select>
          </div>
        </div>
        <div className="table-wrap" tabIndex={0} role="region" aria-label="Table, scroll sideways for more"><table>
          <thead><tr><th>Customer</th><th>Type</th><th>Site</th><th>IP</th><th>Download now</th><th className="num">Upload</th><th className="num">Data</th><th>Since</th></tr></thead>
          <tbody>{sessions.map((s: any) => (
            <tr key={s.username}>
              <td>{s.customer ? `${s.customer} (${s.account})` : `Hotspot ${s.username.slice(-4)}`}</td>
              <td>{s.kind === "pppoe" ? "Home" : "Hotspot"}</td><td>{s.site || "—"}</td><td>{s.ip || "—"}</td>
              <td><span className="row" style={{ flexWrap: "nowrap", gap: 8 }}>
                <span className="speedbar" title={`Plan ${s.plan_mbps} Mbps`}><span style={{ width: `${Math.min(100, (s.down_mbps / (s.plan_mbps || 10)) * 100)}%` }} /></span>
                {s.down_mbps} Mbps</span></td>
              <td className="num">{s.up_mbps} Mbps</td><td className="num">{s.data_gb} GB</td><td>{dateTime(s.since)}</td>
            </tr>
          ))}</tbody>
        </table></div>
        {sessions.length === 0 && <p className="muted">No one online{q ? " matches that search" : " right now"}.</p>}
        <small className="muted">Speeds come from the routers' accounting updates; the bar shows how much of their plan each person is using.</small>
      </section>
    </div>
  );
}
