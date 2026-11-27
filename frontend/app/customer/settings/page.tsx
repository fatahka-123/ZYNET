"use client";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { useMe } from "@/components/MeContext";
import PasswordReset from "@/components/PasswordReset";
import { Spinner } from "@/components/ui";
import { api, session } from "@/lib/api";
import { dateTime } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import { THEMES, applyTheme } from "@/lib/theme";

export default function Settings() {
  const { me, reload } = useMe();
  const { lang, setLang, t } = useI18n();
  const router = useRouter();
  const [days, setDays] = useState(7);
  const [start, setStart] = useState(new Date().toISOString().slice(0, 10));
  const [reason, setReason] = useState("");
  const [pauseReq, setPauseReq] = useState<any>(null);
  const [msg, setMsg] = useState("");
  const [profile, setProfile] = useState<{ full_name: string; email: string } | null>(null);
  const [profileMsg, setProfileMsg] = useState("");
  useEffect(() => { if (me && !profile) setProfile({ full_name: me.full_name, email: me.email || "" }); }, [me, profile]);
  useEffect(() => { api("billing/pause/").then((r) => setPauseReq(r.request)).catch(() => {}); }, [me?.subscription?.status]);
  if (!me) return <Spinner />;

  const patch = async (body: any) => { await api("me/", { method: "PATCH", body }); await reload(); };
  const channels = me.reminder_channels || ["sms"];
  const toggleChannel = (c: string) => patch({ reminder_channels: channels.includes(c) ? channels.filter((x) => x !== c) : [...channels, c] });

  async function enablePush() {
    setMsg("");
    try {
      const key = process.env.NEXT_PUBLIC_VAPID_PUBLIC_KEY;
      if (!("serviceWorker" in navigator) || !("PushManager" in window) || !key) { setMsg("Push notifications aren't available on this device yet. SMS still works."); return; }
      const reg = await navigator.serviceWorker.ready;
      const sub = await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: key });
      await api("push/subscribe/", { body: { subscription: sub.toJSON() } });
      setMsg("Push notifications are on."); reload();
    } catch { setMsg("Notifications were blocked. You can allow them in your browser settings."); }
  }
  async function requestPause(e: React.FormEvent) {
    e.preventDefault(); setMsg("");
    try { const r = await api("billing/pause/", { body: { days, start_date: start, reason } }); setPauseReq(r.request); setMsg("Request sent. You'll get an SMS once it's approved."); }
    catch (e: any) { setMsg(e.message); }
  }
  async function resume() { try { await api("billing/resume/", { method: "POST" }); reload(); } catch (e: any) { setMsg(e.message); } }
  async function saveProfile(e: React.FormEvent) {
    e.preventDefault(); setProfileMsg("");
    try { await api("me/", { method: "PATCH", body: profile }); await reload(); setProfileMsg("Saved."); }
    catch (e: any) { setProfileMsg(e.message); }
  }
  async function exportData() {
    const data = await api("privacy/export/");
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }));
    a.download = `zynet-my-data-${me!.account_number}.json`; a.click();
  }
  async function requestDelete() {
    if (!window.confirm("Request deletion of your Zynet account and personal data? Your internet will stop.")) return;
    const r = await api("privacy/delete/", { method: "POST" }); setMsg(r.detail);
  }

  return (
    <div className="stack" style={{ ["--gap" as any]: "1.25rem" }}>
      <h1 style={{ fontSize: "1.8rem" }}>{t("settings")}</h1>

      <section className="panel stack">
        <h3>Your details</h3>
        {profile && (
          <form className="stack" onSubmit={saveProfile}>
            <label className="field"><span>Full name</span><input required maxLength={120} value={profile.full_name} onChange={(e) => setProfile({ ...profile, full_name: e.target.value })} /></label>
            <label className="field"><span>Email (for receipts and password resets)</span><input type="email" value={profile.email} onChange={(e) => setProfile({ ...profile, email: e.target.value })} placeholder="you@example.com" /></label>
            <p className="muted" style={{ margin: 0 }}>Phone: {me.phone}. Account number: {me.account_number}. To change your phone number, contact support.</p>
            <div className="row"><button className="btn ghost">Save details</button>{profileMsg && <span className="muted" aria-live="polite">{profileMsg}</span>}</div>
          </form>
        )}
      </section>

      <section className="panel stack">
        <h3>Password</h3>
        <p className="muted" style={{ margin: 0 }}>We'll send a code to confirm it's you. Choose SMS or email.</p>
        <PasswordReset identifier={me.phone} compact />
      </section>

      <section className="panel stack">
        <h3>Colour theme</h3>
        <div className="grid" style={{ ["--min" as any]: "140px", gap: "0.6rem" }} role="radiogroup" aria-label="Colour theme">
          {THEMES.map((th) => (
            <button key={th.id} role="radio" aria-checked={me.theme === th.id} className="panel"
              style={{ textAlign: "left", cursor: "pointer", borderWidth: 2, borderColor: me.theme === th.id ? "var(--accent)" : "var(--line)", font: "inherit", color: "inherit" }}
              onClick={() => { applyTheme(th.id); patch({ theme: th.id }); }}>
              <span className="row" style={{ gap: 4 }}>{th.swatch.map((c) => <span key={c} style={{ width: 22, height: 22, borderRadius: 6, background: c, border: "1px solid var(--line)" }} />)}</span>
              <strong style={{ display: "block", marginTop: 6 }}>{th.name}</strong><small>{th.note}</small>
            </button>
          ))}
        </div>
      </section>

      <section className="panel stack">
        <h3>Language</h3>
        <div className="row">
          {(["en", "sw"] as const).map((l) => (
            <button key={l} className={`btn small ${lang === l ? "" : "ghost"}`} onClick={() => { setLang(l); patch({ language: l }); }}>{l === "en" ? "English" : "Kiswahili"}</button>
          ))}
        </div>
      </section>

      <section className="panel stack">
        <h3>Reminders and alerts</h3>
        <p className="muted">We remind you 2 days before renewal and on the day. Pick where.</p>
        {[["sms", "SMS"], ["whatsapp", "WhatsApp"], ["push", "App notifications"], ["email", "Email"]].map(([c, l]) => (
          <label key={c} className="check"><input type="checkbox" checked={channels.includes(c)} onChange={() => (c === "push" && !channels.includes("push") ? enablePush() : toggleChannel(c))} /><span>{l}</span></label>
        ))}
        <label className="check"><input type="checkbox" checked={me.auto_renew} onChange={() => patch({ auto_renew: !me.auto_renew })} />
          <span>Auto-renew from my wallet when there's enough balance</span></label>
      </section>

      <section className="panel stack">
        <h3>Travelling?</h3>
        {me.subscription?.status === "paused" ? (
          <><p>Your plan is paused until {dateTime(me.subscription.paused_until)}.</p><button className="btn" onClick={resume}>Resume now</button></>
        ) : pauseReq && (pauseReq.status === "pending" || pauseReq.status === "approved") ? (
          <div className="alert">
            Pause for {pauseReq.days} days from {new Date(pauseReq.start_date).toLocaleDateString("en-KE", { day: "numeric", month: "short" })}: <strong>{pauseReq.status_label}</strong>.
            {pauseReq.status === "pending" && " Our team reviews requests quickly; you'll get an SMS."}
          </div>
        ) : (
          <form className="stack" onSubmit={requestPause}>
            {pauseReq?.status === "rejected" && <div className="alert bad">Your last request wasn't approved{pauseReq.staff_note ? `: ${pauseReq.staff_note}` : "."}</div>}
            <p className="muted" style={{ margin: 0 }}>Ask to pause your plan while you're away. Your remaining days are kept. Pauses are approved by our team.</p>
            <div className="row">
              <label className="field" style={{ flex: 1 }}><span>From</span><input type="date" required min={new Date().toISOString().slice(0, 10)} value={start} onChange={(e) => setStart(e.target.value)} /></label>
              <label className="field" style={{ flex: 1 }}><span>For</span>
                <select value={days} onChange={(e) => setDays(Number(e.target.value))}>{[3, 5, 7, 10, 14].map((d) => <option key={d} value={d}>{d} days</option>)}</select></label>
            </div>
            <label className="field"><span>Reason (optional)</span><input value={reason} maxLength={255} onChange={(e) => setReason(e.target.value)} placeholder="e.g. Travelling upcountry" /></label>
            <button className="btn ghost">Request pause</button>
          </form>
        )}
        <small>Up to 14 days a year.</small>
      </section>

      <section className="panel stack">
        <h3>Privacy</h3>
        <label className="check"><input type="checkbox" checked={me.diagnostics_consent} onChange={() => patch({ diagnostics_consent: !me.diagnostics_consent })} />
          <span>Allow connection diagnostics to improve my service</span></label>
        <label className="check"><input type="checkbox" checked={me.marketing_consent} onChange={() => patch({ marketing_consent: !me.marketing_consent })} />
          <span>Send me offers and news</span></label>
        <div className="row"><button className="btn ghost small" onClick={exportData}>Download my data</button><button className="btn danger small" onClick={requestDelete}>Delete my account</button></div>
      </section>

      {msg && <div className="alert" aria-live="polite">{msg}</div>}
      <button className="btn ghost" onClick={() => { session.clear(); router.push("/"); }}>{t("signout")}</button>
    </div>
  );
}
