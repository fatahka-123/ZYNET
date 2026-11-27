"use client";
import { useState } from "react";
import CodeEntry from "@/components/CodeEntry";
import HotspotBuy from "@/components/HotspotBuy";
import { useMe } from "@/components/MeContext";
import { api } from "@/lib/api";

export default function Hotspot() {
  const { me } = useMe();
  const [roam, setRoam] = useState<{ tone: string; text: string; code?: string } | null>(null);
  async function getRoaming() {
    try { const r = await api("hotspot/roaming/", { method: "POST" }); setRoam({ tone: "ok", text: `Free for ${r.valid_hours} hours from first use. Also sent by SMS.`, code: r.code }); }
    catch (e: any) { setRoam({ tone: "bad", text: e.message }); }
  }
  return (
    <div className="stack">
      <h1 style={{ fontSize: "1.8rem" }}>Hotspot Wi-Fi</h1>
      <p className="muted">Data packages from KSh 10 at any Zynet hotspot. Pay here and we text a one-time code to the paying number. Enter it on the Zynet Wi-Fi page (or below) to start. Each code works on one device only.</p>
      {me?.subscription?.status === "active" && (
        <div className="panel stack">
          <strong>Free roaming is included in your home plan</strong>
          <button className="btn accent" onClick={getRoaming}>Get today's free code</button>
          {roam && <div className={`alert ${roam.tone}`}>{roam.text}{roam.code && <div className="code">{roam.code}</div>}</div>}
        </div>
      )}
      <HotspotBuy defaultPhone={me?.phone ? "0" + me.phone.slice(3) : ""} />
      <details className="panel">
        <summary><strong>Already have a code?</strong></summary>
        <div style={{ marginTop: "0.75rem" }}><CodeEntry inPortal={false} /></div>
      </details>
    </div>
  );
}
