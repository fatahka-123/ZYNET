"use client";
import { useApi, Spinner } from "@/components/ui";
import { api } from "@/lib/api";
import { dateTime } from "@/lib/format";

/** Where people outside coverage are asking for Zynet: build the next tower or hotspot where demand is proven. */
export default function Demand() {
  const { data, loading, reload } = useApi<any>("staff/coverage-demand/");
  if (loading || !data) return <Spinner />;
  const max = Math.max(1, ...data.areas.map((a: any) => a.count));
  return (
    <div className="stack" style={{ ["--gap" as any]: "1.4rem" }}>
      <h1 style={{ fontSize: "1.9rem" }}>Coverage demand</h1>
      <p className="muted">People outside coverage tap "Bring Zynet here" on the coverage page. Requests are grouped into areas about 1 km across.</p>
      {data.areas.length === 0 ? <p>No requests yet.</p> : (
        <div className="table-wrap" tabIndex={0} role="region" aria-label="Table, scroll sideways for more"><table>
          <thead><tr><th>Area</th><th>Requests</th><th className="num">Home</th><th className="num">Hotspot</th><th className="num">Business</th><th>Map</th></tr></thead>
          <tbody>{data.areas.map((a: any) => (
            <tr key={`${a.lat},${a.lng}`}>
              <td>{a.areas.join(", ") || `${a.lat}, ${a.lng}`}</td>
              <td><span className="row" style={{ flexWrap: "nowrap", gap: 8 }}><span className="speedbar"><span style={{ width: `${(a.count / max) * 100}%` }} /></span>{a.count}</span></td>
              <td className="num">{a.home}</td><td className="num">{a.hotspot}</td><td className="num">{a.business}</td>
              <td><a href={`https://www.google.com/maps?q=${a.lat},${a.lng}`} target="_blank" rel="noopener noreferrer">Open map</a></td>
            </tr>
          ))}</tbody>
        </table></div>
      )}
      <h2>Latest requests</h2>
      <div className="table-wrap" tabIndex={0} role="region" aria-label="Table, scroll sideways for more"><table>
        <thead><tr><th>Name</th><th>Phone</th><th>Area</th><th>Wants</th><th>When</th><th /></tr></thead>
        <tbody>{data.requests.slice(0, 50).map((r: any) => (
          <tr key={r.id} style={{ opacity: r.contacted ? 0.55 : 1 }}>
            <td>{r.name}</td><td><a href={`tel:+${r.phone}`}>{r.phone}</a></td><td>{r.area || "—"}</td><td>{r.wants}</td><td>{dateTime(r.at)}</td>
            <td>{!r.contacted && <button className="btn ghost small" onClick={async () => { await api("staff/coverage-demand/", { method: "PATCH", body: { ids: [r.id] } }); reload(); }}>Mark contacted</button>}</td>
          </tr>
        ))}</tbody>
      </table></div>
    </div>
  );
}
