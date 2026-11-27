export const dataText = (mb?: number | null) =>
  mb == null ? "Unlimited data" : mb >= 1024 ? `${(mb / 1024).toFixed(mb % 1024 ? 1 : 0)} GB` : `${mb} MB`;

export function validity(hours: number) {
  if (hours < 24) return `${hours} hour${hours > 1 ? "s" : ""}`;
  const d = Math.round(hours / 24);
  return d === 30 ? "30 days" : `${d} day${d > 1 ? "s" : ""}`;
}
