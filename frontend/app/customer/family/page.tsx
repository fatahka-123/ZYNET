"use client";
import { useState } from "react";
import { useMe } from "@/components/MeContext";
import { useApi, Spinner } from "@/components/ui";
import { api } from "@/lib/api";

export default function Family() {
  const { me, reload } = useMe();
  const wifi = useApi<any>("wifi/");
  const [f, setF] = useState({ ssid: "", password: "", guest_enabled: false });
  const [msg, setMsg] = useState("");
  if (!me) return <Spinner />;
  async function toggleSafe() {
    await api("me/", { method: "PATCH", body: { safe_browsing: !me!.safe_browsing } });
    reload();
  }
  async function saveWifi(e: React.FormEvent) {
    e.preventDefault(); setMsg("");
    const body: any = { guest_enabled: f.guest_enabled };
    if (f.ssid) body.ssid = f.ssid;
    if (f.password) body.password = f.password;
    try { const r = await api("wifi/", { body }); setMsg(r.status === "applied" ? "Saved. Your router will restart Wi-Fi in a few seconds." : "Saved. We'll apply it to your router shortly."); wifi.reload(); }
    catch (e: any) { setMsg(e.message); }
  }
  return (
    <div className="stack">
      <h1 style={{ fontSize: "1.8rem" }}>Family and Wi-Fi</h1>
      <div className="panel row between">
        <div style={{ maxWidth: 380 }}><strong>Safe browsing</strong><p className="muted" style={{ margin: 0 }}>Blocks adult and harmful sites for every device in your home. Works with any router.</p></div>
        <button className={`btn small ${me.safe_browsing ? "" : "ghost"}`} role="switch" aria-checked={me.safe_browsing} onClick={toggleSafe}>{me.safe_browsing ? "On" : "Off"}</button>
      </div>
      <div className="panel stack">
        <strong>Home Wi-Fi name and password</strong>
        {wifi.loading ? <Spinner /> : wifi.data?.managed ? (
          <form className="stack" onSubmit={saveWifi}>
            <label className="field"><span>Wi-Fi name</span><input maxLength={32} value={f.ssid} onChange={(e) => setF({ ...f, ssid: e.target.value })} placeholder="Leave blank to keep" /></label>
            <label className="field"><span>New Wi-Fi password</span><input type="password" minLength={8} maxLength={63} value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })} placeholder="At least 8 characters" /></label>
            <label className="check"><input type="checkbox" checked={f.guest_enabled} onChange={(e) => setF({ ...f, guest_enabled: e.target.checked })} /><span>Guest Wi-Fi for visitors</span></label>
            <button className="btn">Save Wi-Fi settings</button>
            {wifi.data.last_change && <small>Last change: {wifi.data.last_change.status}</small>}
          </form>
        ) : <p className="muted" style={{ margin: 0 }}>{wifi.data?.detail}</p>}
        {msg && <div className="alert">{msg}</div>}
      </div>
    </div>
  );
}
