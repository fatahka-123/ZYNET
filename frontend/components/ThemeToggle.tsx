"use client";
import { useEffect, useState } from "react";
import { applyTheme } from "@/lib/theme";

const LIGHT = "daylight", DARK = "midnight";
const darkThemes = new Set(["midnight", "high_contrast"]);

function isDarkNow() {
  const t = document.documentElement.getAttribute("data-theme");
  if (t) return darkThemes.has(t);
  return window.matchMedia("(prefers-color-scheme: dark)").matches;
}

/** One tap between light and dark, in the top-right corner of every app. More colour themes are in Settings. */
export default function ThemeToggle({ onChange, className = "btn ghost small" }: { onChange?: (theme: string) => void; className?: string }) {
  const [dark, setDark] = useState<boolean | null>(null);
  useEffect(() => {
    setDark(isDarkNow());
    const mq = window.matchMedia("(prefers-color-scheme: dark)");
    const follow = () => setDark(isDarkNow());
    mq.addEventListener("change", follow);
    const obs = new MutationObserver(follow);
    obs.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
    return () => { mq.removeEventListener("change", follow); obs.disconnect(); };
  }, []);
  const toggle = () => {
    const next = isDarkNow() ? LIGHT : DARK;
    applyTheme(next);
    setDark(next === DARK);
    onChange?.(next);
  };
  const label = dark ? "Switch to light mode" : "Switch to dark mode";
  return (
    <button type="button" className={`${className} theme-toggle`} onClick={toggle} aria-label={label} title={label}>
      {dark === null ? <span style={{ width: 18, height: 18 }} /> : dark ? (
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true"><circle cx="12" cy="12" r="4.5" /><path d="M12 2v2.5M12 19.5V22M4.2 4.2l1.8 1.8M18 18l1.8 1.8M2 12h2.5M19.5 12H22M4.2 19.8 6 18M18 6l1.8-1.8" /></svg>
      ) : (
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M20.5 14.5A8.5 8.5 0 1 1 9.5 3.5a7 7 0 0 0 11 11z" /></svg>
      )}
    </button>
  );
}
