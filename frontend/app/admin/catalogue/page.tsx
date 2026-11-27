"use client";
import { useState } from "react";
import { useApi, Spinner } from "@/components/ui";
import { api, session } from "@/lib/api";
import { ksh } from "@/lib/format";
import { wifiUrl } from "@/lib/links";
import QR from "@/components/QR";

const emptyPlan = { name: "", code: "", download_mbps: 10, upload_mbps: 3, duration: "month", duration_count: 1, price: 1500, is_hotspot: false, is_business: false, is_active: true };
const emptyCoupon = { code: "", kind: "percent", value: 10, description: "", max_uses: "", one_per_customer: true, first_payment_only: false, hotspot_allowed: true, subscription_allowed: true, is_active: true };

export default function Catalogue() {
  const plans = useApi<any[]>("staff/plans/");
  const coupons = useApi<any[]>("staff/coupons/");
  const [plan, setPlan] = useState<any>(emptyPlan);
  const [coupon, setCoupon] = useState<any>(emptyCoupon);
  const [batch, setBatch] = useState({ plan: "", count: 20 });
  const [msg, setMsg] = useState("");
  const [cards, setCards] = useState<{ code: string; pkg: string; price: string }[]>([]);

  async function savePlan(e: React.FormEvent) {
    e.preventDefault(); setMsg("");
    try { await api(plan.id ? `staff/plans/${plan.id}/` : "staff/plans/", { method: plan.id ? "PUT" : "POST", body: plan }); setPlan(emptyPlan); plans.reload(); setMsg("Plan saved."); }
    catch (e: any) { setMsg(e.message); }
  }
  async function saveCoupon(e: React.FormEvent) {
    e.preventDefault(); setMsg("");
    try { await api("staff/coupons/", { body: { ...coupon, max_uses: coupon.max_uses || null } }); setCoupon(emptyCoupon); coupons.reload(); setMsg("Coupon created."); }
    catch (e: any) { setMsg(e.message); }
  }
  async function makeBatch(e: React.FormEvent) {
    e.preventDefault(); setMsg("");
    const res = await fetch("/api/staff/vouchers/batch/", { method: "POST", headers: { "Content-Type": "application/json", Authorization: `Token ${session.token()}` }, body: JSON.stringify(batch) });
    if (!res.ok) { setMsg("Choose a hotspot plan and a count from 1 to 500."); return; }
    const text = await res.text();
    const rows = text.trim().split("\n").slice(1).map((l) => { const [code, pkg, price] = l.split(","); return { code, pkg, price }; });
    setCards(rows);
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([text], { type: "text/csv" })); a.download = `zynet-vouchers-${batch.plan}.csv`; a.click();
    setMsg("Vouchers created. Print the cards below now: this page and the downloaded file are the only copies of the codes.");
  }
  const num = (k: string) => (e: any) => setPlan({ ...plan, [k]: Number(e.target.value) });

  return (
    <div className="stack" style={{ ["--gap" as any]: "1.5rem" }}>
      <h1 style={{ fontSize: "1.9rem" }}>Plans, coupons and vouchers</h1>
      {msg && <div className="alert">{msg}</div>}
      <section className="stack">
        <h2>Plans</h2>
        {plans.loading ? <Spinner /> : (
          <div className="table-wrap" tabIndex={0} role="region" aria-label="Table, scroll sideways for more"><table>
            <thead><tr><th>Name</th><th>Code</th><th>Speed</th><th>Period</th><th>Type</th><th>Active</th><th className="num">Price</th><th /></tr></thead>
            <tbody>{(plans.data || []).map((p) => (
              <tr key={p.id}><td>{p.name}</td><td>{p.code}</td><td>{p.download_mbps}/{p.upload_mbps} Mbps</td><td>{p.duration_count} {p.duration}</td>
                <td>{p.is_hotspot ? "Hotspot" : p.is_business ? "Business" : "Home"}</td><td>{p.is_active ? "Yes" : "No"}</td><td className="num">{ksh(p.price)}</td>
                <td><button className="btn ghost small" onClick={() => setPlan(p)}>Edit</button></td></tr>
            ))}</tbody>
          </table></div>
        )}
        <form className="panel grid" style={{ ["--min" as any]: "160px" }} onSubmit={savePlan}>
          <label className="field"><span>Name</span><input required value={plan.name} onChange={(e) => setPlan({ ...plan, name: e.target.value })} /></label>
          <label className="field"><span>Code</span><input required pattern="[a-z0-9\-]+" value={plan.code} onChange={(e) => setPlan({ ...plan, code: e.target.value })} /></label>
          <label className="field"><span>Download Mbps</span><input type="number" min={1} value={plan.download_mbps} onChange={num("download_mbps")} /></label>
          <label className="field"><span>Upload Mbps</span><input type="number" min={1} value={plan.upload_mbps} onChange={num("upload_mbps")} /></label>
          <label className="field"><span>Period</span><select value={plan.duration} onChange={(e) => setPlan({ ...plan, duration: e.target.value })}>{["hour", "day", "week", "month"].map((d) => <option key={d}>{d}</option>)}</select></label>
          <label className="field"><span>Price (KSh)</span><input type="number" min={1} value={plan.price} onChange={num("price")} /></label>
          <label className="check"><input type="checkbox" checked={plan.is_hotspot} onChange={(e) => setPlan({ ...plan, is_hotspot: e.target.checked })} /><span>Hotspot package</span></label>
          <label className="check"><input type="checkbox" checked={plan.is_business} onChange={(e) => setPlan({ ...plan, is_business: e.target.checked })} /><span>Business plan</span></label>
          <label className="check"><input type="checkbox" checked={plan.is_active} onChange={(e) => setPlan({ ...plan, is_active: e.target.checked })} /><span>On sale</span></label>
          <div className="row"><button className="btn">{plan.id ? "Save changes" : "Add plan"}</button>{plan.id && <button type="button" className="btn ghost" onClick={() => setPlan(emptyPlan)}>Cancel</button>}</div>
        </form>
      </section>
      <section className="stack">
        <h2>Coupons</h2>
        <div className="table-wrap" tabIndex={0} role="region" aria-label="Table, scroll sideways for more"><table>
          <thead><tr><th>Code</th><th>Type</th><th>Value</th><th>Used</th><th>Rules</th></tr></thead>
          <tbody>{(coupons.data || []).map((c) => (
            <tr key={c.id}><td>{c.code}</td><td>{c.kind}</td><td>{c.kind === "percent" ? `${c.value}%` : c.kind === "fixed" ? ksh(c.value) : `${c.value} h`}</td>
              <td>{c.used_count}{c.max_uses ? ` / ${c.max_uses}` : ""}</td><td>{[c.one_per_customer && "once each", c.first_payment_only && "first payment"].filter(Boolean).join(", ") || "—"}</td></tr>
          ))}</tbody>
        </table></div>
        <form className="panel grid" style={{ ["--min" as any]: "160px" }} onSubmit={saveCoupon}>
          <label className="field"><span>Code</span><input required value={coupon.code} onChange={(e) => setCoupon({ ...coupon, code: e.target.value.toUpperCase() })} /></label>
          <label className="field"><span>Type</span><select value={coupon.kind} onChange={(e) => setCoupon({ ...coupon, kind: e.target.value })}>
            <option value="percent">Percent off</option><option value="fixed">KSh off</option><option value="free_hours">Free hours</option></select></label>
          <label className="field"><span>Value</span><input type="number" min={1} value={coupon.value} onChange={(e) => setCoupon({ ...coupon, value: Number(e.target.value) })} /></label>
          <label className="field"><span>Max uses (blank = unlimited)</span><input type="number" min={1} value={coupon.max_uses} onChange={(e) => setCoupon({ ...coupon, max_uses: e.target.value })} /></label>
          <label className="field"><span>Description</span><input value={coupon.description} onChange={(e) => setCoupon({ ...coupon, description: e.target.value })} /></label>
          <label className="check"><input type="checkbox" checked={coupon.first_payment_only} onChange={(e) => setCoupon({ ...coupon, first_payment_only: e.target.checked })} /><span>First payment only</span></label>
          <button className="btn">Create coupon</button>
        </form>
      </section>
      <section className="stack">
        <h2>Printable hotspot vouchers</h2>
        <form className="panel row" onSubmit={makeBatch}>
          <select aria-label="Hotspot plan" required value={batch.plan} onChange={(e) => setBatch({ ...batch, plan: e.target.value })} style={{ width: "auto" }}>
            <option value="">Choose package</option>{(plans.data || []).filter((p) => p.is_hotspot).map((p) => <option key={p.code} value={p.code}>{p.name}</option>)}</select>
          <input aria-label="How many" type="number" min={1} max={500} value={batch.count} onChange={(e) => setBatch({ ...batch, count: Number(e.target.value) })} style={{ width: 120 }} />
          <button className="btn">Generate cards</button>
        </form>
        {cards.length > 0 && (
          <div className="stack">
            <div className="row no-print"><button className="btn" onClick={() => window.print()}>Print cards</button><small>Scanning a card opens the Zynet Wi-Fi page with the code filled in. Each code works once, on one device.</small></div>
            <div className="voucher-cards print-sheet">
              {cards.map((c) => (
                <div key={c.code} className="voucher-card">
                  <div className="stack" style={{ ["--gap" as any]: "0.25rem" }}>
                    <strong style={{ letterSpacing: "0.18em", fontFamily: "Inter" }}>ZYNET WI-FI</strong>
                    <span>{c.pkg}, {ksh(Number(c.price))}</span>
                    <span className="code" style={{ fontSize: "1.1rem" }}>{c.code}</span>
                    <small style={{ color: "#4c5d78" }}>Join "Zynet" Wi-Fi, then scan or enter the code.</small>
                  </div>
                  <QR value={wifiUrl({ code: c.code })} size={92} label={`QR code for voucher ${c.code}`} />
                </div>
              ))}
            </div>
          </div>
        )}
      </section>
    </div>
  );
}
