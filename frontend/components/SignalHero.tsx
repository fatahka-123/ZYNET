/** The signature moment: a Zynet tower sends its signal to a home, and the home's window lights up. Plays once. */
export default function SignalHero() {
  return (
    <svg viewBox="0 0 520 380" role="img" aria-label="A Zynet tower sends its signal to a home, and the home's lights come on">
      <defs>
        <linearGradient id="beam" x1="0" x2="1">
          <stop offset="0" stopColor="#1a6fcf" /><stop offset="1" stopColor="#3fc9ee" />
        </linearGradient>
      </defs>
      <g fill="none" stroke="var(--soft-line)" strokeWidth="1.5">
        <path d="M120 96 a40 40 0 0 1 0 56" /><path d="M134 80 a62 62 0 0 1 0 88" /><path d="M148 64 a84 84 0 0 1 0 120" />
        <path d="M80 96 a40 40 0 0 0 0 56" /><path d="M66 80 a62 62 0 0 0 0 88" /><path d="M52 64 a84 84 0 0 0 0 120" />
      </g>
      <g stroke="var(--text)" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" fill="none">
        <path d="M100 124 L70 330 M100 124 L130 330 M80 260 L120 260 M86 210 L114 210 M92 165 L108 165 M76 300 L124 300" />
      </g>
      <circle cx="100" cy="124" r="9" fill="url(#beam)" />
      <path className="signal-path" d="M112 130 C 220 70, 360 90, 430 250" fill="none" stroke="url(#beam)" strokeWidth="2.5" />
      <circle className="signal-dot" r="7" fill="#3fc9ee" />
      <g transform="translate(400 250)">
        <path d="M0 40 L44 6 L88 40 V100 H0 Z" fill="var(--surface)" stroke="var(--text)" strokeWidth="3" strokeLinejoin="round" />
        <rect className="house-window" x="30" y="52" width="28" height="24" rx="4" fill="var(--surface-2)" stroke="var(--text)" strokeWidth="2.5" />
      </g>
      <path d="M20 352 H500" stroke="var(--soft-line)" strokeWidth="1.5" />
    </svg>
  );
}
