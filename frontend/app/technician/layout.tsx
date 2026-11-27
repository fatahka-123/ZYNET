"use client";
import MobileShell from "@/components/MobileShell";
import PortalGate from "@/components/PortalGate";
import { IconBox, IconJobs, IconTower, IconUser } from "@/components/Icons";

const tabs = [
  { href: "/technician", label: "Jobs", icon: <IconJobs /> },
  { href: "/technician/inventory", label: "Devices", icon: <IconBox /> },
  { href: "/technician/sites", label: "Sites", icon: <IconTower /> },
  { href: "/technician/settings", label: "Me", icon: <IconUser /> },
];

export default function Layout({ children }: { children: React.ReactNode }) {
  return <PortalGate portal="technician"><MobileShell title="Technician" tabs={tabs}>{children}</MobileShell></PortalGate>;
}
