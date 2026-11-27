"use client";
import StaffShell from "@/components/StaffShell";

const links: [string, string][] = [
  ["/admin", "Overview"], ["/admin/customers", "Customers"], ["/admin/payments", "Payments"], ["/admin/tickets", "Support"], ["/admin/pauses", "Pause requests"],
  ["/admin/network", "Network & outages"], ["/admin/jobs", "Field jobs"], ["/admin/catalogue", "Plans, coupons, vouchers"], ["/admin/qr", "QR posters"],
  ["/admin/agents", "Agents"], ["/admin/analytics", "Analytics"], ["/admin/audit", "Audit log"], ["/admin/settings", "Settings"],
];

export default function Layout({ children }: { children: React.ReactNode }) {
  return <StaffShell links={links} roles={["admin", "support", "finance"]}>{children}</StaffShell>;
}
