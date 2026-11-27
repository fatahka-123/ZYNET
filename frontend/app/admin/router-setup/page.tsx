"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { Spinner, useApi } from "@/components/ui";
import { api, session } from "@/lib/api";

const uplinks: Record<string, [string, string][]> = {
  core: [["ether1", "ether1 (Starlink, the default)"], ["sfp-sfpplus2", "sfp-sfpplus2 (second Starlink)"]],
  tower: [["vlan99-infra", "Uplink to the main router (automatic)"]],
  ap: [["", "Not needed"]],
};

const steps: Record<string, string[]> = {
  core: [
    "Connect your laptop to sfp-sfpplus11 (or by MAC address in Winbox) and keep that cable in while you work.",
    "Reset the router with no default configuration: System > Reset Configuration > tick \"No Default Configuration\" > Reset.",
    "Open Winbox again, go to Files and drag in the file you downloaded.",
    "Open New Terminal and type the /import line shown at the top of the file, then press Enter.",
    "On the Zynet server, add the WireGuard peer shown below. The router connects to Zynet within a minute.",
    "Back here, the site turns Online in Sites & outages. Delete the file from the router's Files (it contains secrets).",
  ],
  tower: [
    "Plug the tower router's ether1 into a trunk port on the main router (sfp-sfpplus1, 3, 4 or 5).",
    "Reset it with no default configuration, then in Winbox drag the file into Files.",
    "New Terminal: type the /import line from the top of the file. Customer antennas go on ether2 to ether4, a hotspot access point on ether5.",
    "Within a minute this tower shows Online in Sites & outages, and its customers appear under Customer routers.",
  ],
  ap: [
    "This goes on the MikroTik access point at the tower that customer antennas connect to (the sector).",
    "In Winbox drag the file into Files, then New Terminal: type the /import line from the top of the file.",
    "Every 2 minutes the AP reports each customer antenna's signal; weak ones show up in Customer routers.",
  ],
};

/** Download a ready-to-import configuration for each router, with every value already filled in. */
export default function RouterSetup() {
  const { data, loading } = useApi<any>("staff/router-setup/");
  const [siteId, setSiteId] = useState<number | null>(null);
  const [role, setRole] = useState("core");
  const [uplink, setUplink] = useState("ether1");
  const [peer, setPeer] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [copied, setCopied] = useState(false);
  const site = data?.sites.find((s: any) => s.id === siteId);

  useEffect(() => { if (data?.sites?.length && siteId === null) { setSiteId(data.sites[0].id); setRole(data.sites[0].default_role); } }, [data, siteId]);
  useEffect(() => { setUplink(uplinks[role][0][0]); setPeer(""); if (siteId && role === "core") api(`staff/router-setup/${siteId}/?part=peer`).then((r) => setPeer(r.peer)).catch(() => {}); }, [siteId, role]);

  async function download() {
    setBusy(true); setErr("");
    try {
      const r = await fetch(`/api/staff/router-setup/${siteId}/?role=${role}&uplink=${encodeURIComponent(uplink)}`, { headers: { Authorization: `Token ${session.token()}` } });
      if (!r.ok) throw new Error("The file couldn't be made. Try again.");
      const name = (r.headers.get("Content-Disposition") || "").match(/filename="([^"]+)"/)?.[1] || "zynet-router.rsc";
      const a = document.createElement("a"); a.href = URL.createObjectURL(await r.blob()); a.download = name; a.click(); URL.revokeObjectURL(a.href);
    } catch (e: any) { setErr(e.message); } finally { setBusy(false); }
  }

  if (loading || !data) return <Spinner />;
  if (!data.sites.length) return (
    <div className="stack"><h1 style={{ fontSize: "1.9rem" }}>Router setup</h1>
      <div className="alert">Add your main router and towers as sites first: <Link href="/admin/network">Sites & outages</Link>.</div></div>
  );
  const ready = site?.readiness[role] || [];
  const missing = ready.filter((x: any) => !x.ok);

  return (
    <div className="stack" style={{ ["--gap" as any]: "1.3rem", maxWidth: 920 }}>
      <h1 style={{ fontSize: "1.9rem", margin: 0 }}>Router setup</h1>
      <p className="muted" style={{ margin: 0 }}>Pick a router and download its configuration. Every value (site token, keys, passwords, server address, Wi-Fi login pages) is already filled in, so it's one file to drag into Winbox. Customer routers in homes are set up by the technician from their job in the technician app.</p>
      <div className="panel grid" style={{ ["--min" as any]: "220px" }}>
        <label className="field"><span>Site</span>
          <select value={siteId ?? ""} onChange={(e) => { const s = data.sites.find((x: any) => x.id === Number(e.target.value)); setSiteId(s.id); setRole(s.default_role); }}>
            {data.sites.map((s: any) => <option key={s.id} value={s.id}>{s.name} ({s.kind})</option>)}
          </select></label>
        <label className="field"><span>Which router</span>
          <select value={role} onChange={(e) => setRole(e.target.value)}>{Object.entries(data.roles).map(([k, l]) => <option key={k} value={k}>{l as string}</option>)}</select></label>
        {role === "core" && <label className="field"><span>Measure traffic on</span>
          <select value={uplink} onChange={(e) => setUplink(e.target.value)}>{uplinks.core.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></label>}
      </div>

      <section className="panel stack" style={{ ["--gap" as any]: "0.5rem" }}>
        <strong>What's filled in</strong>
        {ready.map((x: any, i: number) => (
          <div key={i} className="row" style={{ alignItems: "start", flexWrap: "nowrap" }}>
            <span className={`pill ${x.ok ? "ok" : "warn"}`} style={{ flex: "none" }}>{x.ok ? "Ready" : "Needed"}</span>
            <span>{x.label}{!x.ok && x.help ? <><br /><small className="muted">{x.help}</small></> : null}</span>
          </div>
        ))}
        {missing.length > 0 && <small className="muted">You can still download now: anything missing is marked CHANGE_ME at the top of the file. Set it on the server and download again for a complete file.</small>}
      </section>

      <div className="row">
        <button className="btn accent" onClick={download} disabled={busy || !siteId}>{busy ? "Preparing…" : `Download ${data.roles[role]} file`}</button>
        <small className="muted">The file contains passwords and keys. Keep it private and delete it from the router after importing.</small>
      </div>
      {err && <div className="alert bad">{err}</div>}

      <section className="panel stack">
        <strong>How to load it</strong>
        <ol className="stack" style={{ margin: 0, paddingLeft: "1.2rem", ["--gap" as any]: "0.45rem" }}>{steps[role].map((s, i) => <li key={i}>{s}</li>)}</ol>
      </section>

      {role === "core" && peer && (
        <section className="panel stack">
          <div className="row between"><strong>Add on the Zynet server (WireGuard)</strong>
            <button className="btn ghost small" onClick={() => { navigator.clipboard?.writeText(peer); setCopied(true); setTimeout(() => setCopied(false), 1500); }}>{copied ? "Copied" : "Copy"}</button></div>
          <pre className="code-block" tabIndex={0} aria-label="WireGuard peer settings">{peer}</pre>
          <small className="muted">Add this to the server's WireGuard config (usually /etc/wireguard/wg0.conf) and run <code>wg syncconf wg0 &lt;(wg-quick strip wg0)</code>. The server itself uses 10.255.0.2.</small>
        </section>
      )}
      <small className="muted">Routers report to <strong>{data.public_url}</strong>. Check a site's status any time in <Link href="/admin/network">Sites & outages</Link>.</small>
    </div>
  );
}
