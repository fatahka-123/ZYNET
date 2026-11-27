import Link from "next/link";
import Logo from "./Logo";
import SiteSettings from "./SiteSettings";
import ThemeToggle from "./ThemeToggle";

export function SiteHeader() {
  return (
    <header className="site-header">
      <nav className="wrap">
        <Link href="/" aria-label="Zynet home" style={{ textDecoration: "none" }}><Logo /></Link>
        <div className="site-nav-links">
          <Link className="link" href="/plans">Plans</Link>
          <Link className="link" href="/coverage">Coverage</Link>
          <Link className="link" href="/hotspots">Hotspots</Link>
          <Link className="link" href="/business">Business</Link>
          <Link className="link" href="/status">Status</Link>
          <ThemeToggle />
          <SiteSettings />
          <Link className="btn ghost small" href="/login">Sign in</Link>
          <Link className="btn small" href="/join">Get Zynet</Link>
        </div>
      </nav>
    </header>
  );
}

export function SiteFooter() {
  return (
    <footer className="site-footer">
      <div className="wrap grid" style={{ ["--min" as any]: "180px" }}>
        <div className="stack" style={{ ["--gap" as any]: "0.5rem" }}>
          <Logo tagline />
          <span>Powering a Connected World</span>
        </div>
        <div className="stack" style={{ ["--gap" as any]: "0.35rem" }}>
          <strong>Internet</strong>
          <Link href="/plans">Home plans</Link>
          <Link href="/hotspots">Hotspot Wi-Fi</Link>
          <Link href="/business">Business and landlords</Link>
        </div>
        <div className="stack" style={{ ["--gap" as any]: "0.35rem" }}>
          <strong>Pay and manage</strong>
          <Link href="/pay">Pay for someone</Link>
          <Link href="/customer">Customer app</Link>
          <span>Paybill: see the app for your account number</span>
        </div>
        <div className="stack" style={{ ["--gap" as any]: "0.35rem" }}>
          <strong>Help</strong>
          <Link href="/help">Help centre</Link>
          <Link href="/status">Network status</Link>
          <span>Dial the Zynet USSD code from any phone</span>
        </div>
      </div>
      <div className="wrap" style={{ marginTop: "2rem" }}>© {new Date().getFullYear()} Zynet. Licensed by the Communications Authority of Kenya (licence number to be added).</div>
    </footer>
  );
}

export default function SiteLayout({ children }: { children: React.ReactNode }) {
  return (
    <>
      <SiteHeader />
      <main>{children}</main>
      <SiteFooter />
    </>
  );
}
