"use client";
import { Suspense, useRef, useState } from "react";
import { useSearchParams } from "next/navigation";
import HotspotBuy from "@/components/HotspotBuy";
import HotspotSession from "@/components/HotspotSession";
import Logo from "@/components/Logo";
import WifiBadge from "@/components/WifiBadge";
import { api } from "@/lib/api";

/** Zynet Wi-Fi: the page people get when they join a Zynet hotspot (MikroTik redirects here). */
function Portal() {
  const q = useSearchParams();
  const mac = q.get("mac") || "";
  const login = q.get("login") || "";
  const dst = q.get("dst") || "https://zynet.co.ke";
  const [tab, setTab] = useState<"buy" | "code">("buy");
  const [open, setOpen] = useState(!q.get("connected"));
  const [code, setCode] = useState("");
  const [err, setErr] = useState("");
  const buyRef = useRef<HTMLDivElement>(null);

  const showBuy = () => { setOpen(true); setTab("buy"); setTimeout(() => buyRef.current?.scrollIntoView({ behavior: "smooth" }), 50); };

  async function useCode(e: React.FormEvent) {
    e.preventDefault(); setErr("");
    try {
      await api("hotspot/login/", { body: { code, mac } });
      if (login) (document.getElementById("mt-login") as HTMLFormElement).submit();
    } catch (e: any) { setErr(e.message); }
  }
  const clean = code.trim().toUpperCase().replace(/[\s-]/g, "");

  return (
    <main className="portal">
      <header className="portal-head">
        <Logo light size={26} />
      </header>
      <div className="narrow stack" style={{ ["--gap" as any]: "1.25rem", paddingBottom: "3rem" }}>
        <button className="wifi-entry" onClick={showBuy} aria-label="Zynet Wi-Fi: buy a package">
          <WifiBadge size={54} />
          <span className="stack" style={{ ["--gap" as any]: "0.2rem", textAlign: "left" }}>
            <span className="display" style={{ fontSize: "1.45rem", fontWeight: 600 }}>Zynet Wi-Fi</span>
            <span className="muted">From KSh 10. Pay with M-Pesa, online in seconds.</span>
          </span>
        </button>

        <HotspotSession mac={mac} onBuyMore={showBuy} />

        {open && (
          <div ref={buyRef} className="stack">
            <div className="row" role="tablist">
              <button role="tab" aria-selected={tab === "buy"} className={`btn small ${tab === "buy" ? "" : "ghost"}`} onClick={() => setTab("buy")}>Buy a package</button>
              <button role="tab" aria-selected={tab === "code"} className={`btn small ${tab === "code" ? "" : "ghost"}`} onClick={() => setTab("code")}>I have a code</button>
            </div>
            {tab === "buy" ? <HotspotBuy mac={mac} loginUrl={login} dst={dst} /> : (
              <form className="stack" onSubmit={useCode}>
                <label className="field"><span>Wi-Fi code</span><input required autoCapitalize="characters" value={code} onChange={(e) => setCode(e.target.value)} placeholder="10 letters and numbers" /></label>
                {err && <div className="alert bad">{err}</div>}
                <button className="btn accent block">Connect</button>
                <small>A code works on the first device that uses it, and only that device.</small>
              </form>
            )}
          </div>
        )}
        <form id="mt-login" method="post" action={login || "#"} hidden>
          <input name="username" value={clean} readOnly /><input name="password" value={clean} readOnly /><input name="dst" value={dst} readOnly />
        </form>
        <small>Zynet home customers get free hotspot roaming: open the Zynet app, then Hotspot Wi-Fi.</small>
      </div>
    </main>
  );
}

export default function Page() {
  return <Suspense><Portal /></Suspense>;
}
