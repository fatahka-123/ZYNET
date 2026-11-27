"use client";
import Link from "next/link";

const items: [string, string, string][] = [
  ["/agent/signup", "Sign up a customer", "Register new home internet customers"],
  ["/agent/statement", "Sales and commission", "Daily earnings, every sale, printable"],
  ["/agent/float", "Top up float", "Pay with M-Pesa, credited instantly"],
  ["/agent/settings", "Settings", "Your account, password and theme"],
];

export default function More() {
  return (
    <div className="stack">
      <h1>More</h1>
      <div className="panel" style={{ padding: 0 }}>
        {items.map(([href, label, hint]) => (
          <Link key={href} className="list-link" href={href}><span className="stack" style={{ ["--gap" as any]: "2px" }}><strong>{label}</strong><small className="muted">{hint}</small></span><span aria-hidden>›</span></Link>
        ))}
      </div>
    </div>
  );
}
