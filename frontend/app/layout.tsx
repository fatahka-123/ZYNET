import type { Metadata, Viewport } from "next";
import "./globals.css";
import { I18nProvider } from "@/lib/i18n";
import { themeBootScript } from "@/lib/theme";
import SWRegister from "@/components/SWRegister";

export const metadata: Metadata = {
  title: { default: "Zynet: Beyond Connection", template: "%s · Zynet" },
  description: "Starlink-powered home internet and Wi-Fi hotspots in Kenya. Pay with M-Pesa, get online in seconds.",
  manifest: "/manifest.webmanifest",
  icons: { icon: [{ url: "/icons/icon.svg", type: "image/svg+xml" }, { url: "/icons/icon-192.png", sizes: "192x192" }], apple: "/icons/apple-touch-icon.png" },
  applicationName: "Zynet",
};

export const viewport: Viewport = {
  themeColor: "#070C18",
  width: "device-width",
  initialScale: 1,
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: themeBootScript }} />
      </head>
      <body>
        <I18nProvider>{children}</I18nProvider>
        <SWRegister />
      </body>
    </html>
  );
}
