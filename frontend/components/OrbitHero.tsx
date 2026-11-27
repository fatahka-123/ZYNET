/** The signature moment: a satellite travels its orbit and lights up a home. Plays once; still for reduced motion. */
export default function OrbitHero() {
  return (
    <svg viewBox="0 0 520 380" role="img" aria-label="A satellite travels its orbit down to a home, and the home's window lights up">
      <defs>
        <radialGradient id="planet" cx="35%" cy="35%" r="75%">
          <stop offset="0" stopColor="#e6f8fd" />
          <stop offset="0.45" stopColor="#3fc9ee" />
          <stop offset="1" stopColor="#1a6fcf" />
        </radialGradient>
      </defs>
      <circle cx="250" cy="190" r="96" fill="url(#planet)" opacity="0.95" />
      <ellipse cx="250" cy="190" rx="215" ry="70" fill="none" stroke="var(--orbit)" strokeWidth="1.5" transform="rotate(-18 250 190)" />
      <path className="orbit-path" d="M40 300 C 120 40, 420 20, 470 250" fill="none" stroke="var(--accent)" strokeWidth="2" />
      <g className="orbit-sat">
        <rect x="-14" y="-4" width="10" height="8" rx="1.5" fill="var(--accent)" />
        <rect x="4" y="-4" width="10" height="8" rx="1.5" fill="var(--accent)" />
        <rect x="-4" y="-6" width="8" height="12" rx="2" fill="var(--text)" />
      </g>
      <g transform="translate(436 238)">
        <path d="M0 40 L34 12 L68 40 V84 H0 Z" fill="var(--surface)" stroke="var(--text)" strokeWidth="2.5" strokeLinejoin="round" />
        <rect className="house-window" x="24" y="48" width="20" height="18" rx="3" fill="var(--surface-2)" stroke="var(--text)" strokeWidth="2" />
        <path d="M46 6 L60 -6" stroke="var(--text)" strokeWidth="2.5" strokeLinecap="round" />
        <ellipse cx="62" cy="-8" rx="9" ry="4" fill="var(--text)" transform="rotate(-35 62 -8)" />
      </g>
    </svg>
  );
}
