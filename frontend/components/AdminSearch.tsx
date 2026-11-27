"use client";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { api } from "@/lib/api";

/** Search everything from any admin page: customers, payments, tickets, Wi-Fi codes. Press / to focus. */
export default function AdminSearch() {
  const [q, setQ] = useState("");
  const [res, setRes] = useState<any[]>([]);
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLInputElement>(null);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.key === "/" && document.activeElement?.tagName !== "INPUT" && document.activeElement?.tagName !== "TEXTAREA") { e.preventDefault(); box.current?.focus(); } };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);
  useEffect(() => {
    if (q.trim().length < 2) { setRes([]); return; }
    const t = setTimeout(() => api(`staff/search/?q=${encodeURIComponent(q.trim())}`).then((r) => { setRes(r.results); setOpen(true); }).catch(() => {}), 250);
    return () => clearTimeout(t);
  }, [q]);
  return (
    <div className="admin-search no-print">
      <input ref={box} type="search" aria-label="Search customers, payments, tickets and Wi-Fi codes" placeholder="Search name, account, phone, M-Pesa code, ticket # or Wi-Fi code  ( / )"
             value={q} onChange={(e) => setQ(e.target.value)} onFocus={() => setOpen(true)} onBlur={() => setTimeout(() => setOpen(false), 150)} />
      {open && q.trim().length >= 2 && (
        <div className="admin-search-results" role="listbox">
          {res.length === 0 ? <div className="muted" style={{ padding: "0.6rem 0.8rem" }}>No matches</div> : res.map((r, i) => (
            <Link key={i} href={r.href} className="list-link" onClick={() => { setQ(""); setOpen(false); }}><span>{r.label}</span><small className="muted">{r.type}</small></Link>
          ))}
        </div>
      )}
    </div>
  );
}
