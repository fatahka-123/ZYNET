"use client";
import Link from "next/link";
import { useState } from "react";
import { useApi, Spinner, ErrorNote } from "./ui";
import { ksh } from "@/lib/format";

type Plan = { code: string; name: string; download_mbps: number; upload_mbps: number; duration: string; price: string; is_business: boolean };

export default function PlansGrid({ onPick, current }: { onPick?: (p: Plan) => void; current?: string }) {
  const { data, error, loading } = useApi<Plan[]>("plans/?hotspot=0");
  const [period, setPeriod] = useState("month");
  if (loading) return <Spinner label="Loading plans" />;
  if (error) return <ErrorNote message={error} />;
  const periods = Array.from(new Set((data || []).map((p) => p.duration)));
  const shown = (data || []).filter((p) => p.duration === period);
  const label: Record<string, string> = { day: "Daily", week: "Weekly", month: "Monthly", hour: "Hourly" };
  return (
    <div className="stack">
      <div className="row" role="tablist" aria-label="Billing period">
        {periods.map((d) => (
          <button key={d} role="tab" aria-selected={period === d} className={`btn small ${period === d ? "" : "ghost"}`} onClick={() => setPeriod(d)}>
            {label[d] || d}
          </button>
        ))}
      </div>
      <div className="grid" style={{ ["--min" as any]: "200px" }}>
        {shown.map((p) => (
          <div key={p.code} className="panel stack" style={{ ["--gap" as any]: "0.4rem", borderColor: current === p.code ? "var(--accent)" : undefined }}>
            <span className="muted">{p.name}</span>
            <span className="stat">{p.download_mbps} <small style={{ fontSize: "1rem" }}>Mbps</small></span>
            <span>{ksh(p.price)} <small>/ {p.duration}</small></span>
            <small>Upload {p.upload_mbps} Mbps, unlimited data</small>
            {onPick ? (
              <button className="btn small" disabled={current === p.code} onClick={() => onPick(p)}>{current === p.code ? "Your plan" : "Choose"}</button>
            ) : (
              <Link className="btn small" href={`/join?plan=${p.code}`}>Choose {p.name}</Link>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
