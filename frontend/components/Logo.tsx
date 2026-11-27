/**
 * The Zynet logo, built from the brand artwork: two crossing orbits (blue to cyan),
 * two satellites and a glowing core, with the letter-spaced ZYNET wordmark.
 * Colours that would vanish on light backgrounds (the white satellite, the ice core)
 * follow the theme through --logo-sat and --logo-core.
 * To use a raster file instead, set NEXT_PUBLIC_BRAND_LOGO=/brand/your-file.png.
 */
const custom = process.env.NEXT_PUBLIC_BRAND_LOGO;

export function Mark({ size = 34, title }: { size?: number; title?: string }) {
  return (
    <svg width={size * 1.37} height={size} viewBox="0 0 520 380" role={title ? "img" : undefined} aria-label={title} aria-hidden={title ? undefined : true}>
      <defs>
        <linearGradient id="zn-ga" x1="60" y1="40" x2="460" y2="340" gradientUnits="userSpaceOnUse">
          <stop offset="0" stopColor="#1e7fd6" />
          <stop offset="0.5" stopColor="#bfeefa" />
          <stop offset="1" stopColor="#3fc9ee" />
        </linearGradient>
        <linearGradient id="zn-gb" x1="460" y1="40" x2="60" y2="340" gradientUnits="userSpaceOnUse">
          <stop offset="0" stopColor="#1a6fcf" />
          <stop offset="0.5" stopColor="#2c9be6" />
          <stop offset="1" stopColor="#7fe3f5" />
        </linearGradient>
      </defs>
      <ellipse cx="260" cy="190" rx="230" ry="90" fill="none" stroke="url(#zn-gb)" strokeWidth="26" transform="rotate(-35 260 190)" />
      <ellipse cx="260" cy="190" rx="230" ry="90" fill="none" stroke="url(#zn-ga)" strokeWidth="26" transform="rotate(35 260 190)" />
      <circle cx="72" cy="58" r="19" fill="#3fd0f0" />
      <circle cx="448" cy="58" r="20" fill="var(--logo-sat, #ffffff)" />
      <circle cx="260" cy="190" r="48" fill="var(--logo-core, #e6f8fd)" />
      <circle cx="260" cy="190" r="26" fill="#1a8ad8" />
    </svg>
  );
}

export default function Logo({ size = 30, tagline = false, light = false }: { size?: number; tagline?: boolean; light?: boolean }) {
  if (custom) {
    // eslint-disable-next-line @next/next/no-img-element
    return <img src={custom} alt="Zynet" height={size} style={{ height: size, width: "auto" }} />;
  }
  const color = light ? "#ffffff" : "var(--text)";
  return (
    <span className="row" style={{ gap: size * 0.32, flexWrap: "nowrap", ...(light ? ({ ["--logo-sat" as any]: "#ffffff", ["--logo-core" as any]: "#e6f8fd" }) : {}) }}>
      <Mark size={size} />
      <span style={{ display: "grid", lineHeight: 1, color }}>
        <span className="wordmark" style={{ fontSize: size * 0.62 }}>ZYNET</span>
        {tagline && <span className="tagline" style={{ fontSize: Math.max(9, size * 0.24), marginTop: size * 0.14 }}>BEYOND CONNECTION</span>}
      </span>
    </span>
  );
}
