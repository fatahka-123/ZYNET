"use client";
import MobileShell from "@/components/MobileShell";
import PortalGate from "@/components/PortalGate";
import { IconHome, IconMore, IconPeople, IconRenew, IconWifi } from "@/components/Icons";

const tabs = [
  { href: "/agent", label: "Today", icon: <IconHome /> },
  { href: "/agent/sell", label: "Sell Wi-Fi", icon: <IconWifi /> },
  { href: "/agent/renew", label: "Renew", icon: <IconRenew /> },
  { href: "/agent/customers", label: "Customers", icon: <IconPeople /> },
  { href: "/agent/more", label: "More", icon: <IconMore /> },
];

export default function Layout({ children }: { children: React.ReactNode }) {
  return <PortalGate portal="agent"><MobileShell title="Agent" tabs={tabs}>{children}</MobileShell></PortalGate>;
}
