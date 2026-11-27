/** Small traffic chart for one site: load over time, with offline minutes marked. */
export default function Sparkline({ points, max, label }: { points: { load: number; online: boolean }[]; max: number; label: string }) {
  if (points.length < 2) return <small className="muted">Traffic history appears after the first reports.</small>;
  const w = 300, h = 56, top = Math.max(max, ...points.map((p) => p.load), 1);
  const x = (i: number) => (i / (points.length - 1)) * w;
  const y = (v: number) => h - 2 - (v / top) * (h - 6);
  const line = points.map((p, i) => `${i ? "L" : "M"}${x(i).toFixed(1)} ${y(p.load).toFixed(1)}`).join(" ");
  const area = `${line} L${w} ${h} L0 ${h} Z`;
  return (
    <svg className="spark" viewBox={`0 0 ${w} ${h}`} preserveAspectRatio="none" role="img" aria-label={label}>
      <path d={area} fill="var(--accent)" opacity="0.12" />
      <path d={line} fill="none" stroke="var(--accent)" strokeWidth="1.6" vectorEffect="non-scaling-stroke" />
      <line x1="0" x2={w} y1={y(max)} y2={y(max)} stroke="var(--bad)" strokeDasharray="3 4" strokeWidth="1" vectorEffect="non-scaling-stroke" opacity="0.6" />
      {points.map((p, i) => (!p.online ? <rect key={i} x={x(i) - 1} y="0" width="2" height={h} fill="var(--bad)" opacity="0.5" /> : null))}
    </svg>
  );
}
