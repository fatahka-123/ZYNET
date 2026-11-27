"use client";
import { useEffect, useRef, useState } from "react";
import { api } from "@/lib/api";
import { ksh } from "@/lib/format";
import { dataText, validity } from "./hotspotFormat";
import { useApi, Spinner } from "./ui";

/**
 * Buy a Zynet Wi-Fi package with M-Pesa. Each purchase creates a unique, one-time code that
 * locks to the device that first uses it, so it can't be shared. In the captive portal the
 * device is logged in automatically after payment.
 */
export default function HotspotBuy({ mac = "", loginUrl = "", dst = "", defaultPhone = "", onBought }:
  { mac?: string; loginUrl?: string; dst?: string; defaultPhone?: string; onBought?: () => void }) {
  const { data: plans, loading } = useApi<any[]>("plans/?hotspot=1");
  const [plan, setPlan] = useState<string>("");
  const [phone, setPhone] = useState(defaultPhone);
  const [stage, setStage] = useState<"pick" | "wait" | "done" | "failed">("pick");
  const [code, setCode] = useState("");
  const [err, setErr] = useState("");
  const timer = useRef<ReturnType<typeof setInterval> | null>(null);
  const loginForm = useRef<HTMLFormElement>(null);
  useEffect(() => () => { if (timer.current) clearInterval(timer.current); }, []);
  useEffect(() => { if (plans && plans[0] && !plan) setPlan(plans[Math.min(2, plans.length - 1)].code); }, [plans, plan]);
  useEffect(() => { if (!phone) { try { setPhone(localStorage.getItem("zynet.wifi.phone") || ""); } catch {} } }, [phone]);

  async function buy(e: React.FormEvent) {
    e.preventDefault(); setErr("");
    try {
      try { localStorage.setItem("zynet.wifi.phone", phone); } catch {}
      const r = await api("hotspot/buy/", { body: { phone, plan, mac } });
      setStage("wait");
      let n = 0;
      timer.current = setInterval(async () => {
        n++;
        const s = await api(`hotspot/status/${r.reference}/`).catch(() => null);
        if (s?.status === "paid") {
          clearInterval(timer.current!);
          setCode(s.code || ""); setStage("done"); onBought?.();
          if (loginUrl && s.code) setTimeout(() => loginForm.current?.submit(), 700);
        } else if (s?.status === "failed" || n > 40) { clearInterval(timer.current!); setStage("failed"); }
      }, 3000);
    } catch (e: any) { setErr(e.message); }
  }

  if (loading) return <Spinner label="Loading packages" />;
  const chosen = (plans || []).find((p) => p.code === plan);
  return (
    <div className="stack">
      {stage === "pick" && (
        <form className="stack" onSubmit={buy}>
          <fieldset className="pkg-grid" style={{ border: 0, padding: 0, margin: 0 }}>
            <legend className="visually-hidden">Choose a package</legend>
            {(plans || []).map((p) => (
              <label key={p.code} className={`pkg ${plan === p.code ? "on" : ""}`}>
                <input type="radio" name="plan" value={p.code} checked={plan === p.code} onChange={() => setPlan(p.code)} className="visually-hidden" />
                <span className="pkg-price">{ksh(p.price)}</span>
                <span className="pkg-data">{dataText(p.data_cap_mb)}</span>
                <span className="pkg-meta">{p.download_mbps} Mbps, {validity(p.hours)}</span>
              </label>
            ))}
          </fieldset>
          <label className="field"><span>M-Pesa number</span><input required inputMode="tel" autoComplete="tel" value={phone} onChange={(e) => setPhone(e.target.value)} placeholder="07XX XXX XXX" /></label>
          {err && <div className="alert bad" role="alert">{err}</div>}
          <button className="btn accent block">{chosen ? `Pay ${ksh(chosen.price)} with M-Pesa` : "Pay with M-Pesa"}</button>
          <small>Your code works on this device only and can't be shared. We'll text you when your data is almost finished.</small>
        </form>
      )}
      {stage === "wait" && <div className="row" aria-live="polite"><span className="spinner" /><span>Enter your M-Pesa PIN on your phone. You'll be connected automatically.</span></div>}
      {stage === "done" && (
        <div className="stack" aria-live="polite">
          <div className="alert ok">Paid. {loginUrl ? "Connecting you now…" : "Your code is ready and also sent by SMS."}</div>
          {code && <><small>Your one-time code, locked to the first device that uses it</small><div className="code">{code}</div></>}
          {loginUrl && code && (
            <form ref={loginForm} method="post" action={loginUrl}>
              <input type="hidden" name="username" value={code} /><input type="hidden" name="password" value={code} />
              <input type="hidden" name="dst" value={dst} />
              <button className="btn block">Connect now</button>
            </form>
          )}
          <button className="btn ghost" onClick={() => setStage("pick")}>Buy another package</button>
        </div>
      )}
      {stage === "failed" && <div className="stack"><div className="alert bad">The payment didn't complete. Nothing was charged.</div><button className="btn" onClick={() => setStage("pick")}>Try again</button></div>}
    </div>
  );
}
