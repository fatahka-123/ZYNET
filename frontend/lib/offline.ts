"use client";
/**
 * Field mode for technicians with patchy signal:
 * - cachedGet keeps the last good copy of a page's data, so jobs still show offline.
 * - queue holds status/notes updates made offline and sends them when the signal is back.
 */
import { useEffect, useState } from "react";
import { api } from "./api";

const CACHE = "zynet.cache.";
const QUEUE = "zynet.queue";

export async function cachedGet<T = any>(path: string): Promise<{ data: T; stale: boolean }> {
  try {
    const data = await api<T>(path);
    try { localStorage.setItem(CACHE + path, JSON.stringify(data)); } catch {}
    return { data, stale: false };
  } catch (e) {
    const saved = typeof window !== "undefined" ? localStorage.getItem(CACHE + path) : null;
    if (saved && !navigator.onLine) return { data: JSON.parse(saved), stale: true };
    throw e;
  }
}

type Item = { path: string; method: string; body: any; at: number };
const read = (): Item[] => { try { return JSON.parse(localStorage.getItem(QUEUE) || "[]"); } catch { return []; } };
const write = (q: Item[]) => { try { localStorage.setItem(QUEUE, JSON.stringify(q)); } catch {} };

export const pending = () => read().length;

/** Send now if online; otherwise keep it and send later. Returns true if it was sent straight away. */
export async function sendOrQueue(path: string, method: string, body: any): Promise<boolean> {
  if (navigator.onLine) {
    try { await api(path, { method, body }); return true; } catch (e: any) { if (e?.status) throw e; }
  }
  write([...read(), { path, method, body, at: Date.now() }]);
  return false;
}

export async function flush(): Promise<number> {
  let sent = 0;
  for (const item of read()) {
    try { await api(item.path, { method: item.method, body: item.body }); sent++; write(read().slice(1)); }
    catch (e: any) { if (e?.status) { write(read().slice(1)); continue; } break; }
  }
  return sent;
}

export function useOnline(onBack?: () => void) {
  const [online, setOnline] = useState(true);
  useEffect(() => {
    setOnline(navigator.onLine);
    const up = async () => { setOnline(true); await flush(); onBack?.(); };
    const down = () => setOnline(false);
    window.addEventListener("online", up); window.addEventListener("offline", down);
    if (navigator.onLine) flush();
    return () => { window.removeEventListener("online", up); window.removeEventListener("offline", down); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  return online;
}
