"use client";
import { useApi, Spinner, ErrorNote } from "@/components/ui";

export default function Usage() {
  const { data, error, loading } = useApi<any[]>("usage/");
  if (loading) return <Spinner />;
  const rows = data || [];
  const max = Math.max(1, ...rows.map((r) => r.download_mb));
  const total = rows.reduce((s, r) => s + r.download_mb + r.upload_mb, 0);
  const busiest = rows.reduce((a: any, r) => (!a || r.download_mb > a.download_mb ? r : a), null);
  return (
    <div className="stack">
      <h1 style={{ fontSize: "1.8rem" }}>Usage</h1>
      <ErrorNote message={error} />
      {rows.length === 0 ? <p className="muted">Usage appears here a day after your first connection.</p> : (<>
        <div className="grid" style={{ ["--min" as any]: "150px" }}>
          <div className="panel"><small>Last 30 days</small><div className="stat">{(total / 1024).toFixed(1)} GB</div></div>
          <div className="panel"><small>Busiest day</small><div className="stat" style={{ fontSize: "1.3rem" }}>{busiest && new Date(busiest.date).toLocaleDateString("en-KE", { day: "numeric", month: "short" })}</div><small>{busiest && (busiest.download_mb / 1024).toFixed(1)} GB</small></div>
        </div>
        <div className="panel stack">
          <strong>Downloads per day</strong>
          <div className="bars" role="img" aria-label={`Daily downloads over ${rows.length} days, highest ${(max / 1024).toFixed(1)} GB`}>
            {rows.map((r) => <span key={r.date} className={r === busiest ? "hi" : ""} style={{ height: `${(r.download_mb / max) * 100}%` }} title={`${r.date}: ${(r.download_mb / 1024).toFixed(2)} GB`} />)}
          </div>
          <small>Unlimited data on every plan. Tip: big downloads after 1am run at double speed.</small>
        </div>
      </>)}
    </div>
  );
}
