"use client";
import Link from "next/link";
import { useState } from "react";
import { StatusPill } from "@/components/ui";
import { api } from "@/lib/api";

const names: Record<string, string> = { account: "Your plan", tower: "Our tower", uplink: "Internet link", incident: "Outages nearby" };

export default function Doctor() {
  const [res, setRes] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  async function run() {
    setBusy(true); setErr("");
    try { setRes(await api("doctor/", { method: "POST" })); } catch (e: any) { setErr(e.message); } finally { setBusy(false); }
  }
  return (
    <div className="stack">
      <h1 style={{ fontSize: "1.8rem" }}>Network Doctor</h1>
      <p className="muted">Checks your plan, the tower that serves you, our internet link and any outages, in about two seconds.</p>
      <button className="btn accent block" onClick={run} disabled={busy}>{busy ? "Checking…" : res ? "Check again" : "Diagnose my internet"}</button>
      {err && <div className="alert bad">{err}</div>}
      {res && (
        <div className="stack" aria-live="polite">
          <div className="panel" style={{ padding: 0 }}>
            {res.checks.map((c: any) => (
              <div key={c.name} className="list-link" style={{ alignItems: "flex-start" }}>
                <div><strong>{names[c.name] || c.name}</strong><p className="muted" style={{ margin: "0.2rem 0 0" }}>{c.message}</p></div>
                <StatusPill status={c.status} />
              </div>
            ))}
          </div>
          <div className={`alert ${res.ticket_id ? "" : "ok"}`}>{res.verdict}{res.ticket_id && <> <Link href="/customer/support">View ticket #{res.ticket_id}</Link></>}</div>
          {!res.ticket_id && (
            <div className="panel stack">
              <strong>Still having trouble?</strong>
              <ol style={{ margin: 0, paddingLeft: "1.2rem" }}>
                <li>Unplug your Wi-Fi router for 30 seconds, then plug it back in.</li>
                <li>Move closer to the router, or check how many devices are using it.</li>
                <li>Try a cable if you can, to rule out Wi-Fi.</li>
              </ol>
              <Link className="btn ghost" href="/customer/support?new=1">Report a problem</Link>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
