"use client";
import Link from "next/link";
import { useApi, Spinner, StatusPill } from "@/components/ui";
import { dateTime } from "@/lib/format";

export default function MyJobs() {
  const { data, loading } = useApi<any[]>("tech/jobs/");
  return (
    <div className="stack">
      <h1 style={{ fontSize: "1.9rem" }}>My jobs</h1>
      {loading && <Spinner />}
      {data && data.length === 0 && <p className="muted">No open jobs. New assignments appear here.</p>}
      <div className="stack" style={{ ["--gap" as any]: "0.75rem" }}>
        {(data || []).map((j) => (
          <Link key={j.id} href={`/tech/jobs/${j.id}`} className="panel stack" style={{ textDecoration: "none", ["--gap" as any]: "0.3rem" }}>
            <div className="row between"><strong>{j.kind === "install" ? "Installation" : j.kind === "repair" ? "Repair" : j.kind} for {j.customer.name}</strong><StatusPill status={j.status} /></div>
            <span className="muted">{dateTime(j.scheduled_for)}, {j.address || "address on file"}</span>
            {j.plan && <small>{j.plan}{j.site ? `, from ${j.site}` : ""}</small>}
          </Link>
        ))}
      </div>
    </div>
  );
}
