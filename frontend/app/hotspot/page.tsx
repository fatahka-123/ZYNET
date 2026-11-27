"use client";
import { Suspense, useRef, useState } from "react";
import { useSearchParams } from "next/navigation";
import CodeEntry from "@/components/CodeEntry";
import HotspotBuy from "@/components/HotspotBuy";
import SponsoredOffer from "@/components/SponsoredOffer";
import HotspotSession from "@/components/HotspotSession";
import Logo from "@/components/Logo";
import WifiBadge from "@/components/WifiBadge";

/**
 * Zynet Wi-Fi: opened by the hotspot's login page, by scanning a Zynet QR sticker, or from a QR voucher card.
 * Flow: pick a data package, pay with M-Pesa, get a one-time code by SMS, enter it, browse.
 */
function Portal() {
  const q = useSearchParams();
  const mac = q.get("mac") || "";
  const login = q.get("login") || "";
  const dst = q.get("dst") || "";
  const presetCode = q.get("code") || "";
  const [tab, setTab] = useState<"buy" | "code">(presetCode ? "code" : "buy");
  const [open, setOpen] = useState(!q.get("connected") || !!presetCode);
  const [sentTo, setSentTo] = useState("");
  const buyRef = useRef<HTMLDivElement>(null);

  const showBuy = () => { setOpen(true); setTab("buy"); setTimeout(() => buyRef.current?.scrollIntoView({ behavior: "smooth" }), 50); };

  return (
    <main className="portal">
      <header className="portal-head"><Logo light size={26} /></header>
      <div className="narrow stack" style={{ ["--gap" as any]: "1.25rem", paddingBottom: "3rem" }}>
        <button className="wifi-entry" onClick={showBuy} aria-label="Zynet Wi-Fi: buy a data package">
          <WifiBadge size={54} />
          <span className="stack" style={{ ["--gap" as any]: "0.2rem", textAlign: "left" }}>
            <span className="display" style={{ fontSize: "1.45rem", fontWeight: 600 }}>Zynet Wi-Fi</span>
            <span className="muted">Data from KSh 10. Pay with M-Pesa, get your code by SMS.</span>
          </span>
        </button>

        <HotspotSession mac={mac} onBuyMore={showBuy} />

        <SponsoredOffer onSent={(to) => { setSentTo(to); setOpen(true); setTab("code"); }} />

        {open && (
          <div ref={buyRef} className="stack">
            <div className="row" role="tablist">
              <button role="tab" aria-selected={tab === "buy"} className={`btn small ${tab === "buy" ? "" : "ghost"}`} onClick={() => setTab("buy")}>1. Buy a package</button>
              <button role="tab" aria-selected={tab === "code"} className={`btn small ${tab === "code" ? "" : "ghost"}`} onClick={() => setTab("code")}>2. Enter my code</button>
            </div>
            {tab === "buy" ? (
              <HotspotBuy onPaid={(to) => { setSentTo(to); setTab("code"); }} />
            ) : (
              <>
                {sentTo && <div className="alert ok">We've texted your code to {sentTo}. Enter it below.</div>}
                <CodeEntry mac={mac} loginUrl={login} dst={dst} initial={presetCode} />
              </>
            )}
          </div>
        )}
        <small>Zynet home customers get free hotspot roaming: open the Zynet app, then Hotspot Wi-Fi.</small>
      </div>
    </main>
  );
}

export default function Page() {
  return <Suspense><Portal /></Suspense>;
}
