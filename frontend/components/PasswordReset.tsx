"use client";
import { useState } from "react";
import { api, session } from "@/lib/api";

/**
 * Reset or change a password with a code sent by SMS or email (the person chooses).
 * A confirmation is sent on the same channel after the change, and other devices are signed out.
 */
export default function PasswordReset({ identifier: fixedIdentifier, onDone, compact = false }:
  { identifier?: string; onDone?: (r: { token: string; role: string }) => void; compact?: boolean }) {
  const [identifier, setIdentifier] = useState(fixedIdentifier || "");
  const [channel, setChannel] = useState<"sms" | "email">("sms");
  const [sent, setSent] = useState(false);
  const [code, setCode] = useState("");
  const [password, setPassword] = useState("");
  const [msg, setMsg] = useState<{ tone: string; text: string } | null>(null);
  const [busy, setBusy] = useState(false);

  async function send(e?: React.FormEvent) {
    e?.preventDefault(); setBusy(true); setMsg(null);
    try {
      const r = await api("auth/reset/request/", { body: { identifier, channel } });
      setSent(true); setMsg({ tone: "", text: r.detail });
    } catch (e: any) { setMsg({ tone: "bad", text: e.message }); } finally { setBusy(false); }
  }
  async function confirm(e: React.FormEvent) {
    e.preventDefault(); setBusy(true); setMsg(null);
    try {
      const r = await api("auth/reset/confirm/", { body: { identifier, code, new_password: password } });
      session.set(r.token, r.role);
      setMsg({ tone: "ok", text: `Password changed. We've sent a confirmation by ${channel === "sms" ? "SMS" : "email"}.` });
      setSent(false); setCode(""); setPassword("");
      onDone?.(r);
    } catch (e: any) { setMsg({ tone: "bad", text: e.message }); } finally { setBusy(false); }
  }

  return (
    <div className="stack">
      {!sent ? (
        <form className="stack" onSubmit={send}>
          {!fixedIdentifier && (
            <label className="field"><span>Phone number or email</span>
              <input required value={identifier} onChange={(e) => setIdentifier(e.target.value)} autoComplete="username" /></label>
          )}
          <fieldset className="stack" style={{ border: 0, padding: 0, margin: 0, ["--gap" as any]: "0.5rem" }}>
            <legend style={{ fontWeight: 600, fontSize: "0.92rem", marginBottom: "0.35rem" }}>Send my code by</legend>
            <div className="row">
              <label className={`choice ${channel === "sms" ? "on" : ""}`}><input type="radio" name="channel" checked={channel === "sms"} onChange={() => setChannel("sms")} /> SMS</label>
              <label className={`choice ${channel === "email" ? "on" : ""}`}><input type="radio" name="channel" checked={channel === "email"} onChange={() => setChannel("email")} /> Email</label>
            </div>
            {channel === "email" && <small>We'll use the email on your account. No email yet? Choose SMS, or add one in Settings first.</small>}
          </fieldset>
          <button className={`btn ${compact ? "ghost" : ""}`} disabled={busy || !identifier}>{busy ? "Sending…" : "Send code"}</button>
        </form>
      ) : (
        <form className="stack" onSubmit={confirm}>
          <label className="field"><span>6-digit code</span>
            <input required inputMode="numeric" maxLength={6} autoComplete="one-time-code" value={code} onChange={(e) => setCode(e.target.value)} /></label>
          <label className="field"><span>New password</span>
            <input required type="password" minLength={10} autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} />
            <small>At least 10 characters. Avoid your name or phone number.</small></label>
          <div className="row">
            <button className="btn" disabled={busy}>{busy ? "Saving…" : "Change password"}</button>
            <button type="button" className="btn ghost" onClick={() => send()}>Send a new code</button>
          </div>
        </form>
      )}
      {msg && <div className={`alert ${msg.tone}`} aria-live="polite">{msg.text}</div>}
    </div>
  );
}
