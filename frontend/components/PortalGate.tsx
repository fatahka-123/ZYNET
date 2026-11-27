"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { api, portalHome, session } from "@/lib/api";
import Logo from "./Logo";
import ThemeToggle from "./ThemeToggle";

export type Portal = "admin" | "technician" | "agent" | "customer";

const info: Record<Portal, { title: string; who: string; field: string }> = {
  admin: { title: "Admin", who: "Run the network, customers, payments and team.", field: "Username" },
  technician: { title: "Technician", who: "Your jobs, installations, devices and site checks.", field: "Username" },
  agent: { title: "Agent", who: "Sell Wi-Fi, renew customers and track your commission.", field: "Username" },
  customer: { title: "Customer", who: "Pay, change plans, check usage and get help.", field: "Phone number or username" },
};

/** Each portal signs people in at its own address (/admin, /agent, /customer, /technician). */
export default function PortalGate({ portal, children }: { portal: Portal; children: React.ReactNode }) {
  const [state, setState] = useState<"checking" | "in" | "out">("checking");
  useEffect(() => { setState(session.token() && session.portals().includes(portal) ? "in" : "out"); }, [portal]);
  if (state === "checking") return null;
  if (state === "in") return <>{children}</>;
  return <PortalLogin portal={portal} onIn={() => setState("in")} />;
}

function PortalLogin({ portal, onIn }: { portal: Portal; onIn: () => void }) {
  const [user, setUser] = useState("");
  const [password, setPassword] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const [wrongPortal, setWrongPortal] = useState<string[] | null>(null);
  const i = info[portal];
  const signedInElsewhere = typeof window !== "undefined" && session.token() && !session.portals().includes(portal);

  async function submit(e: React.FormEvent) {
    e.preventDefault(); setBusy(true); setErr(""); setWrongPortal(null);
    try {
      const r = await api("auth/login/", { body: { username: user, password } });
      session.set(r.token, r.role, r.portals);
      if ((r.portals || []).includes(portal)) onIn();
      else setWrongPortal(r.portals || []);
    } catch (e: any) { setErr(e.message); } finally { setBusy(false); }
  }
  return (
    <main className="portal-login">
      <div className="portal-card stack">
        <div className="row between"><Link href="/" aria-label="Zynet home" style={{ textDecoration: "none" }}><Logo size={34} /></Link><ThemeToggle /></div>
        <div>
          <h1 style={{ margin: "0.6rem 0 0.2rem", fontSize: "1.8rem" }}>Zynet {i.title}</h1>
          <p className="muted" style={{ margin: 0 }}>{i.who}</p>
        </div>
        {signedInElsewhere && !wrongPortal && <div className="alert">You're signed in, but this account can't open the {i.title.toLowerCase()} portal. Sign in with another account.</div>}
        <form className="stack" onSubmit={submit}>
          <label className="field"><span>{i.field}</span><input required autoComplete="username" value={user} onChange={(e) => setUser(e.target.value)} /></label>
          <label className="field"><span>Password</span><input required type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} /></label>
          {err && <div className="alert bad" role="alert">{err}</div>}
          {wrongPortal && (
            <div className="alert bad" role="alert">
              This account can't open the {i.title.toLowerCase()} portal.
              {wrongPortal.length > 0 && <> Open {wrongPortal.map((p, k) => <span key={p}>{k ? " or " : " "}<a href={portalHome[p]}>{info[p as Portal]?.title || p}</a></span>)}.</>}
            </div>
          )}
          <button className="btn accent block" disabled={busy}>{busy ? "Signing in…" : `Sign in to ${i.title}`}</button>
        </form>
        <small className="muted"><Link href="/forgot">Forgot your password?</Link>{portal === "customer" && <> · New here? <Link href="/join">Get Zynet</Link></>}</small>
        <nav className="row" aria-label="Other portals" style={{ gap: 6 }}>
          {(Object.keys(info) as Portal[]).filter((p) => p !== portal).map((p) => <Link key={p} className="chip" href={portalHome[p]}>{info[p].title}</Link>)}
        </nav>
      </div>
    </main>
  );
}
