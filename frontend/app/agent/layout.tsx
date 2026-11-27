"use client";
import StaffShell from "@/components/StaffShell";

const links: [string, string][] = [
  ["/agent", "Today"], ["/agent/sell", "Sell Wi-Fi"], ["/agent/renew", "Renew a customer"], ["/agent/signup", "Sign up a customer"],
  ["/agent/customers", "My customers"], ["/agent/statement", "Sales and commission"], ["/agent/float", "Top up float"], ["/agent/settings", "Settings"],
];

export default function Layout({ children }: { children: React.ReactNode }) {
  return <StaffShell links={links} roles={["agent"]}>{children}</StaffShell>;
}
