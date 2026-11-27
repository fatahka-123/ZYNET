"use client";
import { createContext, useContext, useEffect, useState } from "react";

type Lang = "en" | "sw";
const dict: Record<string, { en: string; sw: string }> = {
  home: { en: "Home", sw: "Nyumbani" },
  pay: { en: "Pay", sw: "Lipa" },
  plans: { en: "Plans", sw: "Vifurushi" },
  help: { en: "Help", sw: "Msaada" },
  more: { en: "More", sw: "Zaidi" },
  renew: { en: "Renew now", sw: "Lipia sasa" },
  online: { en: "You're online", sw: "Uko mtandaoni" },
  offline: { en: "You're offline", sw: "Hauko mtandaoni" },
  wallet: { en: "Wallet", sw: "Salio" },
  usage: { en: "Usage", sw: "Matumizi" },
  doctor: { en: "Diagnose my internet", sw: "Pima mtandao wangu" },
  chat: { en: "Chat with Zyra", sw: "Ongea na Zyra" },
  report: { en: "Report a problem", sw: "Ripoti tatizo" },
  rewards: { en: "Rewards", sw: "Zawadi" },
  receipts: { en: "Receipts", sw: "Risiti" },
  settings: { en: "Settings", sw: "Mipangilio" },
  hotspot: { en: "Hotspot Wi-Fi", sw: "Wi-Fi ya hotspot" },
  family: { en: "Family & Wi-Fi", sw: "Familia na Wi-Fi" },
  signin: { en: "Sign in", sw: "Ingia" },
  signout: { en: "Sign out", sw: "Toka" },
  phone: { en: "Phone number", sw: "Nambari ya simu" },
  password: { en: "Password", sw: "Nenosiri" },
  until: { en: "until", sw: "hadi" },
  borrow: { en: "Borrow a day", sw: "Kopa siku moja" },
  upgrade: { en: "Upgrade", sw: "Ongeza kasi" },
  send: { en: "Send", sw: "Tuma" },
};

const Ctx = createContext<{ lang: Lang; setLang: (l: Lang) => void; t: (k: string) => string }>({
  lang: "en",
  setLang: () => {},
  t: (k) => k,
});

export function I18nProvider({ children }: { children: React.ReactNode }) {
  const [lang, setLangState] = useState<Lang>("en");
  useEffect(() => {
    const saved = window.localStorage.getItem("zynet.lang") as Lang | null;
    if (saved === "sw" || saved === "en") setLangState(saved);
  }, []);
  const setLang = (l: Lang) => {
    setLangState(l);
    window.localStorage.setItem("zynet.lang", l);
    document.documentElement.lang = l;
  };
  const t = (k: string) => dict[k]?.[lang] ?? k;
  return <Ctx.Provider value={{ lang, setLang, t }}>{children}</Ctx.Provider>;
}

export const useI18n = () => useContext(Ctx);
