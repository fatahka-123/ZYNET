/** Public addresses used in QR codes and share links. */
export const SITE_URL = process.env.NEXT_PUBLIC_SITE_URL || "https://zynet.co.ke";
/** The hotspot's own login address (MikroTik hotspot dns-name). Used when the page was opened from a QR code. */
export const HOTSPOT_LOGIN_URL = process.env.NEXT_PUBLIC_HOTSPOT_LOGIN_URL || "http://wifi.zynet.co.ke/login";
export const wifiUrl = (params: Record<string, string> = {}) => {
  const q = new URLSearchParams(params).toString();
  return `${SITE_URL}/hotspot${q ? `?${q}` : ""}`;
};
