"use client";
import { useState } from "react";
import { useRouter } from "next/navigation";
import { api, session } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

const home: Record<string, string> = { customer: "/app", technician: "/tech", agent: "/agent" };

export default function Login() {
  const router = useRouter();
  const { t } = useI18n();
  const [mode, setMode] = useState<"password" | "code">("password");
  const [phone, setPhone] = useState("");
  const [password, setPassword] = useState("");
  const [code, setCode] = useState("");
  const [sent, setSent] = useState(false);
  const [newPassword, setNewPassword] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  const go = (r: any) => { session.set(r.token, r.role); router.push(home[r.role] || "/admin"); };

  async function withPassword(e: React.FormEvent) {
    e.preventDefault(); setBusy(true); setErr("");
    try { go(await api("auth/login/", { body: { phone, password } })); } catch (e: any) { setErr(e.message); } finally { setBusy(false); }
  }
  async function sendCode() {
    setBusy(true); setErr("");
    try { await api("auth/otp/request/", { body: { phone } }); setSent(true); } catch (e: any) { setErr(e.message); } finally { setBusy(false); }
  }
  async function withCode(e: React.FormEvent) {
    e.preventDefault(); setBusy(true); setErr("");
    try { go(await api("auth/otp/verify/", { body: { phone, code, new_password: newPassword || undefined } })); } catch (e: any) { setErr(e.message); } finally { setBusy(false); }
  }

  return (
    <section className="section narrow stack">
      <h1>{t("signin")}</h1>
      <div className="row" role="tablist">
        <button role="tab" aria-selected={mode === "password"} className={`btn small ${mode === "password" ? "" : "ghost"}`} onClick={() => setMode("password")}>Password</button>
        <button role="tab" aria-selected={mode === "code"} className={`btn small ${mode === "code" ? "" : "ghost"}`} onClick={() => setMode("code")}>SMS code</button>
      </div>
      {mode === "password" ? (
        <form className="stack" onSubmit={withPassword}>
          <label className="field"><span>Phone number (staff: username)</span><input required value={phone} onChange={(e) => setPhone(e.target.value)} autoComplete="username" /></label>
          <label className="field"><span>{t("password")}</span><input required type="password" value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="current-password" /></label>
          {err && <div className="alert bad" role="alert">{err}</div>}
          <button className="btn block" disabled={busy}>{t("signin")}</button>
          <small><a href="/forgot">Forgot your password?</a> Reset it by SMS or email. An agent registered you? Use an SMS code.</small>
        </form>
      ) : (
        <form className="stack" onSubmit={withCode}>
          <label className="field"><span>{t("phone")}</span><input required inputMode="tel" value={phone} onChange={(e) => setPhone(e.target.value)} /></label>
          {!sent ? (
            <button type="button" className="btn block" onClick={sendCode} disabled={busy || !phone}>Send me a code</button>
          ) : (<>
            <label className="field"><span>6-digit code</span><input required inputMode="numeric" maxLength={6} value={code} onChange={(e) => setCode(e.target.value)} autoComplete="one-time-code" /></label>
            <label className="field"><span>New password (optional)</span><input type="password" minLength={10} value={newPassword} onChange={(e) => setNewPassword(e.target.value)} autoComplete="new-password" /></label>
            <button className="btn block" disabled={busy}>{t("signin")}</button>
          </>)}
          {err && <div className="alert bad" role="alert">{err}</div>}
        </form>
      )}
    </section>
  );
}
