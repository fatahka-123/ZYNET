"use client";
import Link from "next/link";
import { useI18n } from "@/lib/i18n";

export default function More() {
  const { t } = useI18n();
  const items = [
    ["/app/usage", t("usage")], ["/app/hotspot", t("hotspot")], ["/app/rewards", t("rewards")], ["/app/family", t("family")],
    ["/app/receipts", t("receipts")], ["/app/equipment", "My equipment"], ["/app/chat", t("chat")], ["/app/doctor", t("doctor")], ["/status", "Network status"],
    ["/pay", "Pay for someone"], ["/help", "Help centre"], ["/app/settings", t("settings")],
  ];
  return (
    <div className="stack">
      <h1 style={{ fontSize: "1.8rem" }}>{t("more")}</h1>
      <div className="panel" style={{ padding: 0 }}>
        {items.map(([href, label]) => <Link key={href} className="list-link" href={href}><span>{label}</span><span aria-hidden>›</span></Link>)}
      </div>
    </div>
  );
}
