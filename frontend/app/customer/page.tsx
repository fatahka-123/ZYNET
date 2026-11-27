"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { useMe } from "@/components/MeContext";
import PaySheet from "@/components/PaySheet";
import { Spinner } from "@/components/ui";
import { api } from "@/lib/api";
import { dateTime, ksh, statusLabel, timeLeft } from "@/lib/format";
import { useI18n } from "@/lib/i18n";

function Ring({ fraction }: { fraction: number }) {
  const r = 56, c = 2 * Math.PI * r;
  return (
    <svg className="ring" viewBox="0 0 132 132" aria-hidden="true">
      <circle className="track" cx="66" cy="66" r={r} />
      <circle className="fill" cx="66" cy="66" r={r} strokeDasharray={c} strokeDashoffset={c * (1 - fraction)} />
    </svg>
  );
}

export default function Home() {
  const { me, reload } = useMe();
  const { t } = useI18n();
  const [payOpen, setPayOpen] = useState(false);
  const [loan, setLoan] = useState<any>(null);
  const [notice, setNotice] = useState("");
  useEffect(() => { api("billing/borrow/").then(setLoan).catch(() => {}); }, [me?.subscription?.status]);
  if (!me) return <Spinner />;
  const sub = me.subscription;
  const left = timeLeft(sub?.expires_at);
  const online = sub && (sub.status === "active" || sub.status === "grace");

  async function borrow() {
    try { const r = await api("billing/borrow/", { method: "POST" }); setNotice(`You're online for ${r.hours} more hours. ${ksh(r.amount)} comes off your next payment.`); reload(); }
    catch (e: any) { setNotice(e.message); }
  }

  return (
    <div className="stack" style={{ ["--gap" as any]: "1.1rem" }}>
      <p style={{ margin: "0.25rem 0 0" }}>Habari, <strong>{me.full_name.split(" ")[0]}</strong></p>
      <section className="hero-panel stack" aria-label="Your connection">
        <div className="row between" style={{ alignItems: "flex-start" }}>
          <div className="stack" style={{ ["--gap" as any]: "0.3rem" }}>
            <span className="display" style={{ fontSize: "1.35rem", fontWeight: 600 }}>{online ? t("online") : t("offline")}</span>
            <small>{sub ? `${sub.plan_name}, ${sub.download_mbps} Mbps` : "No plan yet"}</small>
            <small>{sub?.status ? statusLabel[sub.status] : ""}{sub?.expires_at && sub.status !== "paused" ? `, ${t("until")} ${dateTime(sub.expires_at)}` : ""}</small>
            {sub?.paused_until && <small>Paused until {dateTime(sub.paused_until)}</small>}
          </div>
          <div style={{ position: "relative", width: 132, height: 132 }}>
            <Ring fraction={left.fraction} />
            <div style={{ position: "absolute", inset: 0, display: "grid", placeItems: "center", textAlign: "center" }}>
              <div><div className="stat">{left.days}</div><small>days left</small></div>
            </div>
          </div>
        </div>
        <div className="row">
          <button className="btn accent" onClick={() => setPayOpen(true)}>{t("renew")}</button>
          <Link className="btn ghost" href="/customer/plans">{t("upgrade")}</Link>
        </div>
      </section>

      {notice && <div className="alert" aria-live="polite">{notice}</div>}
      {loan?.eligible && !online && (
        <div className="panel row between">
          <span>Short on cash? Get 24 hours now, pay {ksh(loan.amount)} with your next payment.</span>
          <button className="btn small" onClick={borrow}>{t("borrow")}</button>
        </div>
      )}

      <div className="grid" style={{ ["--min" as any]: "150px" }}>
        <div className="panel"><small>{t("wallet")}</small><div className="stat">{ksh(me.wallet_balance)}</div></div>
        <div className="panel"><small>Account number</small><div className="stat" style={{ fontSize: "1.4rem" }}>{me.account_number}</div><small>Paybill {me.how_to_pay.paybill}</small></div>
      </div>

      <div className="panel" style={{ padding: 0 }}>
        <Link className="list-link" href="/customer/doctor"><span>{t("doctor")}</span><span aria-hidden>›</span></Link>
        <Link className="list-link" href="/customer/chat"><span>{t("chat")}</span><span aria-hidden>›</span></Link>
        <Link className="list-link" href="/customer/usage"><span>{t("usage")}</span><span aria-hidden>›</span></Link>
        <Link className="list-link" href="/customer/rewards"><span>Invite friends, earn KSh 200</span><span aria-hidden>›</span></Link>
      </div>
      {sub?.pppoe_username && (
        <details className="panel">
          <summary>Router login details (PPPoE)</summary>
          <p style={{ marginTop: "0.75rem" }}>Username: <strong>{sub.pppoe_username}</strong>. Your technician sets this up; you only need it if you change your router. Ask support for the password.</p>
        </details>
      )}
      <PaySheet open={payOpen} onClose={() => setPayOpen(false)} onDone={reload} purpose="subscription" defaultPhone={me.phone}
        plan={sub ? { code: sub.scheduled_plan || sub.plan, name: sub.plan_name, price: sub.price } : null} />
    </div>
  );
}
