import Link from "next/link";

export const metadata = { title: "Help centre" };

const faqs = [
  ["How do I pay?", "In the app tap Pay, or use M-Pesa: Lipa na M-Pesa, Paybill, then your Zynet account number (it starts with ZN). Bank apps can pay the same Paybill. Your line switches on automatically."],
  ["Someone else wants to pay for me", "They can use the Paybill with your account number, or the Pay for someone page. Several people can each pay a share; your plan starts once it's covered."],
  ["My internet is slow", "Open the app and tap Diagnose my internet. It checks your account, our tower and our internet link, and opens a ticket for you if the problem is ours."],
  ["I'm low on cash", "If you've renewed with us at least twice, you can borrow a day. It's repaid automatically from your next payment."],
  ["I'm travelling", "Pause your plan for up to 14 days a year from Settings. Your remaining days are kept."],
  ["What happens during an outage?", "You'll get an SMS when we know, and another when it's fixed. Outages longer than an hour are credited back to your plan automatically."],
  ["I don't have a smartphone", "Dial our USSD code to check your balance, renew, buy hotspot Wi-Fi or report a problem."],
  ["How is my data protected?", "We follow Kenya's Data Protection Act. You can download or ask us to delete your data from Settings, Privacy."],
];

export default function Help() {
  return (
    <section className="section narrow stack">
      <h1>Help centre</h1>
      {faqs.map(([q, a]) => (
        <details key={q} className="panel"><summary><strong>{q}</strong></summary><p style={{ marginTop: "0.75rem" }}>{a}</p></details>
      ))}
      <p>Still stuck? <Link href="/customer/chat">Chat with Zyra</Link>, our assistant, or <Link href="/customer/support">report a problem</Link>.</p>
    </section>
  );
}
