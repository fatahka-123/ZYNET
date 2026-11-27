"use client";
import { useEffect, useState } from "react";
import QRCode from "qrcode";

/** QR code drawn on this device (nothing is sent anywhere). */
export default function QR({ value, size = 180, label }: { value: string; size?: number; label: string }) {
  const [svg, setSvg] = useState("");
  useEffect(() => {
    QRCode.toString(value, { type: "svg", margin: 1, errorCorrectionLevel: "M", color: { dark: "#070c18", light: "#ffffff" } })
      .then(setSvg).catch(() => setSvg(""));
  }, [value]);
  return <div role="img" aria-label={label} style={{ width: size, height: size, background: "#fff", borderRadius: 8 }}
    dangerouslySetInnerHTML={{ __html: svg }} />;
}
