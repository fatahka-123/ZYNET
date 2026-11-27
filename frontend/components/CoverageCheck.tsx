"use client";
import Link from "next/link";
import { useState } from "react";
import { api } from "@/lib/api";

export type Coverage = { covered: boolean; message: string; nearest_site?: string; distance_km?: number };

export default function CoverageCheck({ onResult }: { onResult?: (c: Coverage, lat: number, lng: number) => void }) {
  const [lat, setLat] = useState("");
  const [lng, setLng] = useState("");
  const [busy, setBusy] = useState(false);
  const [res, setRes] = useState<Coverage | null>(null);
  const [err, setErr] = useState("");
  const [req, setReq] = useState({ name: "", phone: "", area: "", wants: "home" });
  const [reqMsg, setReqMsg] = useState("");
  async function bringHere(e: React.FormEvent) {
    e.preventDefault(); setReqMsg("");
    try { const r = await api("coverage/request/", { body: { ...req, lat, lng } }); setReqMsg(r.message); }
    catch (e: any) { setReqMsg(e.message); }
  }

  async function check(la = lat, ln = lng) {
    setBusy(true); setErr("");
    try {
      const r = await api<Coverage>(`coverage/?lat=${la}&lng=${ln}`);
      setRes(r);
      onResult?.(r, Number(la), Number(ln));
    } catch (e: any) { setErr(e.message); } finally { setBusy(false); }
  }

  function locate() {
    if (!navigator.geolocation) { setErr("Your browser can't share location. Enter coordinates instead."); return; }
    setBusy(true);
    navigator.geolocation.getCurrentPosition(
      (p) => { const la = p.coords.latitude.toFixed(6), ln = p.coords.longitude.toFixed(6); setLat(la); setLng(ln); check(la, ln); },
      () => { setBusy(false); setErr("Location permission was denied. Enter coordinates from Google Maps instead (press and hold your home)."); },
      { enableHighAccuracy: true, timeout: 15000 },
    );
  }

  return (
    <div className="stack">
      <button className="btn accent" onClick={locate} disabled={busy}>Use my current location</button>
      <details>
        <summary className="muted">Not at home? Enter the coordinates instead</summary>
        <div className="row" style={{ marginTop: "0.75rem" }}>
          <input aria-label="Latitude" placeholder="Latitude e.g. -1.4740" value={lat} onChange={(e) => setLat(e.target.value)} style={{ flex: 1 }} />
          <input aria-label="Longitude" placeholder="Longitude e.g. 36.9600" value={lng} onChange={(e) => setLng(e.target.value)} style={{ flex: 1 }} />
          <button className="btn" onClick={() => check()} disabled={busy || !lat || !lng}>Check</button>
        </div>
      </details>
      {busy && <div className="row"><span className="spinner" /><span className="muted">Checking towers near you…</span></div>}
      {err && <div className="alert bad">{err}</div>}
      {res && (
        <div className={`alert ${res.covered ? "ok" : ""}`} aria-live="polite">
          <p style={{ margin: 0 }}>{res.message}</p>
          {res.covered && !onResult && <p style={{ margin: "0.75rem 0 0" }}><Link className="btn small" href={`/join?lat=${lat}&lng=${lng}`}>Book my installation</Link></p>}
        </div>
      )}
      {res && !res.covered && (
        reqMsg ? <div className="alert ok" aria-live="polite">{reqMsg}</div> : (
          <form className="panel stack" onSubmit={bringHere}>
            <strong>Bring Zynet here</strong>
            <small>Tell us you're interested. We build where the most people are waiting, and we'll text you when we arrive.</small>
            <label className="field"><span>Your name</span><input required value={req.name} onChange={(e) => setReq({ ...req, name: e.target.value })} /></label>
            <label className="field"><span>Phone</span><input required inputMode="tel" value={req.phone} onChange={(e) => setReq({ ...req, phone: e.target.value })} /></label>
            <label className="field"><span>Area or estate name</span><input value={req.area} onChange={(e) => setReq({ ...req, area: e.target.value })} placeholder="e.g. Isinya, Milimani estate" /></label>
            <label className="field"><span>I'd like</span><select value={req.wants} onChange={(e) => setReq({ ...req, wants: e.target.value })}>
              <option value="home">Home internet</option><option value="business">Business internet</option><option value="hotspot">A Wi-Fi hotspot nearby</option></select></label>
            <button className="btn accent">Count me in</button>
          </form>
        )
      )}
    </div>
  );
}
