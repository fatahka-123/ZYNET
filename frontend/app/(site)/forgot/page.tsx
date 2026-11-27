"use client";
import { useRouter } from "next/navigation";
import PasswordReset from "@/components/PasswordReset";

const home: Record<string, string> = { customer: "/customer", technician: "/technician", agent: "/agent" };

export default function Forgot() {
  const router = useRouter();
  return (
    <section className="section narrow stack">
      <h1>Reset your password</h1>
      <p className="muted">Choose where we send your code: by SMS to your phone, or by email.</p>
      <PasswordReset onDone={(r) => setTimeout(() => router.push(home[r.role] || "/admin"), 1200)} />
    </section>
  );
}
