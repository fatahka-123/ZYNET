"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { THEMES, applyTheme } from "@/lib/theme";
import PasswordReset from "./PasswordReset";
import { Spinner, useApi } from "./ui";

/** "My account" for staff, technicians and agents: details, password (SMS or email), theme. */
export default function StaffSettings() {
  const me = useApi<any>("staff/me/");
  const [f, setF] = useState<{ name: string; email: string } | null>(null);
  const [msg, setMsg] = useState("");
  const [theme, setTheme] = useState("auto");
  useEffect(() => { if (me.data && !f) setF({ name: me.data.name || "", email: me.data.email || "" }); }, [me.data, f]);
  useEffect(() => { try { setTheme(localStorage.getItem("zynet.theme") || "auto"); } catch {} }, []);
  if (me.loading || !me.data || !f) return <Spinner />;

  async function save(e: React.FormEvent) {
    e.preventDefault(); setMsg("");
    try { await api("staff/me/", { method: "PATCH", body: f }); setMsg("Saved."); me.reload(); } catch (e: any) { setMsg(e.message); }
  }
  return (
    <div className="stack" style={{ ["--gap" as any]: "1.25rem", maxWidth: 640 }}>
      <section className="panel stack">
        <h3>My account</h3>
        <p className="muted" style={{ margin: 0 }}>Signed in as {me.data.username} ({me.data.role}).</p>
        <form className="stack" onSubmit={save}>
          <label className="field"><span>Name</span><input value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></label>
          <label className="field"><span>Email (for password resets)</span><input type="email" value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} /></label>
          <div className="row"><button className="btn ghost">Save</button>{msg && <span className="muted">{msg}</span>}</div>
        </form>
      </section>
      <section className="panel stack">
        <h3>Password</h3>
        <p className="muted" style={{ margin: 0 }}>We'll send a code to confirm it's you, by SMS or email.</p>
        <PasswordReset identifier={me.data.username} compact />
      </section>
      <section className="panel stack">
        <h3>Colour theme</h3>
        <div className="row">
          {THEMES.map((t) => (
            <button key={t.id} className={`choice ${theme === t.id ? "on" : ""}`} aria-pressed={theme === t.id} onClick={() => { applyTheme(t.id); setTheme(t.id); }}>
              <span style={{ width: 14, height: 14, borderRadius: 4, background: t.swatch[1], border: "1px solid var(--line)" }} />{t.name}
            </button>
          ))}
        </div>
      </section>
    </div>
  );
}
