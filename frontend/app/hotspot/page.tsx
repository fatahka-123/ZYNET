"use client";
import { Suspense, useState } from "react";
import { useSearchParams } from "next/navigation";
import HotspotBuy from "@/components/HotspotBuy";
import Logo from "@/components/Logo";
import { api } from "@/lib/api";

/** Captive portal shown when someone joins a Zynet hotspot (MikroTik login.html redirects here). */
function Portal() {
  const q = useSearchParams();
  const mac = q.get("mac") || "";
  const login = q.get("login") || "";
  const dst = q.get("dst") || "https://zynet.co.ke";
  const [tab, setTab] = useState<"buy" | "code">("buy");
  const [code, setCode] = useState("");
  const [err, setErr] = useState("");

  async function useCode(e: React.FormEvent) {
    e.preventDefault(); setErr("");
    try {
      await api("hotspot/login/", { body: { code, mac } });
      if (login) (document.getElementById("mt-login") as HTMLFormElement).submit();
    } catch (e: any) { setErr(e.message); }
  }
  const clean = code.trim().toUpperCase().replace(/[\s-]/g, "");

  return (
    <main className="narrow section stack" style={{ paddingTop: "2rem" }}>
      <Logo tagline />
      <h1 style={{ fontSize: "1.9rem" }}>Get online with Zynet Wi-Fi</h1>
      <div className="row" role="tablist">
        <button role="tab" aria-selected={tab === "buy"} className={`btn small ${tab === "buy" ? "" : "ghost"}`} onClick={() => setTab("buy")}>Buy with M-Pesa</button>
        <button role="tab" aria-selected={tab === "code"} className={`btn small ${tab === "code" ? "" : "ghost"}`} onClick={() => setTab("code")}>I have a code</button>
      </div>
      {tab === "buy" ? <HotspotBuy mac={mac} loginUrl={login} dst={dst} /> : (
        <form className="stack" onSubmit={useCode}>
          <label className="field"><span>Wi-Fi code</span><input required autoCapitalize="characters" value={code} onChange={(e) => setCode(e.target.value)} placeholder="10 letters and numbers" /></label>
          {err && <div className="alert bad">{err}</div>}
          <button className="btn gold block">Connect</button>
        </form>
      )}
      <form id="mt-login" method="post" action={login || "#"} hidden>
        <input name="username" value={clean} readOnly /><input name="password" value={clean} readOnly /><input name="dst" value={dst} readOnly />
      </form>
      <small>Zynet home customers: your plan includes free hotspot roaming. Sign in to the app to get your code.</small>
    </main>
  );
}

export default function Page() {
  return <Suspense><Portal /></Suspense>;
}
