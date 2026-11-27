"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { dataText } from "./hotspotFormat";

/** Live view of this device's Wi-Fi package: data left, time left, and a warning when it's running low. */
export default function HotspotSession({ mac, onBuyMore }: { mac: string; onBuyMore: () => void }) {
  const [s, setS] = useState<any>(null);
  useEffect(() => {
    if (!mac) return;
    let alive = true;
    const load = () => api(`hotspot/session/?mac=${encodeURIComponent(mac)}`).then((r) => alive && setS(r)).catch(() => {});
    load();
    const t = setInterval(load, 60000);
    return () => { alive = false; clearInterval(t); };
  }, [mac]);
  if (!s || (!s.active && !["used_up", "expired"].includes(s.status))) return null;

  if (!s.active) {
    return (
      <div className="alert bad stack" style={{ ["--gap" as any]: "0.6rem" }} aria-live="polite">
        <strong>{s.status === "used_up" ? "Your data is finished" : "Your package has ended"}</strong>
        <span>Pick a new package below to keep browsing. It takes a few seconds.</span>
        <button className="btn accent small" onClick={onBuyMore}>Buy more data</button>
      </div>
    );
  }
  const used = s.data_limit_mb ? Math.min(100, Math.round((s.used_mb / s.data_limit_mb) * 100)) : null;
  const hours = s.minutes_left != null ? Math.floor(s.minutes_left / 60) : null;
  return (
    <div className={`panel stack ${s.running_low ? "low" : ""}`} style={{ ["--gap" as any]: "0.6rem" }} aria-live="polite">
      <div className="row between"><strong>You're connected: {s.package}</strong><span className="pill ok">{s.speed_mbps} Mbps</span></div>
      {used != null && (
        <>
          <div className="meter" role="meter" aria-valuemin={0} aria-valuemax={100} aria-valuenow={100 - used} aria-label="Data left">
            <span style={{ width: `${100 - used}%`, background: s.running_low ? "var(--warn)" : "var(--glow)" }} />
          </div>
          <div className="row between"><span className="stat" style={{ fontSize: "1.5rem" }}>{dataText(s.remaining_mb)} left</span><small>of {dataText(s.data_limit_mb)}</small></div>
        </>
      )}
      {hours != null && <small>Time left: {hours >= 24 ? `${Math.floor(hours / 24)} d ${hours % 24} h` : `${hours} h ${s.minutes_left % 60} min`}</small>}
      {s.running_low && (
        <div className="row between alert" style={{ borderLeftColor: "var(--warn)" }}>
          <span>Almost finished. Top up now so you don't get cut off.</span>
          <button className="btn small accent" onClick={onBuyMore}>Buy more</button>
        </div>
      )}
    </div>
  );
}
