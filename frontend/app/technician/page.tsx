"use client";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { StatusPill, Spinner } from "@/components/ui";
import { api } from "@/lib/api";
import { dateTime } from "@/lib/format";
import { cachedGet, useOnline } from "@/lib/offline";

const kindLabel: Record<string, string> = { install: "Installation", repair: "Repair", survey: "Site survey", relocate: "Relocation" };

/** Technician home: today's numbers, my jobs, jobs anyone can pick up, and what I've finished. */
export default function TechHome() {
  const [view, setView] = useState<"open" | "pool" | "done">("open");
  const [jobs, setJobs] = useState<any[] | null>(null);
  const [stale, setStale] = useState(false);
  const [s, setS] = useState<any>(null);
  const [msg, setMsg] = useState<{ tone: string; text: string } | null>(null);
  const load = useCallback(async () => {
    try { const r = await cachedGet(`tech/jobs/?view=${view}`); setJobs(r.data); setStale(r.stale); } catch (e: any) { setMsg({ tone: "bad", text: e.message }); setJobs([]); }
    cachedGet("tech/summary/").then((r) => setS(r.data)).catch(() => {});
  }, [view]);
  const online = useOnline(load);
  useEffect(() => { setJobs(null); load(); }, [load]);
  useEffect(() => { const t = setInterval(load, 60000); return () => clearInterval(t); }, [load]);

  async function claim(id: number) {
    setMsg(null);
    try { await api(`tech/jobs/${id}/claim/`, { method: "POST" }); setMsg({ tone: "ok", text: "Job added to your list." }); load(); }
    catch (e: any) { setMsg({ tone: "bad", text: e.message }); load(); }
  }
  const today = new Date(); today.setHours(23, 59, 59);

  return (
    <div className="stack" style={{ ["--gap" as any]: "1.2rem", maxWidth: 820 }}>
      {(!online || stale) && <div className="alert offline-banner">No signal. Showing your last saved jobs; updates you make are sent when you're back online.</div>}
      <h1 style={{ fontSize: "1.9rem", margin: 0 }}>My work</h1>
      {s && (
        <div className="grid" style={{ ["--min" as any]: "140px" }}>
          <div className="panel"><small>Due today</small><div className="stat">{s.today}</div></div>
          <div className="panel"><small>Open jobs</small><div className="stat">{s.open}</div></div>
          <div className="panel"><small>Done this week</small><div className="stat">{s.done_week}</div>{s.avg_signal_week && <small>Avg signal {s.avg_signal_week} dBm</small>}</div>
          <Link href="/technician/inventory" className="panel" style={{ textDecoration: "none" }}><small>Devices with me</small><div className="stat">{s.devices_held}</div></Link>
        </div>
      )}
      <div className="tabs" role="tablist">
        {([["open", "My jobs"], ["pool", `Available${s?.pool ? ` (${s.pool})` : ""}`], ["done", "Done"]] as const).map(([v, l]) => (
          <button key={v} role="tab" aria-selected={view === v} className={`chip ${view === v ? "on" : ""}`} onClick={() => setView(v)}>{l}</button>
        ))}
      </div>
      {msg && <div className={`alert ${msg.tone}`} aria-live="polite">{msg.text}</div>}
      {!jobs ? <Spinner /> : jobs.length === 0 ? (
        <p className="muted">{view === "open" ? "No open jobs. Check Available for jobs you can pick up." : view === "pool" ? "No unassigned jobs right now." : "Nothing completed yet."}</p>
      ) : (
        <div className="stack" style={{ ["--gap" as any]: "0.7rem" }}>
          {jobs.map((j) => {
            const late = view === "open" && j.scheduled_for && new Date(j.scheduled_for) < new Date();
            const isToday = j.scheduled_for && new Date(j.scheduled_for) <= today;
            return (
              <div key={j.id} className="panel stack" style={{ ["--gap" as any]: "0.45rem", borderColor: late ? "var(--warn)" : undefined }}>
                <div className="row between">
                  <strong>{kindLabel[j.kind] || j.kind} for {j.customer.name}</strong>
                  <StatusPill status={j.status} />
                </div>
                <span className="muted">
                  {view === "done" ? `Completed ${dateTime(j.completed_at)}` : j.scheduled_for ? `${isToday ? "Today, " : ""}${dateTime(j.scheduled_for)}${late ? " (late)" : ""}` : "Not scheduled yet"}
                  {j.address ? `, ${j.address}` : ""}
                </span>
                {j.plan && <small>{j.plan}{j.site ? `, from ${j.site}` : ""}{view === "done" && j.signal_dbm ? `. Signal ${j.signal_dbm} dBm` : ""}</small>}
                <div className="row">
                  {view === "pool" ? <button className="btn accent small" onClick={() => claim(j.id)}>Take this job</button> : <Link className="btn small" href={`/technician/jobs/${j.id}`}>Open</Link>}
                  {view !== "done" && <a className="btn ghost small" href={`tel:+${j.customer.phone}`}>Call</a>}
                  {view !== "done" && j.lat && <a className="btn ghost small" href={`https://www.google.com/maps/dir/?api=1&destination=${j.lat},${j.lng}`} target="_blank" rel="noopener noreferrer">Directions</a>}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
