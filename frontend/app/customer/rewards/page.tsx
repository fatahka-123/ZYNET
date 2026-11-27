"use client";
import { useState } from "react";
import { useApi, Spinner } from "@/components/ui";
import { date, ksh } from "@/lib/format";

export default function Rewards() {
  const { data, loading } = useApi<any>("referrals/");
  const [copied, setCopied] = useState(false);
  if (loading || !data) return <Spinner />;
  const text = `Join me on Zynet, fast unlimited home internet. Use my code ${data.code} and get ${ksh(data.friend_gets)} off: ${data.link}`;
  async function share() {
    if (navigator.share) { try { await navigator.share({ title: "Zynet", text }); } catch {} }
    else { await navigator.clipboard.writeText(text); setCopied(true); }
  }
  return (
    <div className="stack">
      <h1 style={{ fontSize: "1.8rem" }}>Invite friends</h1>
      <div className="hero-panel stack">
        <span>You get <strong>{ksh(data.reward_per_friend)}</strong>, they get <strong>{ksh(data.friend_gets)}</strong>, after their first payment.</span>
        <div className="code" style={{ color: "var(--accent)" }}>{data.code}</div>
        <div className="row">
          <button className="btn accent" onClick={share}>Share invite</button>
          <a className="btn ghost" href={`https://wa.me/?text=${encodeURIComponent(text)}`} target="_blank" rel="noopener noreferrer">Send on WhatsApp</a>
        </div>
        {copied && <small>Copied to clipboard.</small>}
      </div>
      <div className="grid" style={{ ["--min" as any]: "150px" }}>
        <div className="panel"><small>Friends joined</small><div className="stat">{data.friends_joined}</div></div>
        <div className="panel"><small>You've earned</small><div className="stat">{ksh(data.earned)}</div></div>
      </div>
      {data.friends.length > 0 && (
        <div className="panel" style={{ padding: 0 }}>
          {data.friends.map((f: any, i: number) => (
            <div key={i} className="list-link"><span>{f.name}<br /><small>Joined {date(f.joined)}</small></span><span className={`pill ${f.rewarded ? "ok" : "warn"}`}>{f.rewarded ? "Rewarded" : "Awaiting first payment"}</span></div>
          ))}
        </div>
      )}
    </div>
  );
}
