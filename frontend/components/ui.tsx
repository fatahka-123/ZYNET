"use client";
import { createPortal } from "react-dom";
import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";

/** Load data from the API with loading and error states. */
export function useApi<T = any>(path: string | null, deps: any[] = []) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(!!path);
  const load = useCallback(async () => {
    if (!path) return;
    setLoading(true);
    try {
      setData(await api<T>(path));
      setError(null);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [path, ...deps]);
  useEffect(() => {
    load();
  }, [load]);
  return { data, error, loading, reload: load, setData };
}

export function Spinner({ label = "Loading" }: { label?: string }) {
  return (
    <div className="row" role="status" style={{ padding: "1rem 0" }}>
      <span className="spinner" />
      <span className="muted">{label}…</span>
    </div>
  );
}

export function ErrorNote({ message }: { message: string | null }) {
  if (!message) return null;
  return <div className="alert bad" role="alert">{message}</div>;
}

export function StatusPill({ status }: { status?: string | null }) {
  const map: Record<string, [string, string]> = {
    active: ["ok", "Online"], ok: ["ok", "Good"], operational: ["ok", "All systems normal"], processed: ["ok", "Processed"],
    paid: ["ok", "Paid"], done: ["ok", "Done"], resolved: ["ok", "Resolved"], online: ["ok", "Online"],
    grace: ["warn", "Grace period"], warn: ["warn", "Check"], paused: ["warn", "Paused"], pending: ["warn", "Pending"],
    open: ["warn", "Open"], in_progress: ["warn", "In progress"], degraded: ["warn", "Some areas affected"], waiting: ["warn", "Waiting for you"],
    assigned: ["warn", "Assigned"], en_route: ["warn", "On the way"], new: ["warn", "New"], monitoring: ["warn", "Monitoring"], field_visit: ["warn", "Visit booked"],
    expired: ["bad", "Expired"], fail: ["bad", "Problem"], suspended: ["bad", "Suspended"], unmatched: ["bad", "Unmatched"],
    failed: ["bad", "Failed"], offline: ["bad", "Offline"],
  };
  const [tone, label] = map[status || ""] || ["", status || "—"];
  return <span className={`pill ${tone}`}>{label}</span>;
}

export function Sheet({ open, onClose, title, children }: { open: boolean; onClose: () => void; title: string; children: React.ReactNode }) {
  useEffect(() => {
    if (!open) return;
    const esc = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", esc);
    return () => window.removeEventListener("keydown", esc);
  }, [open, onClose]);
  if (!open || typeof document === "undefined") return null;
  // Rendered at the end of <body>: inside a sticky, blurred header a "fixed" panel would be trapped and pushed off-screen.
  return createPortal(
    <div className="sheet-backdrop" onClick={onClose}>
      <div className="sheet" role="dialog" aria-modal="true" aria-label={title} onClick={(e) => e.stopPropagation()}>
        <div className="row between" style={{ marginBottom: "1rem" }}>
          <h2 style={{ margin: 0 }}>{title}</h2>
          <button className="btn ghost small" onClick={onClose}>Close</button>
        </div>
        {children}
      </div>
    </div>,
    document.body,
  );
}

export function Field(props: React.InputHTMLAttributes<HTMLInputElement> & { label: string; hint?: string }) {
  const { label, hint, ...rest } = props;
  return (
    <label className="field">
      <span>{label}</span>
      <input {...rest} />
      {hint && <small>{hint}</small>}
    </label>
  );
}
