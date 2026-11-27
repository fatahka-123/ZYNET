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
    </div>
  );
}
