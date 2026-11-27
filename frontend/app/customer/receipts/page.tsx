"use client";
import { useState } from "react";
import { useApi, Spinner, Sheet, StatusPill } from "@/components/ui";
import { api } from "@/lib/api";
import { dateTime, ksh } from "@/lib/format";
import Logo from "@/components/Logo";

export default function Receipts() {
  const { data, loading } = useApi<any>("history/");
  const [receipt, setReceipt] = useState<any>(null);
  if (loading || !data) return <Spinner />;
  return (
    <div className="stack">
      <h1 style={{ fontSize: "1.8rem" }}>Receipts</h1>
      {data.payments.length === 0 && <p className="muted">Your payments will appear here.</p>}
      <div className="panel" style={{ padding: 0 }}>
        {data.payments.map((p: any) => (
          <button key={p.id} className="list-link" style={{ width: "100%", background: "none", border: 0, borderBottom: "1px solid var(--line)", font: "inherit", color: "inherit", textAlign: "left", cursor: "pointer" }}
            onClick={async () => setReceipt(await api(`receipts/${p.id}/`))}>
            <span>{ksh(p.amount)}<br /><small>{p.channel}, {dateTime(p.date)}</small></span><StatusPill status={p.status} />
          </button>
        ))}
      </div>
      <h2>Wallet activity</h2>
      <div className="table-wrap" tabIndex={0} role="region" aria-label="Table, scroll sideways for more"><table>
        <thead><tr><th>Date</th><th>What</th><th className="num">Amount</th><th className="num">Balance</th></tr></thead>
        <tbody>{data.wallet.map((w: any, i: number) => (
          <tr key={i}><td>{dateTime(w.date)}</td><td>{w.kind}</td><td className="num">{ksh(w.amount)}</td><td className="num">{ksh(w.balance_after)}</td></tr>
        ))}</tbody>
      </table></div>
      <Sheet open={!!receipt} onClose={() => setReceipt(null)} title="Receipt">
        {receipt && (
          <div className="stack" id="receipt">
            <Logo tagline />
            <table><tbody>
              <tr><td>Receipt</td><td className="num">{receipt.receipt_number}</td></tr>
              <tr><td>Date</td><td className="num">{dateTime(receipt.date)}</td></tr>
              <tr><td>Customer</td><td className="num">{receipt.customer}</td></tr>
              <tr><td>Account</td><td className="num">{receipt.account_number}</td></tr>
              <tr><td>Paid via</td><td className="num">{receipt.channel}</td></tr>
              <tr><td>Reference</td><td className="num">{receipt.provider_reference}</td></tr>
              <tr><td><strong>Amount</strong></td><td className="num"><strong>{ksh(receipt.amount)}</strong></td></tr>
            </tbody></table>
            <button className="btn" onClick={() => window.print()}>Print or save as PDF</button>
          </div>
        )}
      </Sheet>
    </div>
  );
}
