import CoverageCheck from "@/components/CoverageCheck";

export const metadata = { title: "Coverage" };

export default function Coverage() {
  return (
    <section className="section narrow stack">
      <h1>Can Zynet reach your home?</h1>
      <p className="muted">Stand at your home and tap the button. We compare your location with our towers and tell you straight away.</p>
      <CoverageCheck />
    </section>
  );
}
