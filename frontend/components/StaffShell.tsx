"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { session } from "@/lib/api";
import Logo from "./Logo";

export default function StaffShell({ links, roles, children }: { links: [string, string][]; roles: string[]; children: React.ReactNode }) {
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
  return (
    <div className="staff">
      <aside aria-label="Sections">
        <div className="brand" style={{ padding: "0.3rem 0.6rem 1.2rem" }}><Logo light size={28} /></div>
        {links.map(([href, label]) => (
          <Link key={href} href={href} aria-current={(href === links[0][0] ? path === href : path.startsWith(href)) ? "page" : undefined}>{label}</Link>
        ))}
        <a href="#" onClick={(e) => { e.preventDefault(); session.clear(); router.push("/login"); }}>Sign out</a>
      </aside>
      <main>{children}</main>
    </div>
  );
}
