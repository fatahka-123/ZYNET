"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { session } from "@/lib/api";
import Logo from "./Logo";

/** Sidebar shell for staff apps. A link whose href starts with "#" is a group heading. */
export default function StaffShell({ links, roles, badges = {}, children }:
  { links: [string, string][]; roles: string[]; badges?: Record<string, { n: number; tone?: string }>; children: React.ReactNode }) {
  const router = useRouter();
  const path = usePathname();
  const [ok, setOk] = useState(false);
  useEffect(() => {
    const role = session.role();
    if (!session.token() || !role) router.replace("/login");
    else if (!roles.includes(role) && role !== "owner") router.replace(role === "customer" ? "/app" : "/login");
    else setOk(true);
  }, [router, roles]);
  if (!ok) return null;
  const first = links.find(([h]) => !h.startsWith("#"))?.[0];
  return (
    <div className="staff">
      <aside aria-label="Sections">
        <div className="brand" style={{ padding: "0.3rem 0.6rem 1rem" }}><Logo light size={28} /></div>
        {links.map(([href, label]) => href.startsWith("#") ? (
          <div key={href} className="nav-group">{label}</div>
        ) : (
          <Link key={href} href={href} aria-current={(href === first ? path === href : path.startsWith(href)) ? "page" : undefined}>
            <span>{label}</span>
            {badges[href]?.n ? <span className={`nav-badge ${badges[href].tone || ""}`} aria-label={`${badges[href].n} new`}>{badges[href].n}</span> : null}
          </Link>
        ))}
        <a href="#" onClick={(e) => { e.preventDefault(); session.clear(); router.push("/login"); }}>Sign out</a>
      </aside>
      <main>{children}</main>
    </div>
  );
}
