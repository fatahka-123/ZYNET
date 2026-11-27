"use client";
import StaffShell from "@/components/StaffShell";

const links: [string, string][] = [["/tech", "My jobs"], ["/tech/inventory", "Inventory"], ["/tech/sites", "Site checks"]];

export default function Layout({ children }: { children: React.ReactNode }) {
  return <StaffShell links={links} roles={["technician", "admin"]}>{children}</StaffShell>;
}
