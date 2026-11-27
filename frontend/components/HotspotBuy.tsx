"use client";
import { useEffect, useRef, useState } from "react";
import { api } from "@/lib/api";
import { ksh } from "@/lib/format";
import { useApi, Spinner } from "./ui";

/** Buy a hotspot voucher with M-Pesa. In the captive portal it also logs the device in automatically. */
export default function HotspotBuy({ mac = "", loginUrl = "", dst = "", defaultPhone = "" }: { mac?: string; loginUrl?: string; dst?: string; defaultPhone?: string }) {
  const { data: plans, loading } = useApi<any[]>("plans/?hotspot=1");
  const [plan, setPlan] = useState<string>("");
  const [phone, setPhone] = useState(defaultPhone);
  const [stage, setStage] = useState<"pick" | "wait" | "done" | "failed">("pick");
  const [code, setCode] = useState("");
  const [err, setErr] = useState("");
  const timer = useRef<ReturnType<typeof setInterval> | null>(null);
  const loginForm = useRef<HTMLFormElement>(null);
  useEffect(() => () => { if (timer.current) clearInterval(timer.current); }, []);
  useEffect(() => { if (plans && plans[0] && !plan) setPlan(plans[1]?.code || plans[0].code); }, [plans, plan]);

  async function buy(e: React.FormEvent) {
    e.preventDefault(); setErr("");
    try {
      const r = await api("hotspot/buy/", { body: { phone, plan, mac } });
      setStage("wait");
      let n = 0;
      timer.current = setInterval(async () => {
        n++;
        const s = await api(`hotspot/status/${r.reference}/`).catch(() => null);
        if (s?.status === "paid") {
          clearInterval(timer.current!);
          setCode(s.code || ""); setStage("done");
          if (loginUrl && s.code) setTimeout(() => loginForm.current?.submit(), 600);
        } else if (s?.status === "failed" || n > 40) { clearInterval(timer.current!); setStage("failed"); }
      }, 3000);
    } catch (e: any) { setErr(e.message); }
  }

  if (loading) return <Spinner label="Loading packages" />;
  return (
    <div className="stack">
      {stage === "pick" && (
        <form className="stack" onSubmit={buy}>
          <fieldset className="stack" style={{ border: 0, padding: 0, margin: 0, ["--gap" as any]: "0.5rem" }}>
            <legend className="visually-hidden">Package</legend>
            {(plans || []).map((p) => (
              <label key={p.code} className="panel row between" style={{ cursor: "pointer", borderColor: plan === p.code ? "var(--accent)" : undefined, borderWidth: 2 }}>
                <span className="row"><input type="radio" name="plan" value={p.code} checked={plan === p.code} onChange={() => setPlan(p.code)} style={{ width: 20, minHeight: 20 }} /><strong>{p.name}</strong></span>
                <span>{ksh(p.price)}</span>
              </label>
            ))}
          </fieldset>
          <label className="field"><span>M-Pesa number</span><input required inputMode="tel" value={phone} onChange={(e) => setPhone(e.target.value)} placeholder="07XX XXX XXX" /></label>
          {err && <div className="alert bad">{err}</div>}
          <button className="btn gold block">Pay with M-Pesa</button>
        </form>
      )}
      {stage === "wait" && <div className="row" aria-live="polite"><span className="spinner" /><span>Enter your M-Pesa PIN on your phone. You'll be connected automatically.</span></div>}
      {stage === "done" && (
        <div className="stack" aria-live="polite">
          <div className="alert ok">Paid. You're connected{loginUrl ? "" : "; the code is also on your SMS"}.</div>
          {code && <><small>Your Wi-Fi code (also sent by SMS; use it on other devices)</small><div className="code">{code}</div></>}
          {loginUrl && code && (
            <form ref={loginForm} method="post" action={loginUrl}>
              <input type="hidden" name="username" value={code} /><input type="hidden" name="password" value={code} />
              <input type="hidden" name="dst" value={dst} />
              <button className="btn block">Connect now</button>
            </form>
          )}
        </div>
      )}
      {stage === "failed" && <div className="stack"><div className="alert bad">The payment didn't complete. Nothing was charged.</div><button className="btn" onClick={() => setStage("pick")}>Try again</button></div>}
    </div>
  );
}
