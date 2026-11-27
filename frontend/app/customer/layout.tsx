"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useI18n } from "@/lib/i18n";
import Logo from "@/components/Logo";
import { MeProvider } from "@/components/MeContext";
import PortalGate from "@/components/PortalGate";
import ThemeToggle from "@/components/ThemeToggle";
import { api } from "@/lib/api";
import { IconHelp, IconHome, IconMore, IconPay, IconPlans } from "@/components/Icons";

export default function CustomerLayout({ children }: { children: React.ReactNode }) {
  return <PortalGate portal="customer"><CustomerShell>{children}</CustomerShell></PortalGate>;
}

function CustomerShell({ children }: { children: React.ReactNode }) {
  const path = usePathname();
  const { t, lang, setLang } = useI18n();
  const tabs = [
    { href: "/customer", label: t("home"), icon: <IconHome /> },
    { href: "/customer/pay", label: t("pay"), icon: <IconPay /> },
    { href: "/customer/plans", label: t("plans"), icon: <IconPlans /> },
    { href: "/customer/support", label: t("help"), icon: <IconHelp /> },
    { href: "/customer/more", label: t("more"), icon: <IconMore /> },
  ];
  const active = (href: string) => (href === "/customer" ? path === "/customer" : path.startsWith(href));
  return (
    <MeProvider>
      <div className="app-shell">
        <header className="app-top">
          <Link href="/customer" aria-label="Zynet home" style={{ textDecoration: "none" }}><Logo size={30} /></Link>
          <span className="row" style={{ gap: 8 }}>
            <ThemeToggle onChange={(theme) => api("me/", { method: "PATCH", body: { theme } }).catch(() => {})} />
            <button className="btn ghost small" onClick={() => setLang(lang === "en" ? "sw" : "en")} aria-label="Change language">
              {lang === "en" ? "Kiswahili" : "English"}
            </button>
            <Link className="btn ghost small" href="/customer/settings" aria-label={t("settings")}>
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true"><circle cx="12" cy="12" r="3" /><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z" /></svg>
            </Link>
          </span>
        </header>
        <main className="app-main">{children}</main>
        <nav className="tabbar" aria-label="Main">
          {tabs.map((tab) => (
            <Link key={tab.href} href={tab.href} aria-current={active(tab.href) ? "page" : undefined}>
              {tab.icon}<span>{tab.label}</span>
            </Link>
          ))}
        </nav>
      </div>
    </MeProvider>
  );
}
