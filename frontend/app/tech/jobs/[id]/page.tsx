"use client";
import { useParams, useRouter } from "next/navigation";
import { useRef, useState } from "react";
import { useApi, Spinner, StatusPill } from "@/components/ui";
import { api } from "@/lib/api";

/** Signal quality bands for 5 GHz CPEs (dBm): the meter turns bright when aiming is good enough. */
function AlignmentMeter() {
  const [dbm, setDbm] = useState(-75);
  const [peak, setPeak] = useState(-90);
  const pct = Math.max(0, Math.min(100, ((dbm + 90) / 45) * 100));
  const verdict = dbm >= -60 ? ["ok", "Excellent. Lock the bracket."] : dbm >= -68 ? ["ok", "Good. Small turns to improve."] : dbm >= -75 ? ["warn", "Fair. Keep turning slowly."] : ["bad", "Weak. Check line of sight to the tower."];
  return (
    <div className="panel stack">
      <strong>Antenna alignment</strong>
      <small>Read the signal from the CPE's web page or app, enter it as you turn the antenna, and stop at the best reading.</small>
      <input type="range" min={-90} max={-45} value={dbm} aria-label="Signal in dBm" onChange={(e) => { const v = Number(e.target.value); setDbm(v); setPeak(Math.max(peak, v)); }} />
      <div style={{ height: 14, background: "var(--surface-2)", borderRadius: 7, overflow: "hidden" }}>
        <div style={{ width: `${pct}%`, height: "100%", background: verdict[0] === "ok" ? "var(--accent)" : verdict[0] === "warn" ? "var(--warn)" : "var(--bad)", transition: "width .2s" }} />
      </div>
      <div className="row between"><span className="stat">{dbm} dBm</span><span className={`pill ${verdict[0]}`}>{verdict[1]}</span></div>
      <small>Best so far: {peak} dBm</small>
    </div>
  );
}

export default function JobDetail() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const { data: j, reload } = useApi<any>(`tech/jobs/${id}/`);
  const [f, setF] = useState({ cpe_serial: "", router_serial: "", signal_dbm: "", ccq_percent: "", notes: "" });
  const [photos, setPhotos] = useState<File[]>([]);
  const [msg, setMsg] = useState("");
  const [busy, setBusy] = useState(false);
  const file = useRef<HTMLInputElement>(null);
  if (!j) return <Spinner />;

  const setStatus = async (status: string) => { await api(`tech/jobs/${id}/`, { method: "PATCH", body: { status } }); reload(); };
  async function complete(e: React.FormEvent) {
    e.preventDefault(); setBusy(true); setMsg("");
    const form = new FormData();
    Object.entries(f).forEach(([k, v]) => v && form.append(k, v));
    photos.forEach((p) => form.append("photos", p));
    try { await api(`tech/jobs/${id}/complete/`, { form }); router.push("/tech"); } catch (e: any) { setMsg(e.message); } finally { setBusy(false); }
  }
  const set = (k: string) => (e: any) => setF({ ...f, [k]: e.target.value });

  return (
    <div className="stack" style={{ ["--gap" as any]: "1.25rem", maxWidth: 640 }}>
      <div className="row between"><h1 style={{ fontSize: "1.7rem", margin: 0 }}>Job #{j.id}</h1><StatusPill status={j.status} /></div>
      <div className="panel stack" style={{ ["--gap" as any]: "0.35rem" }}>
        <strong>{j.customer.name} ({j.customer.account_number})</strong>
        <a href={`tel:+${j.customer.phone}`}>Call {j.customer.phone}</a>
        <span>{j.address}</span>
        {j.lat && <a href={`https://www.google.com/maps/dir/?api=1&destination=${j.lat},${j.lng}`} target="_blank" rel="noopener noreferrer">Navigate with Google Maps</a>}
        {j.plan && <small>Plan: {j.plan}. Tower: {j.site || "confirm on site"}.</small>}
        {j.notes && <small>Notes: {j.notes}</small>}
      </div>
      {j.status !== "done" && (
        <div className="row">
          <button className="btn ghost" onClick={() => setStatus("en_route")}>I'm on the way</button>
          <button className="btn ghost" onClick={() => setStatus("on_site")}>I've arrived</button>
        </div>
      )}
      <AlignmentMeter />
      <form className="panel stack" onSubmit={complete}>
        <strong>Complete the job</strong>
        <label className="field"><span>Outdoor CPE serial (scan the QR or type)</span><input value={f.cpe_serial} onChange={set("cpe_serial")} /></label>
        <label className="field"><span>Router serial (if supplied)</span><input value={f.router_serial} onChange={set("router_serial")} /></label>
        <div className="row">
          <label className="field" style={{ flex: 1 }}><span>Final signal (dBm)</span><input type="number" value={f.signal_dbm} onChange={set("signal_dbm")} /></label>
          <label className="field" style={{ flex: 1 }}><span>CCQ %</span><input type="number" value={f.ccq_percent} onChange={set("ccq_percent")} /></label>
        </div>
        <label className="field"><span>Notes</span><textarea value={f.notes} onChange={set("notes")} /></label>
        <div className="row"><button type="button" className="btn ghost" onClick={() => file.current?.click()}>Add installation photos ({photos.length})</button></div>
        <input ref={file} type="file" accept="image/*" capture="environment" multiple hidden onChange={(e) => setPhotos([...photos, ...Array.from(e.target.files || [])].slice(0, 6))} />
        {msg && <div className="alert bad">{msg}</div>}
        <button className="btn accent block" disabled={busy}>{busy ? "Saving…" : "Mark complete and activate customer"}</button>
        <small>Completing assigns the devices, links the customer to the tower, creates their network account and switches the internet on if they've paid.</small>
      </form>
    </div>
  );
}
