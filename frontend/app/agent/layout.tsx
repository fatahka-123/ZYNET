"use client";
import StaffShell from "@/components/StaffShell";

export default function Layout({ children }: { children: React.ReactNode }) {
  return <StaffShell links={[["/agent", "Sell and renew"]]} roles={["agent"]}>{children}</StaffShell>;
}
