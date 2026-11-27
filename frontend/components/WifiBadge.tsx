import { Mark } from "./Logo";

/** The "Zynet Wi-Fi" icon: the orbit mark with Wi-Fi waves, used as the hotspot entry point. */
export default function WifiBadge({ size = 56 }: { size?: number }) {
  return (
    <span style={{ position: "relative", display: "inline-grid", placeItems: "center", width: size * 1.6, height: size * 1.6,
      borderRadius: size * 0.45, background: "#070c18", boxShadow: "0 0 0 1px #1f2a3d inset", ["--logo-sat" as any]: "#fff", ["--logo-core" as any]: "#e6f8fd" }}>
      <Mark size={size * 0.62} />
      <svg width={size * 0.5} height={size * 0.36} viewBox="0 0 24 17" aria-hidden="true" style={{ position: "absolute", top: size * 0.1, right: size * 0.1 }}>
        <path d="M2 6a15 15 0 0 1 20 0M5.5 9.5a10 10 0 0 1 13 0M9 13a5 5 0 0 1 6 0" fill="none" stroke="#3fc9ee" strokeWidth="2.2" strokeLinecap="round" />
        <circle cx="12" cy="15.5" r="1.4" fill="#3fc9ee" />
      </svg>
    </span>
  );
}
