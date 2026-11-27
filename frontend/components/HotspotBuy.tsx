"use client";
import { useEffect, useRef, useState } from "react";
import { api } from "@/lib/api";
import { ksh } from "@/lib/format";
import { dataText, validity } from "./hotspotFormat";
import { useApi, Spinner } from "./ui";

/**
 * Buy a Zynet Wi-Fi package with M-Pesa. Each purchase creates a unique, one-time code that is
 * sent by SMS to the number that paid. The buyer enters it to activate; it then locks to that
 * device and can't be shared.
 */
export default function HotspotBuy({ defaultPhone = "", onPaid }: { defaultPhone?: string; onPaid?: (sentTo: string) => void }) {
  const { data: plans, loading } = useApi<any[]>("plans/?hotspot=1");
  const [plan, setPlan] = useState<string>("");
  const [phone, setPhone] = useState(defaultPhone);
  const [stage, setStage] = useState<"pick" | "wait" | "done" | "failed">("pick");
  const [sentTo, setSentTo] = useState("");
  const [gift, setGift] = useState(false);
  const [auto, setAuto] = useState(false);
  const [giftTo, setGiftTo] = useState("");
  const [suggested, setSuggested] = useState<{ plan?: string; reason?: string }>({});
  const [err, setErr] = useState("");
  const timer = useRef<ReturnType<typeof setInterval> | null>(null);
  useEffect(() => () => { if (timer.current) clearInterval(timer.current); }, []);
  useEffect(() => { if (plans && plans[0] && !plan) setPlan(plans[Math.min(2, plans.length - 1)].code); }, [plans, plan]);
  useEffect(() => { if (!phone) { try { setPhone(localStorage.getItem("zynet.wifi.phone") || ""); } catch {} } }, [phone]);
  // "Your usual": suggest a package from this number's past purchases (the number is only stored on this device).
  useEffect(() => {
    if (phone.replace(/\D/g, "").length < 9) return;
    const t = setTimeout(() => api(`hotspot/suggest/?phone=${encodeURIComponent(phone)}`).then((s) => {
      setSuggested(s || {});
      if (s?.plan) setPlan(s.plan);
    }).catch(() => {}), 500);
    return () => clearTimeout(t);
  }, [phone]);

  async function buy(e: React.FormEvent) {
    e.preventDefault(); setErr("");
    try {
      try { localStorage.setItem("zynet.wifi.phone", phone); } catch {}
      const r = await api("hotspot/buy/", { body: { phone, plan, send_to: gift ? giftTo : "", auto_topup: auto && !gift } });
      setStage("wait");
      let n = 0;
      timer.current = setInterval(async () => {
        n++;
        const s = await api(`hotspot/status/${r.reference}/`).catch(() => null);
        if (s?.status === "paid") {
          clearInterval(timer.current!);
          setSentTo(s.sent_to || ""); setStage("done"); if (!s.gift) onPaid?.(s.sent_to || "");
        } else if (s?.status === "failed" || n > 40) { clearInterval(timer.current!); setStage("failed"); }
      }, 3000);
    } catch (e: any) { setErr(e.message); }
  }

  if (loading) return <Spinner label="Loading packages" />;
  const chosen = (plans || []).find((p) => p.code === plan);
  const happy = (plans || []).some((p) => p.happy_hour);
  return (
    <div className="stack">
      {stage === "pick" && (
        <form className="stack" onSubmit={buy}>
          {happy && <div className="alert ok"><strong>Happy hour:</strong> all Wi-Fi packages are cheaper right now.</div>}
          <fieldset className="pkg-grid" style={{ border: 0, padding: 0, margin: 0 }}>
            <legend className="visually-hidden">Choose a package</legend>
            {(plans || []).map((p) => (
              <label key={p.code} className={`pkg ${plan === p.code ? "on" : ""}`}>
                <input type="radio" name="plan" value={p.code} checked={plan === p.code} onChange={() => setPlan(p.code)} className="visually-hidden" />
                {suggested.plan === p.code && <span className="pkg-tag">{suggested.reason === "Your usual package" ? "Your usual" : "Suggested"}</span>}
                <span className="pkg-price">{p.happy_hour && Number(p.price_now) < Number(p.price) ? <>{ksh(p.price_now)} <s className="muted" style={{ fontSize: "0.85rem", fontWeight: 400 }}>{ksh(p.price)}</s></> : ksh(p.price)}</span>
                <span className="pkg-data">{dataText(p.data_cap_mb)}</span>
                <span className="pkg-meta">{p.download_mbps} Mbps, {validity(p.hours)}</span>
              </label>
            ))}
          </fieldset>
          <label className="field"><span>M-Pesa number</span><input required inputMode="tel" autoComplete="tel" value={phone} onChange={(e) => setPhone(e.target.value)} placeholder="07XX XXX XXX" /></label>
          {suggested.plan && suggested.reason !== "Your usual package" && <small>{suggested.reason}</small>}
          {!gift && <label className="check"><input type="checkbox" checked={auto} onChange={(e) => setAuto(e.target.checked)} /><span>Never run out: when this package is almost finished, send me an M-Pesa prompt to buy it again</span></label>}
          <label className="check"><input type="checkbox" checked={gift} onChange={(e) => setGift(e.target.checked)} /><span>Send it as a gift to another number</span></label>
          {gift && <label className="field"><span>Friend's phone number (the code goes to them)</span><input required inputMode="tel" value={giftTo} onChange={(e) => setGiftTo(e.target.value)} placeholder="07XX XXX XXX" /></label>}
          {err && <div className="alert bad" role="alert">{err}</div>}
          <button className="btn accent block">{chosen ? `Pay ${ksh(chosen.price_now ?? chosen.price)} with M-Pesa` : "Pay with M-Pesa"}</button>
          <small>We'll text your Wi-Fi code to this number. Enter it to start browsing. Codes work once, on one device, and can't be shared. We'll also text you when your data is almost finished.</small>
        </form>
      )}
      {stage === "wait" && <div className="row" aria-live="polite"><span className="spinner" /><span>Enter your M-Pesa PIN on your phone.</span></div>}
      {stage === "done" && (
        <div className="stack" aria-live="polite">
          <div className="alert ok"><strong>Paid.</strong> {gift ? `Your gift is on its way to ${sentTo}.` : `Your Wi-Fi code is on its way by SMS${sentTo ? ` to ${sentTo}` : ""}.`}</div>
          {(!onPaid || gift) && <button className="btn ghost" onClick={() => { setStage("pick"); setGift(false); setGiftTo(""); }}>Buy another package</button>}
        </div>
      )}
      {stage === "failed" && <div className="stack"><div className="alert bad">The payment didn't complete. Nothing was charged.</div><button className="btn" onClick={() => setStage("pick")}>Try again</button></div>}
    </div>
  );
}
