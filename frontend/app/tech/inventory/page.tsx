"use client";
import { useEffect, useRef, useState } from "react";
import { useApi, Spinner } from "@/components/ui";
import { api } from "@/lib/api";

/** Scan device QR codes with the phone camera (BarcodeDetector where available) or type the serial. */
export default function Inventory() {
  const mine = useApi<any[]>("tech/inventory/");
  const [serial, setSerial] = useState("");
  const [kind, setKind] = useState("cpe");
  const [found, setFound] = useState<any>(null);
  const [msg, setMsg] = useState("");
  const [scanning, setScanning] = useState(false);
  const video = useRef<HTMLVideoElement>(null);

  useEffect(() => {
    if (!scanning) return;
    let stream: MediaStream | null = null, stop = false;
    (async () => {
      const BD = (window as any).BarcodeDetector;
      if (!BD) { setMsg("This phone can't scan in the browser. Type the serial instead."); setScanning(false); return; }
      try {
        stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment" } });
        if (video.current) { video.current.srcObject = stream; await video.current.play(); }
        const detector = new BD({ formats: ["qr_code", "code_128", "ean_13"] });
        while (!stop) {
          const codes = video.current ? await detector.detect(video.current) : [];
          if (codes.length) { setSerial(codes[0].rawValue); setScanning(false); lookup(codes[0].rawValue); break; }
          await new Promise((r) => setTimeout(r, 300));
        }
      } catch { setMsg("Camera permission was denied."); setScanning(false); }
    })();
    return () => { stop = true; stream?.getTracks().forEach((t) => t.stop()); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [scanning]);

  async function lookup(s = serial) { const r = await api<any[]>(`tech/inventory/?serial=${encodeURIComponent(s)}`); setFound(r[0] || null); if (!r[0]) setMsg("Not in inventory yet. Choose a type and scan it in."); }
  async function update(status: string) {
    setMsg("");
    try { const r = await api("tech/inventory/", { body: { serial, kind, status } }); setMsg(`${r.serial}: ${r.status}${r.created ? " (new)" : ""}`); lookup(); mine.reload(); } catch (e: any) { setMsg(e.message); }
  }

  return (
    <div className="stack" style={{ maxWidth: 640 }}>
      <h1 style={{ fontSize: "1.9rem" }}>Inventory</h1>
      <div className="panel stack">
        <div className="row"><input aria-label="Serial" placeholder="Serial number" value={serial} onChange={(e) => setSerial(e.target.value)} style={{ flex: 1 }} />
          <button className="btn ghost" onClick={() => lookup()} disabled={!serial}>Look up</button><button className="btn" onClick={() => setScanning(true)}>Scan</button></div>
        {scanning && <video ref={video} playsInline muted style={{ width: "100%", borderRadius: 12 }} />}
        {found && <p>{found.kind} {found.model}: <strong>{found.status}</strong>{found.customer ? `, at ${found.customer}` : ""}</p>}
        <div className="row">
          <select aria-label="Type" value={kind} onChange={(e) => setKind(e.target.value)} style={{ width: "auto" }}>{["cpe", "router", "ap", "switch", "other"].map((k) => <option key={k}>{k}</option>)}</select>
          <button className="btn small" disabled={!serial} onClick={() => update("with_tech")}>Take from store</button>
          <button className="btn small ghost" disabled={!serial} onClick={() => update("in_stock")}>Return to store</button>
          <button className="btn small danger" disabled={!serial} onClick={() => update("faulty")}>Mark faulty</button>
        </div>
        {msg && <div className="alert">{msg}</div>}
      </div>
      <h2>With me</h2>
      {mine.loading ? <Spinner /> : (mine.data || []).length === 0 ? <p className="muted">Nothing checked out to you.</p> : (
        <ul>{(mine.data || []).map((d) => <li key={d.serial}>{d.kind} {d.model} {d.serial}</li>)}</ul>
      )}
    </div>
  );
}
