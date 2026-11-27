import Link from "next/link";
import SignalHero from "@/components/SignalHero";
import PlansGrid from "@/components/PlansGrid";

export default function Home() {
  return (
    <>
      <section className="wrap hero">
        <div className="stack" style={{ ["--gap" as any]: "1.25rem" }}>
          <h1>Fast home internet, switched on the moment you pay.</h1>
          <p className="lede">Zynet brings fast, unlimited internet to your home over our own local network. Pay with M-Pesa or your bank, and you're online in seconds. No queues, no calls.</p>
          <div className="row">
            <Link className="btn accent" href="/coverage">Check my coverage</Link>
            <Link className="btn ghost" href="/plans">See plans</Link>
          </div>
          <small>Already a customer? <Link href="/login">Sign in</Link> or <Link href="/pay">pay for someone</Link>.</small>
        </div>
        <SignalHero />
      </section>

      <section className="section" style={{ background: "var(--surface)" }}>
        <div className="wrap grid" style={{ ["--min" as any]: "250px", gap: "2rem" }}>
          <div>
            <h3>Pay any way, online in seconds</h3>
            <p className="muted">M-Pesa, Paybill, your bank app or a card. We recognise your payment and switch your line on automatically, even when a relative pays for you.</p>
          </div>
          <div>
            <h3>We tell you before you run out</h3>
            <p className="muted">A reminder two days before your renewal date, and a one-tap renew. Low on cash? Borrow a day and pay later.</p>
          </div>
          <div>
            <h3>Fair when things go wrong</h3>
            <p className="muted">If an outage lasts over an hour, the lost time is added back to your plan automatically. You don't need to ask.</p>
          </div>
          <div>
            <h3>Help that knows your connection</h3>
            <p className="muted">One tap checks your account, our tower and our internet link. Zyra, our assistant, answers in English or Kiswahili, any time.</p>
          </div>
        </div>
      </section>

      <section className="section wrap">
        <h2>Home plans</h2>
        <p className="muted">Unlimited data. Pay daily, weekly or monthly; upgrade any time and only pay the difference.</p>
        <PlansGrid />
      </section>

      <section className="section" style={{ background: "var(--primary)", color: "var(--on-primary)" }}>
        <div className="wrap row between" style={{ gap: "2rem" }}>
          <div style={{ maxWidth: 560 }}>
            <h2>Out and about? Use Zynet hotspots.</h2>
            <p style={{ opacity: 0.85 }}>Join the Zynet Wi-Fi, tap a data package from KSh 10, pay with M-Pesa, enter the code we text you, and browse. Home subscribers roam free.</p>
          </div>
          <Link className="btn accent" href="/hotspots">Find a hotspot</Link>
        </div>
      </section>
    </>
  );
}
