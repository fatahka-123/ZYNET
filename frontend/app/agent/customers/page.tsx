"use client";
import Link from "next/link";
import { useApi, Spinner, StatusPill } from "@/components/ui";
import { date, ksh } from "@/lib/format";

/** Everyone this agent signed up or renewed. Those due soon come first, with a one-tap call. */
export default function MyCustomers() {
  const { data, loading } = useApi<any[]>("agent/customers/");
  if (loading || !data) return <Spinner />;
  return (
    <div className="stack" style={{ maxWidth: 900 }}>
      <h1 style={{ fontSize: "1.9rem" }}>My customers</h1>
      <p className="muted">People you signed up or renewed. Call the ones due soon: every renewal earns you commission.</p>
      {data.length === 0 ? <p>No customers yet. <Link href="/agent/signup">Sign up your first one</Link>.</p> : (
        <div className="stack" style={{ ["--gap" as any]: "0.6rem" }}>
          {data.map((c) => (
            <div key={c.account_number} className="panel row between" style={{ borderColor: c.due_soon ? "var(--warn)" : undefined }}>
              <div className="stack" style={{ ["--gap" as any]: "0.2rem" }}>
                <strong>{c.name} <small className="muted">({c.account_number})</small></strong>
                <small>{c.plan ? `${c.plan}, ${ksh(c.price)}` : "No plan yet"}{c.expires_at ? `. ${c.due_soon ? "Due" : "Paid until"} ${date(c.expires_at)}` : ""}</small>
              </div>
              <div className="row" style={{ flexWrap: "nowrap" }}>
                <StatusPill status={c.status} />
                <a className="btn ghost small" href={`tel:+${c.phone}`}>Call</a>
                <Link className="btn small" href={`/agent/renew?account=${c.account_number}`}>Renew</Link>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
