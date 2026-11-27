export const ksh = (n: number | string | null | undefined) =>
  `KSh ${Number(n || 0).toLocaleString("en-KE", { maximumFractionDigits: 0 })}`;

export const dateTime = (s?: string | null) =>
  s ? new Date(s).toLocaleString("en-KE", { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }) : "—";

// A plain date ("2026-11-27") is read as local noon so it never shifts a day across time zones.
const asDate = (s: string) => new Date(/^\d{4}-\d{2}-\d{2}$/.test(s) ? `${s}T12:00:00` : s);

export const date = (s?: string | null) =>
  s ? asDate(s).toLocaleDateString("en-KE", { day: "numeric", month: "short", year: "numeric" }) : "—";

export function timeLeft(s?: string | null) {
  if (!s) return { days: 0, hours: 0, text: "No active plan", fraction: 0 };
  const ms = new Date(s).getTime() - Date.now();
  if (ms <= 0) return { days: 0, hours: 0, text: "Expired", fraction: 0 };
  const days = Math.floor(ms / 864e5);
  const hours = Math.floor((ms % 864e5) / 36e5);
  return { days, hours, text: days ? `${days} day${days > 1 ? "s" : ""} ${hours} h left` : `${hours} h left`, fraction: Math.min(1, ms / (30 * 864e5)) };
}

export const statusLabel: Record<string, string> = {
  active: "Online",
  grace: "Grace period",
  expired: "Expired",
  pending: "Awaiting payment",
  suspended: "Suspended",
  paused: "Paused",
};
