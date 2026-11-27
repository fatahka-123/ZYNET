"use client";
import { useState } from "react";
import { api } from "@/lib/api";
import Link from "next/link";

export default function Signup() {
  const [f, setF] = useState({ full_name: "", phone: "", address: "" });
  const [done, setDone] = useState<string>("");
  const [err, setErr] = useState("");
  async function submit(e: React.FormEvent) {
    e.preventDefault(); setErr("");
    try { const r = await api("agent/register/", { body: f }); setDone(r.account_number); setF({ full_name: "", phone: "", address: "" }); }
    catch (e: any) { setErr(e.message); }
  }
  return (
    <div className="stack" style={{ maxWidth: 520 }}>
      <h1 style={{ fontSize: "1.9rem" }}>Sign up a customer</h1>
      <p className="muted">For home internet. We'll text them their account number and a link to set their password. Zynet books the installation.</p>
      {done && <div className="alert ok">Registered. Account number <strong>{done}</strong> was sent to them by SMS. They'll appear in <Link href="/agent/customers">My customers</Link>.</div>}
      <form className="panel stack" onSubmit={submit}>
        <label className="field"><span>Full name</span><input required value={f.full_name} onChange={(e) => setF({ ...f, full_name: e.target.value })} /></label>
        <label className="field"><span>Phone (M-Pesa)</span><input required inputMode="tel" value={f.phone} onChange={(e) => setF({ ...f, phone: e.target.value })} /></label>
        <label className="field"><span>Home address or landmark</span><input value={f.address} onChange={(e) => setF({ ...f, address: e.target.value })} /></label>
        {err && <div className="alert bad">{err}</div>}
        <button className="btn accent block">Sign them up</button>
      </form>
    </div>
  );
}
