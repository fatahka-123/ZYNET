"use client";
import { useRef, useState } from "react";
import { api } from "@/lib/api";
import { HOTSPOT_LOGIN_URL } from "@/lib/links";

/**
 * Enter the Wi-Fi code from your SMS. The code is checked, locked to this device, and the hotspot
 * logs the device in. With no hotspot login address (e.g. inside the customer app) it just confirms.
 */
export default function CodeEntry({ mac = "", loginUrl = "", dst = "", initial = "", inPortal = true }:
  { mac?: string; loginUrl?: string; dst?: string; initial?: string; inPortal?: boolean }) {
  const [code, setCode] = useState(initial);
  const [err, setErr] = useState("");
  const [ok, setOk] = useState("");
  const [busy, setBusy] = useState(false);
  const form = useRef<HTMLFormElement>(null);
  const clean = code.trim().toUpperCase().replace(/[\s-]/g, "");
  const target = loginUrl || (inPortal ? HOTSPOT_LOGIN_URL : "");

  async function submit(e: React.FormEvent) {
    e.preventDefault(); setErr(""); setOk(""); setBusy(true);
    try {
      const r = await api("hotspot/login/", { body: { code: clean, mac } });
      setOk(`Activated: ${r.plan}. ${target ? "Connecting you now…" : "Join the Zynet Wi-Fi and you're online."}`);
      if (target) setTimeout(() => form.current?.submit(), 500);
    } catch (e: any) { setErr(e.message); } finally { setBusy(false); }
  }

  return (
    <div className="stack">
      <form className="stack" onSubmit={submit}>
        <label className="field"><span>Wi-Fi code from your SMS</span>
          <input required autoCapitalize="characters" autoComplete="one-time-code" value={code} onChange={(e) => setCode(e.target.value)}
            placeholder="10 letters and numbers" style={{ fontSize: "1.2rem", letterSpacing: "0.12em" }} /></label>
        {err && <div className="alert bad" role="alert">{err}</div>}
        {ok && <div className="alert ok" aria-live="polite">{ok}</div>}
        <button className="btn accent block" disabled={busy || clean.length < 8}>{busy ? "Checking…" : "Activate Wi-Fi"}</button>
        <small>Each code works once, on one device. Don't share it.</small>
      </form>
      {target && (
        <form ref={form} method="post" action={target} hidden>
          <input name="username" value={clean} readOnly /><input name="password" value={clean} readOnly /><input name="dst" value={dst || "https://zynet.co.ke"} readOnly />
        </form>
      )}
    </div>
  );
}
