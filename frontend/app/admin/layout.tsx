"use client";
import { useEffect, useState } from "react";
import StaffShell from "@/components/StaffShell";
import { api } from "@/lib/api";

const links: [string, string][] = [
  ["#monitor", "Monitor"],
  ["/admin", "Overview"], ["/admin/noc", "Live network"], ["/admin/alerts", "Alerts"],
  ["#customers", "Customers"],
  ["/admin/customers", "Customers"], ["/admin/payments", "Payments"], ["/admin/tickets", "Support"],
  ["/admin/pauses", "Pause requests"], ["/admin/demand", "Coverage demand"],
  ["#network", "Network"],
  ["/admin/network", "Sites & outages"], ["/admin/jobs", "Field jobs"], ["/admin/qr", "QR posters"],
  ["#people", "People"],
  ["/admin/team", "Team"], ["/admin/agents", "Agents"],
  ["#business", "Business"],
  ["/admin/catalogue", "Plans, coupons, vouchers"], ["/admin/sponsors", "Sponsored Wi-Fi"], ["/admin/equipment", "Equipment instalments"], ["/admin/analytics", "Analytics"], ["/admin/audit", "Audit log"], ["/admin/settings", "Settings"],
];

export default function Layout({ children }: { children: React.ReactNode }) {
  const [badges, setBadges] = useState<Record<string, { n: number; tone?: string }>>({});
  useEffect(() => {
    let alive = true;
    const load = () => api("staff/dashboard/").then((d) => alive && setBadges({
      "/admin/alerts": { n: d.alerts?.open || 0, tone: d.alerts?.critical ? "bad" : "" },
      "/admin/payments": { n: d.unmatched_payments },
      "/admin/tickets": { n: d.open_tickets },
      "/admin/pauses": { n: d.pause_requests },
    })).catch(() => {});
    load();
    const t = setInterval(load, 30000);
    return () => { alive = false; clearInterval(t); };
  }, []);
  return <StaffShell links={links} roles={["admin", "support", "finance"]} badges={badges}>{children}</StaffShell>;
}
