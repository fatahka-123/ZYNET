"use client";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { useMe } from "@/components/MeContext";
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
  const [msg, setMsg] = useState("");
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
  async function pause() {
    setMsg("");
    try { const r = await api("billing/pause/", { body: { days } }); setMsg(`Paused until ${dateTime(r.paused_until)}.`); reload(); } catch (e: any) { setMsg(e.message); }
  }
  async function resume() { try { await api("billing/resume/", { method: "POST" }); reload(); } catch (e: any) { setMsg(e.message); } }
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
        ) : (
          <div className="row">
            <span>Pause my plan for</span>
            <select value={days} onChange={(e) => setDays(Number(e.target.value))} style={{ width: "auto" }} aria-label="Days">{[3, 5, 7, 10, 14].map((d) => <option key={d} value={d}>{d} days</option>)}</select>
            <button className="btn ghost" onClick={pause}>Pause</button>
          </div>
        )}
        <small>Up to 14 days a year. Your remaining days are kept.</small>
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
