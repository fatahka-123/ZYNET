"use client";
import { useState } from "react";
import Scanner from "@/components/Scanner";
import { useApi, Spinner } from "@/components/ui";
import { api } from "@/lib/api";

const kinds: [string, string][] = [["cpe", "Outdoor unit"], ["router", "Wi-Fi router"], ["ap", "Access point"], ["switch", "Switch"], ["other", "Other"]];
const statusLabel: Record<string, string> = { in_stock: "In the store", with_tech: "With a technician", installed: "Installed", faulty: "Faulty", returned: "Returned" };

/** Scan a device label (or type the serial) to check it out of the store, return it or mark it faulty. */
export default function Inventory() {
  const mine = useApi<any[]>("tech/inventory/");
  const [serial, setSerial] = useState("");
  const [kind, setKind] = useState("cpe");
  const [model, setModel] = useState("");
  const [found, setFound] = useState<any>(undefined);
  const [msg, setMsg] = useState<{ tone: string; text: string } | null>(null);
  const [scanning, setScanning] = useState(false);

  async function lookup(s = serial) {
    s = s.trim(); if (!s) return;
    setMsg(null);
    try { const r = await api<any[]>(`tech/inventory/?serial=${encodeURIComponent(s)}`); setFound(r[0] || null); if (r[0]) setKind(r[0].kind); }
    catch (e: any) { setMsg({ tone: "bad", text: e.message }); }
  }
  async function update(status: string) {
    setMsg(null);
    try {
      const r = await api("tech/inventory/", { body: { serial: serial.trim(), kind, model, status } });
      setMsg({ tone: "ok", text: `${r.serial}: ${statusLabel[r.status] || r.status}${r.created ? " (added to inventory)" : ""}` });
      lookup(); mine.reload();
    } catch (e: any) { setMsg({ tone: "bad", text: e.message }); }
  }

  return (
    <div className="stack">
      <h1>Devices</h1>
      <div className="panel stack">
        {scanning ? (
          <Scanner onResult={(t) => { setScanning(false); setSerial(t); lookup(t); }} onClose={() => setScanning(false)} />
        ) : (
          <button className="btn accent block" onClick={() => { setMsg(null); setScanning(true); }}>Scan a device label</button>
        )}
        <form className="row" style={{ flexWrap: "nowrap" }} onSubmit={(e) => { e.preventDefault(); lookup(); }}>
          <input aria-label="Serial number" placeholder="or type the serial number" value={serial} onChange={(e) => { setSerial(e.target.value); setFound(undefined); }} autoCapitalize="characters" />
          <button className="btn ghost" disabled={!serial.trim()}>Look up</button>
        </form>
        {found && (
          <div className="alert ok"><strong>{found.serial}</strong>: {kinds.find(([k]) => k === found.kind)?.[1] || found.kind}{found.model ? ` ${found.model}` : ""}. {statusLabel[found.status] || found.status}{found.customer ? ` at ${found.customer}` : ""}.</div>
        )}
        {found === null && <div className="alert">{serial} isn't in the inventory yet. Choose its type below and take it from the store to add it.</div>}
        {serial.trim() && found !== undefined && (
          <>
            <div className="row">
              <select aria-label="Device type" value={kind} onChange={(e) => setKind(e.target.value)} style={{ width: "auto" }}>{kinds.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select>
              {found === null && <input aria-label="Model (optional)" placeholder="Model (optional)" value={model} onChange={(e) => setModel(e.target.value)} style={{ flex: 1 }} />}
            </div>
            <div className="row">
              <button className="btn small" onClick={() => update("with_tech")}>Take from store</button>
              <button className="btn small ghost" onClick={() => update("in_stock")}>Return to store</button>
              <button className="btn small danger" onClick={() => update("faulty")}>Mark faulty</button>
            </div>
          </>
        )}
        {msg && <div className={`alert ${msg.tone}`} aria-live="polite">{msg.text}</div>}
      </div>
      <h2 style={{ margin: 0 }}>With me</h2>
      {mine.loading ? <Spinner /> : (mine.data || []).length === 0 ? <p className="muted">Nothing checked out to you.</p> : (
        <div className="panel" style={{ padding: 0 }}>
          {(mine.data || []).map((d) => (
            <button key={d.serial} className="list-link" style={{ width: "100%", background: "none", border: 0, textAlign: "left", cursor: "pointer" }} onClick={() => { setSerial(d.serial); lookup(d.serial); window.scrollTo({ top: 0, behavior: "smooth" }); }}>
              <span><strong>{d.serial}</strong> <small className="muted">{kinds.find(([k]) => k === d.kind)?.[1] || d.kind} {d.model}</small></span><span aria-hidden>›</span>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
