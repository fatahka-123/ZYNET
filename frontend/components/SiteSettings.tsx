"use client";
import { useEffect, useState } from "react";
import { useI18n } from "@/lib/i18n";
import { THEMES, applyTheme } from "@/lib/theme";
import { Sheet } from "./ui";

/** Website settings: colour theme and language, remembered on this device. */
export default function SiteSettings() {
  const { lang, setLang } = useI18n();
  const [open, setOpen] = useState(false);
  const [theme, setTheme] = useState("auto");
  useEffect(() => { try { setTheme(localStorage.getItem("zynet.theme") || "auto"); } catch {} }, [open]);
  return (
    <>
      <button className="btn ghost small" onClick={() => setOpen(true)} aria-label="Settings">
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true">
          <circle cx="12" cy="12" r="3" /><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z" />
        </svg>
      </button>
      <Sheet open={open} onClose={() => setOpen(false)} title="Settings">
        <div className="stack" style={{ ["--gap" as any]: "1.25rem" }}>
          <div className="stack" style={{ ["--gap" as any]: "0.6rem" }}>
            <strong>Colour theme</strong>
            <div className="row">
              {THEMES.map((t) => (
                <button key={t.id} className={`choice ${theme === t.id ? "on" : ""}`} aria-pressed={theme === t.id}
                  onClick={() => { applyTheme(t.id); setTheme(t.id); }}>
                  <span style={{ width: 14, height: 14, borderRadius: 4, background: t.swatch[1], border: "1px solid var(--line)" }} />{t.name}
                </button>
              ))}
            </div>
          </div>
          <div className="stack" style={{ ["--gap" as any]: "0.6rem" }}>
            <strong>Language</strong>
            <div className="row">
              <button className={`choice ${lang === "en" ? "on" : ""}`} aria-pressed={lang === "en"} onClick={() => setLang("en")}>English</button>
              <button className={`choice ${lang === "sw" ? "on" : ""}`} aria-pressed={lang === "sw"} onClick={() => setLang("sw")}>Kiswahili</button>
            </div>
          </div>
          <small>Customers: sign in to manage your account, password and alerts in the app's Settings.</small>
        </div>
      </Sheet>
    </>
  );
}
