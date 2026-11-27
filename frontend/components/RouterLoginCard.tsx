"use client";
import { useState } from "react";

const guides: [string, string[]][] = [
  ["MikroTik", [
    "Plug the cable from the outdoor unit's power adapter (PoE \"LAN\" port) into the router's ether1.",
    "Open Winbox or 192.168.88.1 and choose Quick Set. Mode: Home AP. Internet: PPPoE.",
    "Enter the username and password below, set the customer's Wi-Fi name and password, then Apply.",
    "Or paste the command below into New Terminal.",
  ]],
  ["TP-Link", [
    "Plug the outdoor unit's PoE \"LAN\" cable into the router's blue WAN/Internet port.",
    "Open tplinkwifi.net (or 192.168.0.1) and create the admin password.",
    "Quick Setup (or Advanced > Network > Internet): Connection type PPPoE. Enter the username and password below.",
    "Set the Wi-Fi name and password, then Save.",
  ]],
  ["Tenda", [
    "Plug the outdoor unit's PoE \"LAN\" cable into the WAN port.",
    "Open 192.168.0.1 (or tendawifi.com). Internet Settings: ISP type PPPoE.",
    "Enter the username and password below, set the Wi-Fi name and password, then Connect / OK.",
  ]],
  ["Huawei / ZTE", [
    "Plug the outdoor unit's PoE \"LAN\" cable into the WAN port.",
    "Open 192.168.3.1 (Huawei) or 192.168.1.1 (ZTE) and sign in with the password on the router's label.",
    "Internet / WAN: Route mode, connection type PPPoE. Enter the username and password below. Save.",
    "Set the Wi-Fi name and password under Wi-Fi settings.",
  ]],
  ["Other", [
    "Plug the outdoor unit's PoE \"LAN\" cable into the router's WAN / Internet port.",
    "In the router's settings find Internet, WAN or Network, and choose PPPoE (sometimes \"DSL\" or \"Dial-up\").",
    "Enter the username and password below. If there's an MTU box, use 1480. Save and wait a minute.",
  ]],
];

/** What the technician needs to connect the customer's home router: their network sign-in, and steps per brand. */
export default function RouterLoginCard({ login }: { login: { username: string; password: string; plan: string; speed: string; status: string } }) {
  const [show, setShow] = useState(false);
  const [brand, setBrand] = useState(0);
  const [copied, setCopied] = useState("");
  const copy = (label: string, text: string) => { navigator.clipboard?.writeText(text); setCopied(label); setTimeout(() => setCopied(""), 1400); };
  const mikrotik = `/interface pppoe-client add name=zynet interface=ether1 user="${login.username}" password="${login.password}" add-default-route=yes use-peer-dns=yes max-mtu=1480 max-mru=1480 disabled=no`;
  return (
    <div className="panel stack">
      <div className="row between"><strong>Set up the customer's router</strong><small className="muted">{login.plan}, {login.speed}</small></div>
      <div className="stack" style={{ ["--gap" as any]: "0.55rem" }}>
        <div className="login-row"><small className="muted">Connection type</small><strong className="login-val">PPPoE</strong></div>
        <div className="login-row">
          <small className="muted">Username</small>
          <div className="row between" style={{ flexWrap: "nowrap" }}>
            <code className="login-val">{login.username}</code>
            <button type="button" className="btn ghost small" onClick={() => copy("user", login.username)}>{copied === "user" ? "Copied" : "Copy"}</button>
          </div>
        </div>
        <div className="login-row">
          <small className="muted">Password</small>
          <div className="row between" style={{ flexWrap: "nowrap" }}>
            <code className="login-val">{show ? login.password : "•".repeat(Math.min(login.password.length, 12))}</code>
            <span className="row" style={{ gap: 6, flexWrap: "nowrap" }}>
              <button type="button" className="btn ghost small" onClick={() => setShow(!show)}>{show ? "Hide" : "Show"}</button>
              <button type="button" className="btn ghost small" onClick={() => copy("pass", login.password)}>{copied === "pass" ? "Copied" : "Copy"}</button>
            </span>
          </div>
        </div>
      </div>
      {login.status !== "active" && login.status !== "grace" && (
        <div className="alert">The internet switches on as soon as the customer has paid. Set the router up now; it connects by itself after payment.</div>
      )}
      <div className="tabs" role="tablist" aria-label="Router brand">
        {guides.map(([name], i) => <button type="button" key={name} role="tab" aria-selected={brand === i} className={`chip ${brand === i ? "on" : ""}`} onClick={() => setBrand(i)}>{name}</button>)}
      </div>
      <ol className="stack" style={{ margin: 0, paddingLeft: "1.2rem", ["--gap" as any]: "0.35rem" }}>{guides[brand][1].map((s, i) => <li key={i}>{s}</li>)}</ol>
      {brand === 0 && (
        <div className="stack" style={{ ["--gap" as any]: "0.35rem" }}>
          <div className="row between"><small className="muted">MikroTik terminal command</small>
            <button type="button" className="btn ghost small" onClick={() => copy("cmd", mikrotik)}>{copied === "cmd" ? "Copied" : "Copy command"}</button></div>
          <pre className="code-block" style={{ whiteSpace: "pre-wrap", wordBreak: "break-all" }}>{show ? mikrotik : mikrotik.replace(login.password, "••••••••")}</pre>
        </div>
      )}
      <small className="muted">Then use "Is the customer online?" below to confirm it connected at the right speed.</small>
    </div>
  );
}
