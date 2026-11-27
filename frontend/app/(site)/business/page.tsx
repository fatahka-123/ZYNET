export const metadata = { title: "Business and landlords" };

export default function Business() {
  return (
    <section className="section wrap stack">
      <h1>For businesses and landlords</h1>
      <div className="grid" style={{ ["--min" as any]: "280px", gap: "1.5rem" }}>
        <div className="panel stack">
          <h2>Landlords and estates</h2>
          <p>Offer internet included in rent. We install once for the whole building, you get one monthly bill, and every unit gets its own line, speed and support. Tenants can still upgrade themselves.</p>
        </div>
        <div className="panel stack">
          <h2>Shops and offices</h2>
          <p>Business plans with priority support, automatic 4G backup so your M-Pesa till and POS never go offline, and a fixed IP where our upstream allows it.</p>
        </div>
        <div className="panel stack">
          <h2>Become a Zynet agent</h2>
          <p>Sell Wi-Fi vouchers and renew customers for cash from your shop. You earn commission on every sale, paid instantly from your agent float.</p>
        </div>
      </div>
      <p>Talk to us: <a href="mailto:business@zynet.co.ke">business@zynet.co.ke</a></p>
    </section>
  );
}
