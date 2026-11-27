"use client";
import Link from "next/link";
import { useApi, Spinner, StatusPill } from "@/components/ui";

export default function Hotspots() {
  const { data, loading } = useApi<any[]>("hotspots/");
  return (
    <section className="section wrap stack">
      <h1>Zynet hotspots</h1>
      <p className="muted">Connect to the "Zynet" Wi-Fi network, choose a package on the page that opens, and pay with M-Pesa. You're online as soon as you enter your PIN. Got a code from an agent? Enter it on the same page.</p>
      {loading && <Spinner />}
      <div className="grid">
        {(data || []).map((h) => (
          <div className="panel stack" key={h.name} style={{ ["--gap" as any]: "0.4rem" }}>
            <strong>{h.name}</strong>
            <StatusPill status={h.online ? "online" : "offline"} />
            {h.lat && <a href={`https://www.google.com/maps?q=${h.lat},${h.lng}`} target="_blank" rel="noopener noreferrer">Directions</a>}
          </div>
        ))}
        {data && data.length === 0 && <p className="muted">Our first hotspots are being installed. Check back soon.</p>}
      </div>
      <p><Link className="btn ghost" href="/hotspot">Open the hotspot page</Link></p>
    </section>
  );
}
