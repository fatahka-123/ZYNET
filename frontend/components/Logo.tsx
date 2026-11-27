/**
 * Zynet logo. This orbit mark is a stand-in: put your real logo file in /public/brand/
 * and set NEXT_PUBLIC_BRAND_LOGO=/brand/your-file.png to use it everywhere.
 */
const custom = process.env.NEXT_PUBLIC_BRAND_LOGO;

export function Mark({ size = 34 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 48 48" aria-hidden="true">
      <circle cx="24" cy="24" r="11" fill="currentColor" />
      <ellipse cx="24" cy="24" rx="21" ry="8.5" fill="none" stroke="var(--accent)" strokeWidth="2.6" transform="rotate(-28 24 24)" />
      <circle cx="42.2" cy="14.6" r="3.4" fill="var(--accent)" />
    </svg>
  );
}

export default function Logo({ size = 34, tagline = false, light = false }: { size?: number; tagline?: boolean; light?: boolean }) {
  if (custom) {
    // eslint-disable-next-line @next/next/no-img-element
    return <img src={custom} alt="Zynet" height={size} style={{ height: size, width: "auto" }} />;
  }
  return (
    <span className="row" style={{ gap: 10, color: light ? "var(--on-primary)" : "var(--text)" }}>
      <Mark size={size} />
      <span style={{ display: "grid", lineHeight: 1 }}>
        <span style={{ fontFamily: "Sora", fontWeight: 700, fontSize: size * 0.62, letterSpacing: "-0.03em" }}>zynet</span>
        {tagline && <span style={{ fontSize: 11, opacity: 0.75, marginTop: 3 }}>Beyond Connection</span>}
      </span>
    </span>
  );
}
