import PlansGrid from "@/components/PlansGrid";

export const metadata = { title: "Plans" };

export default function Plans() {
  return (
    <section className="section wrap stack">
      <h1>Pick your speed</h1>
      <p className="muted">All home plans have unlimited data and include free off-peak speed boosts from 1am to 6am. Switch any time: upgrades apply instantly and you only pay the difference for the days left.</p>
      <PlansGrid />
    </section>
  );
}
