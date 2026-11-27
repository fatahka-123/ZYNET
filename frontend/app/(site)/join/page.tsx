"use client";
import { Suspense, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { api, session } from "@/lib/api";
import CoverageCheck, { Coverage } from "@/components/CoverageCheck";
import PlansGrid from "@/components/PlansGrid";

function Join() {
  const q = useSearchParams();
  const router = useRouter();
  const [step, setStep] = useState(1);
  const [plan, setPlan] = useState<{ code: string; name: string } | null>(q.get("plan") ? { code: q.get("plan")!, name: q.get("plan")! } : null);
  const [loc, setLoc] = useState<{ lat: number; lng: number; cov: Coverage } | null>(
    q.get("lat") ? { lat: Number(q.get("lat")), lng: Number(q.get("lng")), cov: { covered: true, message: "" } } : null);
  const [f, setF] = useState({ full_name: "", phone: "", email: "", password: "", address: "", date: "", referral_code: q.get("ref") || "" });
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const set = (k: string) => (e: any) => setF({ ...f, [k]: e.target.value });

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!plan || !loc) return;
    setBusy(true); setErr("");
    try {
      const r = await api("auth/register/", { body: { full_name: f.full_name, phone: f.phone, email: f.email, password: f.password,
        installation_address: f.address, referral_code: f.referral_code } });
      session.set(r.token, "customer");
      await api("installations/book/", { body: { plan: plan.code, address: f.address, latitude: loc.lat.toFixed(6), longitude: loc.lng.toFixed(6), preferred_date: f.date } });
      router.push("/customer?welcome=1");
    } catch (e: any) { setErr(e.message); } finally { setBusy(false); }
  }

  return (
    <section className="section narrow stack">
      <h1>Get Zynet at home</h1>
      <ol className="row muted" style={{ listStyle: "none", padding: 0, gap: "1.25rem" }} aria-label="Steps">
        <li aria-current={step === 1 ? "step" : undefined} style={{ fontWeight: step === 1 ? 700 : 400 }}>1. Location</li>
        <li aria-current={step === 2 ? "step" : undefined} style={{ fontWeight: step === 2 ? 700 : 400 }}>2. Plan</li>
        <li aria-current={step === 3 ? "step" : undefined} style={{ fontWeight: step === 3 ? 700 : 400 }}>3. Your details</li>
      </ol>
      {step === 1 && (
        <div className="stack">
          <CoverageCheck onResult={(cov, lat, lng) => setLoc({ lat, lng, cov })} />
          {loc && <button className="btn block" onClick={() => setStep(2)}>{loc.cov.covered ? "Continue" : "Continue and book a site survey"}</button>}
        </div>
      )}
      {step === 2 && (
        <div className="stack">
          <PlansGrid current={plan?.code} onPick={(p) => { setPlan(p); setStep(3); }} />
          {plan && <button className="btn block" onClick={() => setStep(3)}>Continue with {plan.name}</button>}
        </div>
      )}
      {step === 3 && (
        <form className="stack" onSubmit={submit}>
          <label className="field"><span>Full name</span><input required value={f.full_name} onChange={set("full_name")} autoComplete="name" /></label>
          <label className="field"><span>M-Pesa phone number</span><input required inputMode="tel" value={f.phone} onChange={set("phone")} autoComplete="tel" placeholder="07XX XXX XXX" /></label>
          <label className="field"><span>Email (optional)</span><input type="email" value={f.email} onChange={set("email")} autoComplete="email" /></label>
          <label className="field"><span>Create a password</span><input required type="password" minLength={10} value={f.password} onChange={set("password")} autoComplete="new-password" /><small>At least 10 characters. Avoid your phone number or name.</small></label>
          <label className="field"><span>Home address or landmark</span><input required value={f.address} onChange={set("address")} placeholder="e.g. Kitengela, behind Naivas, blue gate" /></label>
          <label className="field"><span>Preferred installation day</span><input required type="date" min={new Date().toISOString().slice(0, 10)} value={f.date} onChange={set("date")} /></label>
          <label className="field"><span>Referral code (optional)</span><input value={f.referral_code} onChange={set("referral_code")} /></label>
          {err && <div className="alert bad" role="alert">{err}</div>}
          <button className="btn accent block" disabled={busy}>{busy ? "Creating your account…" : "Create account and book installation"}</button>
          <small>By continuing you agree to our terms and privacy notice. We use your data only to provide your service.</small>
        </form>
      )}
    </section>
  );
}

export default function Page() {
  return <Suspense><Join /></Suspense>;
}
