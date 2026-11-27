"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { session } from "@/lib/api";
import Logo from "./Logo";
import ThemeToggle from "./ThemeToggle";

export type Tab = { href: string; label: string; icon: React.ReactNode };

/** Phone-first app layout (agent and technician): top bar with the portal name, bottom tabs like a native app. */
export default function MobileShell({ title, tabs, children }: { title: string; tabs: Tab[]; children: React.ReactNode }) {
  const path = usePathname();
  const router = useRouter();
  const root = tabs[0].href;
  const active = (href: string) => (href === root ? path === root : path.startsWith(href));
  return (
    <div className="app-shell">
      <header className="app-top">
        <Link href={root} aria-label={`Zynet ${title} home`} style={{ textDecoration: "none" }} className="row">
          <Logo size={28} /><span className="portal-tag">{title}</span>
        </Link>
        <span className="row" style={{ gap: 8, flexWrap: "nowrap" }}>
          <ThemeToggle />
          <button className="btn ghost small" onClick={() => { session.clear(); router.push(root); window.location.reload(); }}>Sign out</button>
        </span>
      </header>
      <main className="app-main">{children}</main>
      <nav className="tabbar" aria-label="Main" style={{ gridTemplateColumns: `repeat(${tabs.length}, 1fr)` }}>
        {tabs.map((t) => (
          <Link key={t.href} href={t.href} aria-current={active(t.href) ? "page" : undefined}>{t.icon}<span>{t.label}</span></Link>
        ))}
      </nav>
    </div>
  );
}
