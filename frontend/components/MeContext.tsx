"use client";
import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api } from "@/lib/api";
import { applyTheme } from "@/lib/theme";

export type Me = {
  account_number: string; full_name: string; phone: string; email: string; wallet_balance: string; auto_renew: boolean;
  theme: string; language: string; reminder_channels: string[]; referral_code: string; safe_browsing: boolean;
  marketing_consent: boolean; diagnostics_consent: boolean; site: string | null;
  subscription: null | { plan: string; plan_name: string; download_mbps: number; status: string; expires_at: string | null;
    scheduled_plan: string | null; pppoe_username: string; paused_until: string | null; price: string };
  how_to_pay: { paybill: string; account: string };
};

const Ctx = createContext<{ me: Me | null; reload: () => Promise<void> }>({ me: null, reload: async () => {} });

export function MeProvider({ children }: { children: React.ReactNode }) {
  const [me, setMe] = useState<Me | null>(null);
  const reload = useCallback(async () => {
    const m = await api<Me>("me/");
    setMe(m);
    if (m.theme && window.localStorage.getItem("zynet.theme") !== m.theme) applyTheme(m.theme);
  }, []);
  useEffect(() => { reload().catch(() => {}); }, [reload]);
  return <Ctx.Provider value={{ me, reload }}>{children}</Ctx.Provider>;
}
export const useMe = () => useContext(Ctx);
