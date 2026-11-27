"use client";
import { useEffect, useRef, useState } from "react";

/**
 * Camera scanner for device serials: QR codes and barcodes (Code 128, Code 39, EAN, Data Matrix).
 * Uses the phone's built-in detector when there is one (fast), otherwise ZXing, which works in every modern browser
 * including iPhone Safari. If live camera isn't possible, the technician can take a photo of the label instead.
 */
export default function Scanner({ onResult, onClose }: { onResult: (text: string) => void; onClose: () => void }) {
  const video = useRef<HTMLVideoElement>(null);
  const photo = useRef<HTMLInputElement>(null);
  const [status, setStatus] = useState("Starting camera…");
  const [error, setError] = useState("");
  const [torch, setTorch] = useState<{ on: boolean; track: MediaStreamTrack } | null>(null);
  const done = useRef(false);

  const finish = (text: string) => {
    if (done.current || !text) return;
    done.current = true;
    try { navigator.vibrate?.(80); } catch {}
    onResult(text.trim());
  };

  useEffect(() => {
    let stream: MediaStream | null = null;
    let controls: { stop: () => void } | null = null;
    let stop = false;
    (async () => {
      if (!window.isSecureContext || !navigator.mediaDevices?.getUserMedia) {
        setError("The camera only works on a secure (https) page. Take a photo of the label or type the serial."); return;
      }
      try {
        stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: { ideal: "environment" }, width: { ideal: 1280 }, height: { ideal: 720 } }, audio: false });
      } catch (e: any) {
        const n = e?.name || "";
        setError(n === "NotAllowedError" ? "Camera access is blocked. Allow the camera for this site in your browser settings, or take a photo of the label."
          : n === "NotFoundError" ? "No camera found on this device. Take a photo of the label or type the serial."
          : n === "NotReadableError" ? "The camera is being used by another app. Close it and try again."
          : "The camera couldn't start. Take a photo of the label or type the serial.");
        return;
      }
      if (stop || !video.current) { stream.getTracks().forEach((t) => t.stop()); return; }
      video.current.srcObject = stream;
      await video.current.play().catch(() => {});
      const track = stream.getVideoTracks()[0];
      try { if ((track.getCapabilities?.() as any)?.torch) setTorch({ on: false, track }); } catch {}
      setStatus("Point the camera at the QR code or barcode on the label");

      const BD = (window as any).BarcodeDetector;
      let native: any = null;
      try {
        if (BD) {
          const supported: string[] = await BD.getSupportedFormats();
          const want = ["qr_code", "code_128", "code_39", "ean_13", "ean_8", "data_matrix", "upc_a"].filter((f) => supported.includes(f));
          if (want.length) native = new BD({ formats: want });
        }
      } catch { native = null; }

      if (native) {
        while (!stop && !done.current) {
          try {
            const codes = await native.detect(video.current);
            if (codes.length) { finish(codes[0].rawValue); break; }
          } catch {}
          await new Promise((r) => setTimeout(r, 200));
        }
        return;
      }
      const { BrowserMultiFormatReader } = await import("@zxing/browser");
      const { DecodeHintType, BarcodeFormat } = await import("@zxing/library");
      const hints = new Map();
      hints.set(DecodeHintType.POSSIBLE_FORMATS, [BarcodeFormat.QR_CODE, BarcodeFormat.CODE_128, BarcodeFormat.CODE_39, BarcodeFormat.EAN_13, BarcodeFormat.EAN_8, BarcodeFormat.DATA_MATRIX, BarcodeFormat.UPC_A]);
      hints.set(DecodeHintType.TRY_HARDER, true);
      const reader = new BrowserMultiFormatReader(hints, { delayBetweenScanAttempts: 150 });
      if (stop) return;
      controls = await reader.decodeFromVideoElement(video.current, (result) => { if (result) finish(result.getText()); });
    })();
    return () => { stop = true; controls?.stop(); stream?.getTracks().forEach((t) => t.stop()); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function fromPhoto(file?: File) {
    if (!file) return;
    setError(""); setStatus("Reading the photo…");
    const url = URL.createObjectURL(file);
    try {
      const { BrowserMultiFormatReader } = await import("@zxing/browser");
      const { DecodeHintType } = await import("@zxing/library");
      const hints = new Map(); hints.set(DecodeHintType.TRY_HARDER, true);
      const r = await new BrowserMultiFormatReader(hints).decodeFromImageUrl(url);
      finish(r.getText());
    } catch {
      setError("No code found in that photo. Get closer, keep it sharp and well lit, or type the serial."); setStatus("");
    } finally { URL.revokeObjectURL(url); }
  }
  async function toggleTorch() {
    if (!torch) return;
    try { await torch.track.applyConstraints({ advanced: [{ torch: !torch.on } as any] }); setTorch({ ...torch, on: !torch.on }); } catch {}
  }

  return (
    <div className="scanner stack" role="dialog" aria-label="Scan a device label">
      {!error && (
        <div className="scanner-view">
          <video ref={video} playsInline muted autoPlay />
          <span className="scanner-frame" aria-hidden />
        </div>
      )}
      {error ? <div className="alert bad">{error}</div> : <small aria-live="polite">{status}</small>}
      <div className="row">
        <button type="button" className="btn ghost small" onClick={() => photo.current?.click()}>Take a photo of the label</button>
        {torch && <button type="button" className="btn ghost small" onClick={toggleTorch}>{torch.on ? "Light off" : "Light on"}</button>}
        <button type="button" className="btn ghost small" onClick={onClose}>Cancel</button>
      </div>
      <input ref={photo} type="file" accept="image/*" capture="environment" hidden onChange={(e) => fromPhoto(e.target.files?.[0])} />
    </div>
  );
}
