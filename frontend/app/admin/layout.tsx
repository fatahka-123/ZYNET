"use client";
import { useEffect, useState } from "react";
import AdminSearch from "@/components/AdminSearch";
import PortalGate from "@/components/PortalGate";
import StaffShell from "@/components/StaffShell";
import { api } from "@/lib/api";

const links: [string, string][] = [
  ["#monitor", "Monitor"],
  ["/admin", "Overview"], ["/admin/noc", "Live network"], ["/admin/alerts", "Alerts"],
  ["#customers", "Customers"],
  ["/admin/customers", "Customers"], ["/admin/payments", "Payments"], ["/admin/claims", "Bank claims"], ["/admin/tickets", "Support"],
  ["/admin/messages", "Messages"], ["/admin/pauses", "Pause requests"], ["/admin/demand", "Coverage demand"],
  ["#hotspot", "Hotspot"],
  ["/admin/wifi", "Wi-Fi codes"], ["/admin/sponsors", "Sponsored Wi-Fi"], ["/admin/qr", "QR posters"],
  ["#network", "Network"],
  ["/admin/routers", "Customer routers"], ["/admin/network", "Sites & outages"], ["/admin/router-setup", "Router setup"], ["/admin/jobs", "Field jobs"],
  ["#people", "People"],
  ["/admin/team", "Team"], ["/admin/agents", "Agents"],
  ["#business", "Business"],
  ["/admin/catalogue", "Plans, coupons, vouchers"], ["/admin/equipment", "Equipment instalments"], ["/admin/analytics", "Analytics"],
  ["/admin/reports", "Reports"], ["/admin/audit", "Audit log"], ["/admin/settings", "Settings"],
];

function AdminShell({ children }: { children: React.ReactNode }) {
  const [badges, setBadges] = useState<Record<string, { n: number; tone?: string }>>({});
  useEffect(() => {
    let alive = true;
    const load = () => api("staff/dashboard/").then((d) => alive && setBadges({
      "/admin/alerts": { n: d.alerts?.open || 0, tone: d.alerts?.critical ? "bad" : "" },
      "/admin/payments": { n: d.unmatched_payments },
      "/admin/claims": { n: d.pending_claims || 0 },
      "/admin/routers": { n: (d.routers?.offline || 0) + (d.routers?.unstable || 0), tone: d.routers?.offline ? "bad" : "" },
      "/admin/tickets": { n: d.open_tickets },
      "/admin/pauses": { n: d.pause_requests },
    })).catch(() => {});
    load();
    const t = setInterval(load, 30000);
    return () => { alive = false; clearInterval(t); };
  }, []);
  return <StaffShell links={links} badges={badges} top={<AdminSearch />}>{children}</StaffShell>;
}

export default function Layout({ children }: { children: React.ReactNode }) {
  return <PortalGate portal="admin"><AdminShell>{children}</AdminShell></PortalGate>;
}
