"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { session } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import Logo from "@/components/Logo";
import { MeProvider } from "@/components/MeContext";
import { IconHelp, IconHome, IconMore, IconPay, IconPlans } from "@/components/Icons";

export default function CustomerLayout({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const path = usePathname();
  const { t, lang, setLang } = useI18n();
  const [ok, setOk] = useState(false);
  useEffect(() => {
    if (!session.token()) router.replace("/login");
    else if (session.role() !== "customer") router.replace(session.role() === "technician" ? "/tech" : session.role() === "agent" ? "/agent" : "/admin");
    else setOk(true);
  }, [router]);
  if (!ok) return null;
  const tabs = [
    { href: "/app", label: t("home"), icon: <IconHome /> },
    { href: "/app/pay", label: t("pay"), icon: <IconPay /> },
    { href: "/app/plans", label: t("plans"), icon: <IconPlans /> },
    { href: "/app/support", label: t("help"), icon: <IconHelp /> },
    { href: "/app/more", label: t("more"), icon: <IconMore /> },
  ];
  const active = (href: string) => (href === "/app" ? path === "/app" : path.startsWith(href));
  return (
    <MeProvider>
      <div className="app-shell">
        <header className="app-top">
          <Link href="/app" aria-label="Zynet home" style={{ textDecoration: "none" }}><Logo size={30} /></Link>
          <button className="btn ghost small" onClick={() => setLang(lang === "en" ? "sw" : "en")} aria-label="Change language">
            {lang === "en" ? "Kiswahili" : "English"}
          </button>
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
