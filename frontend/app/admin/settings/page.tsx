"use client";
import { useEffect, useState } from "react";
import StaffSettings from "@/components/StaffSettings";
import { Spinner, useApi } from "@/components/ui";
import { api, session } from "@/lib/api";

const fields: { key: string; label: string; type?: string; hint?: string }[] = [
  { key: "brand_name", label: "Business name" },
  { key: "tagline", label: "Tagline" },
  { key: "support_phone", label: "Support phone" },
  { key: "support_email", label: "Support email", type: "email" },
  { key: "support_whatsapp", label: "Support WhatsApp number" },
  { key: "paybill_number", label: "Paybill number shown to customers" },
  { key: "reminder_days_before", label: "Renewal reminder (days before)", type: "number" },
  { key: "grace_hours", label: "Grace period after expiry (hours)", type: "number" },
  { key: "quiet_hours_start", label: "No messages after (hour, 0 to 23)", type: "number" },
  { key: "quiet_hours_end", label: "No messages before (hour, 0 to 23)", type: "number" },
  { key: "referral_reward", label: "Referral reward to inviter (KSh)", type: "number" },
  { key: "welcome_reward", label: "Welcome credit for new friend (KSh)", type: "number" },
  { key: "max_pause_days", label: "Maximum pause days per year", type: "number" },
  { key: "outage_credit_minutes", label: "Credit outages longer than (minutes)", type: "number" },
  { key: "low_data_percent", label: "Hotspot low-data warning at (% used)", type: "number", hint: "Between 50 and 99" },
  { key: "hotspot_message", label: "Zynet Wi-Fi page message" },
  { key: "loyalty_every", label: "Free hotspot package after every N purchases (0 = off)", type: "number" },
  { key: "happy_hour_discount", label: "Happy-hour discount on hotspot packages (%, 0 = off)", type: "number" },
  { key: "happy_hour_start", label: "Happy hour starts (hour, 0 to 23)", type: "number" },
  { key: "happy_hour_end", label: "Happy hour ends (hour, 0 to 23)", type: "number" },
  { key: "alert_phones", label: "Send alerts by SMS to (comma-separated; blank = all admins)" },
  { key: "alert_emails", label: "Send alerts by email to (comma-separated; blank = all admins)" },
  { key: "alert_min_severity", label: "Send alerts that are at least (warning or critical)" },
  { key: "offline_alert_minutes", label: "Customer router offline: text the customer and alert staff after (minutes)", type: "number" },
  { key: "offline_job_minutes", label: "Customer router offline: open a repair job after (minutes, 0 = never)", type: "number" },
  { key: "weak_signal_dbm", label: "Weak signal at or below (dBm, e.g. -75)", type: "number" },
  { key: "unstable_reconnects", label: "\"Keeps dropping\" after this many reconnections in an hour", type: "number" },
];

export default function AdminSettings() {
  const { data, loading } = useApi<any>("staff/settings/");
  const [f, setF] = useState<any>(null);
  const [msg, setMsg] = useState<{ tone: string; text: string } | null>(null);
  const canEdit = ["admin", "owner"].includes(session.role() || "");
  useEffect(() => { if (data) setF(data); }, [data]);

  async function save(e: React.FormEvent) {
    e.preventDefault(); setMsg(null);
    try { setF(await api("staff/settings/", { method: "PUT", body: f })); setMsg({ tone: "ok", text: "Settings saved. They apply straight away." }); }
    catch (e: any) { setMsg({ tone: "bad", text: e.message }); }
  }

  return (
    <div className="stack" style={{ ["--gap" as any]: "1.5rem" }}>
      <h1 style={{ fontSize: "1.9rem" }}>Settings</h1>
      <section className="stack">
        <h2>Business</h2>
        <p className="muted">These change how Zynet behaves for every customer, with no code changes.{!canEdit && " Only admins can edit them."}</p>
        {loading || !f ? <Spinner /> : (
          <form className="panel grid" style={{ ["--min" as any]: "260px" }} onSubmit={save}>
            {fields.map((x) => (
              <label key={x.key} className="field" style={x.key === "hotspot_message" ? { gridColumn: "1 / -1" } : undefined}><span>{x.label}</span>
                <input type={x.type || "text"} disabled={!canEdit} value={f[x.key] ?? ""} onChange={(e) => setF({ ...f, [x.key]: e.target.value })} />
                {x.hint && <small>{x.hint}</small>}</label>
            ))}
            {canEdit && <div className="row" style={{ gridColumn: "1 / -1" }}><button className="btn">Save settings</button></div>}
          </form>
        )}
        {msg && <div className={`alert ${msg.tone}`}>{msg.text}</div>}
      </section>
      <StaffSettings />
    </div>
  );
}
