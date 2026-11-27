"use client";
import StaffShell from "@/components/StaffShell";

export default function Layout({ children }: { children: React.ReactNode }) {
  return <StaffShell links={[["/agent", "Sell and renew"], ["/agent/settings", "Settings"]]} roles={["agent"]}>{children}</StaffShell>;
}
