"use client";
import { Suspense, useEffect, useRef, useState } from "react";
import { useSearchParams } from "next/navigation";
import { api } from "@/lib/api";
import { dateTime } from "@/lib/format";
import { Sheet, Spinner, StatusPill, useApi } from "@/components/ui";

const categories = [
  ["no_internet", "No internet"], ["slow", "Slow internet"], ["equipment", "Equipment damaged or faulty"],
  ["billing", "Billing or payment"], ["hotspot", "Hotspot or voucher"], ["other", "Something else"],
];

function Thread({ id, onClose }: { id: number; onClose: () => void }) {
  const { data, reload } = useApi<any>(`support/tickets/${id}/messages/`);
  const [body, setBody] = useState("");
  async function send(e: React.FormEvent) {
    e.preventDefault();
    await api(`support/tickets/${id}/messages/`, { body: { body } });
    setBody(""); reload();
  }
  return (
    <Sheet open onClose={onClose} title={`Ticket #${id}`}>
      {!data ? <Spinner /> : (
        <div className="stack">
          <StatusPill status={data.status} />
          <div className="chat">
            {data.messages.length === 0 && <p className="muted">No replies yet. We'll notify you by SMS when support responds.</p>}
            {data.messages.map((m: any, i: number) => (
              <div key={i} className={`bubble ${m.from === "you" ? "user" : "assistant"}`}><small style={{ display: "block", opacity: 0.8 }}>{m.from}, {dateTime(m.at)}</small>{m.body}</div>
            ))}
          </div>
          {data.status !== "resolved" && (
            <form className="row" onSubmit={send}><input aria-label="Reply" value={body} onChange={(e) => setBody(e.target.value)} style={{ flex: 1 }} /><button className="btn" disabled={!body}>Send</button></form>
          )}
        </div>
      )}
    </Sheet>
  );
}

function Support() {
  const q = useSearchParams();
  const { data, loading, reload } = useApi<any[]>("support/tickets/");
  const [open, setOpen] = useState(q.get("new") === "1");
  const [thread, setThread] = useState<number | null>(null);
  const [category, setCategory] = useState("no_internet");
  const [description, setDescription] = useState("");
  const [files, setFiles] = useState<File[]>([]);
  const [previews, setPreviews] = useState<string[]>([]);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const input = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const urls = files.map((f) => URL.createObjectURL(f));
    setPreviews(urls);
    return () => urls.forEach((u) => URL.revokeObjectURL(u));
  }, [files]);

  function addFiles(list: FileList | null) {
    if (!list) return;
    const next = [...files, ...Array.from(list)].filter((f) => f.type.startsWith("image/")).slice(0, 5);
    if (Array.from(list).some((f) => f.size > 8 * 1024 * 1024)) setErr("Each photo must be under 8 MB.");
    setFiles(next.filter((f) => f.size <= 8 * 1024 * 1024));
  }

  async function submit(e: React.FormEvent) {
    e.preventDefault(); setBusy(true); setErr("");
    const form = new FormData();
    form.append("category", category);
    form.append("description", description);
    files.forEach((f) => form.append("photos", f));
    try {
      await api("support/tickets/", { form });
      setOpen(false); setDescription(""); setFiles([]); reload();
    } catch (e: any) { setErr(e.message); } finally { setBusy(false); }
  }

  return (
    <div className="stack">
      <div className="row between"><h1 style={{ fontSize: "1.8rem", margin: 0 }}>Help</h1><button className="btn" onClick={() => setOpen(true)}>Report a problem</button></div>
      <div className="grid" style={{ ["--min" as any]: "150px" }}>
        <a className="panel" href="/customer/doctor" style={{ textDecoration: "none" }}><strong>Diagnose my internet</strong><p className="muted" style={{ margin: 0 }}>Instant check</p></a>
        <a className="panel" href="/customer/chat" style={{ textDecoration: "none" }}><strong>Chat with Zyra</strong><p className="muted" style={{ margin: 0 }}>English or Kiswahili</p></a>
      </div>
      <h2>Your reports</h2>
      {loading && <Spinner />}
      {data && data.length === 0 && <p className="muted">No reports yet. If something's wrong, report it with a photo; it helps us fix it faster.</p>}
      <div className="panel" style={{ padding: 0 }}>
        {(data || []).map((t) => (
          <button key={t.id} className="list-link" style={{ width: "100%", background: "none", border: 0, borderBottom: "1px solid var(--line)", textAlign: "left", font: "inherit", color: "inherit", cursor: "pointer" }} onClick={() => setThread(t.id)}>
            <span><strong>#{t.id}</strong> {categories.find((c) => c[0] === t.category)?.[1]}<br /><small>{dateTime(t.created_at)}, {t.photos.length} photo{t.photos.length === 1 ? "" : "s"}</small></span>
            <StatusPill status={t.status} />
          </button>
        ))}
      </div>
      <Sheet open={open} onClose={() => setOpen(false)} title="Report a problem">
        <form className="stack" onSubmit={submit}>
          <label className="field"><span>What's wrong?</span>
            <select value={category} onChange={(e) => setCategory(e.target.value)}>{categories.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></label>
          <label className="field"><span>Tell us more</span><textarea required maxLength={2000} value={description} onChange={(e) => setDescription(e.target.value)} placeholder="e.g. The router light is red since this morning" /></label>
          <div className="stack" style={{ ["--gap" as any]: "0.5rem" }}>
            <strong>Photos (up to 5)</strong>
            <small>A photo of your router lights, the outdoor antenna or a damaged cable helps us fix it faster. Location data is removed from photos automatically.</small>
            <div className="row">
              {previews.map((src, i) => (
                <div key={src} style={{ position: "relative" }}>
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img src={src} alt={`Photo ${i + 1}`} style={{ width: 76, height: 76, objectFit: "cover", borderRadius: 12 }} />
                  <button type="button" className="btn small danger" style={{ position: "absolute", top: -8, right: -8, minHeight: 28, padding: "0 8px", background: "var(--surface)" }}
                    aria-label={`Remove photo ${i + 1}`} onClick={() => setFiles(files.filter((_, j) => j !== i))}>×</button>
                </div>
              ))}
              {files.length < 5 && <button type="button" className="btn ghost" onClick={() => input.current?.click()}>Add photo</button>}
            </div>
            <input ref={input} type="file" accept="image/jpeg,image/png,image/webp" capture="environment" multiple hidden onChange={(e) => addFiles(e.target.files)} />
          </div>
          {err && <div className="alert bad" role="alert">{err}</div>}
          <button className="btn accent block" disabled={busy}>{busy ? "Sending…" : "Send report"}</button>
        </form>
      </Sheet>
      {thread && <Thread id={thread} onClose={() => setThread(null)} />}
    </div>
  );
}

export default function Page() {
  return <Suspense><Support /></Suspense>;
}
