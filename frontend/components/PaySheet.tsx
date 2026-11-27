"use client";
import { useEffect, useRef, useState } from "react";
import { api } from "@/lib/api";
import { ksh } from "@/lib/format";
import { Sheet } from "./ui";

type Props = {
  open: boolean;
  onClose: () => void;
  onDone: () => void;
  purpose: "subscription" | "upgrade" | "topup";
  plan?: { code: string; name: string; price: string | number } | null;
  amount?: number;
  defaultPhone?: string;
  title?: string;
};

/** M-Pesa STK Push flow: send prompt, then watch for Safaricom's confirmation. */
export default function PaySheet({ open, onClose, onDone, purpose, plan, amount, defaultPhone, title }: Props) {
  const [phone, setPhone] = useState(defaultPhone || "");
  const [coupon, setCoupon] = useState("");
  const [topup, setTopup] = useState(amount || 500);
  const [stage, setStage] = useState<"form" | "waiting" | "done" | "failed">("form");
  const [msg, setMsg] = useState("");
  const timer = useRef<ReturnType<typeof setInterval> | null>(null);

  useEffect(() => {
    if (open) { setStage("form"); setMsg(""); }
    return () => { if (timer.current) clearInterval(timer.current); };
  }, [open]);
  useEffect(() => { if (defaultPhone) setPhone(defaultPhone); }, [defaultPhone]);

  async function start() {
    setMsg("");
    try {
      const body: any = { purpose, phone };
      if (plan) body.plan = plan.code;
      if (coupon) body.coupon = coupon;
      if (purpose === "topup") body.amount = topup;
      const r = await api("payments/pay/", { body });
      if (r.outcome === "done") { setStage("done"); onDone(); return; }
      setStage("waiting");
      let tries = 0;
      timer.current = setInterval(async () => {
        tries++;
        try {
          const s = await api(`payments/status/${r.reference}/`);
          if (s.status === "paid") { clearInterval(timer.current!); setStage("done"); onDone(); }
          if (s.status === "failed") { clearInterval(timer.current!); setStage("failed"); setMsg("The payment was cancelled or didn't go through. Nothing was charged."); }
        } catch { /* keep waiting */ }
        if (tries > 40) { clearInterval(timer.current!); setStage("failed"); setMsg("We didn't hear back from M-Pesa yet. If money left your account, it will reflect within minutes automatically."); }
      }, 3000);
    } catch (e: any) {
      setMsg(e.message);
    }
  }

  return (
    <Sheet open={open} onClose={onClose} title={title || "Pay with M-Pesa"}>
      {stage === "form" && (
        <div className="stack">
          {plan && <p><strong>{plan.name}</strong>, {ksh(plan.price)}</p>}
          {purpose === "topup" && (
            <label className="field"><span>Amount (KSh)</span>
              <input type="number" min={10} value={topup} onChange={(e) => setTopup(Number(e.target.value))} /></label>
          )}
          <label className="field"><span>M-Pesa number</span>
            <input inputMode="tel" autoComplete="tel" value={phone} onChange={(e) => setPhone(e.target.value)} placeholder="07XX XXX XXX" /></label>
          {purpose === "subscription" && (
            <label className="field"><span>Coupon code (optional)</span>
              <input value={coupon} onChange={(e) => setCoupon(e.target.value.toUpperCase())} placeholder="e.g. KARIBU20" /></label>
          )}
          {msg && <div className="alert bad" role="alert">{msg}</div>}
          <button className="btn accent block" onClick={start}>Send M-Pesa prompt</button>
          <small>Your wallet balance is used first. You'll only pay what's left.</small>
        </div>
      )}
      {stage === "waiting" && (
        <div className="stack" aria-live="polite">
          <div className="row"><span className="spinner" /><strong>Check your phone</strong></div>
          <p>Enter your M-Pesa PIN on the prompt. Your internet switches on the moment Safaricom confirms. Keep this open.</p>
        </div>
      )}
      {stage === "done" && (
        <div className="stack" aria-live="polite">
          <div className="alert ok"><strong>Payment received.</strong> You're all set. A receipt is in Receipts and by SMS.</div>
          <button className="btn block" onClick={onClose}>Done</button>
        </div>
      )}
      {stage === "failed" && (
        <div className="stack">
          <div className="alert bad">{msg}</div>
          <button className="btn block" onClick={() => setStage("form")}>Try again</button>
        </div>
      )}
    </Sheet>
  );
}
