"use client";
import { useState } from "react";
import Logo from "@/components/Logo";
import QR from "@/components/QR";
import { useApi } from "@/components/ui";
import { wifiUrl } from "@/lib/links";

/** Printable QR posters for hotspots: scanning opens the Zynet Wi-Fi page to buy data from KSh 10. */
export default function QRPosters() {
  const sites = useApi<any[]>("staff/sites/");
  const hotspots = (sites.data || []).filter((s) => s.kind === "hotspot");
  const [site, setSite] = useState<string>("");
  const chosen = hotspots.find((s) => String(s.id) === site);
  const url = wifiUrl(chosen ? { site: String(chosen.id) } : {});

  return (
    <div className="stack" style={{ ["--gap" as any]: "1.25rem" }}>
      <h1 style={{ fontSize: "1.9rem" }} className="no-print">QR posters</h1>
      <p className="muted no-print">Print one for each hotspot: stick it on walls, counters and matatu stages. People join the Zynet Wi-Fi, scan, pick a data package and pay with M-Pesa. Their code arrives by SMS.</p>
      <div className="row no-print">
        <select aria-label="Hotspot" value={site} onChange={(e) => setSite(e.target.value)} style={{ width: "auto" }}>
          <option value="">Any hotspot</option>{hotspots.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
        </select>
        <button className="btn" onClick={() => window.print()}>Print poster</button>
      </div>
      <div className="poster print-sheet">
        <Logo light size={34} tagline />
        <div className="display" style={{ fontSize: "2.2rem", fontWeight: 700, lineHeight: 1.1 }}>Zynet Wi-Fi</div>
        <div style={{ fontSize: "1.15rem", opacity: 0.9 }}>Data from KSh 10. Pay with M-Pesa.</div>
        <div style={{ padding: 12, background: "#fff", borderRadius: 18 }}><QR value={url} size={240} label="Scan to buy Zynet Wi-Fi" /></div>
        <ol style={{ textAlign: "left", margin: 0, paddingLeft: "1.2rem", lineHeight: 1.7 }}>
          <li>Connect to the <strong>Zynet</strong> Wi-Fi network</li>
          <li>Scan this code and choose a data package</li>
          <li>Pay with M-Pesa and enter the code we text you</li>
        </ol>
        {chosen && <small style={{ opacity: 0.7 }}>{chosen.name}</small>}
      </div>
      <small className="no-print">Link in the code: {url}</small>
    </div>
  );
}
