"use client";
import { useApi, Spinner, ErrorNote, StatusPill } from "@/components/ui";
import { dateTime } from "@/lib/format";

export default function Status() {
  const { data, error, loading } = useApi<any>("status/");
  return (
    <section className="section wrap stack">
      <h1>Network status</h1>
      {loading && <Spinner />}
      <ErrorNote message={error} />
      {data && (
        <>
          <div className="row"><StatusPill status={data.overall} /><span className="muted">Updated live from our routers every minute.</span></div>
          {data.incidents.length > 0 && (
            <div className="stack">
              <h2>Happening now</h2>
              {data.incidents.map((i: any) => (
                <div key={i.id} className="panel stack" style={{ ["--gap" as any]: "0.35rem" }}>
                  <div className="row between"><strong>{i.title}</strong><StatusPill status={i.status} /></div>
                  <span className="muted">Areas: {i.areas.join(", ")}. Started {dateTime(i.started_at)}.</span>
                  {i.note && <p>{i.note}</p>}
                  <small>Outages over an hour are credited back to affected customers automatically.</small>
                </div>
              ))}
            </div>
          )}
          <h2>Areas</h2>
          <div className="table-wrap" tabIndex={0} role="region" aria-label="Table, scroll sideways for more"><table>
            <thead><tr><th>Area</th><th>Status</th><th className="num">Busy</th></tr></thead>
            <tbody>{data.areas.map((a: any) => (
              <tr key={a.name}><td>{a.name}</td><td><StatusPill status={a.online ? "online" : "offline"} /></td><td className="num">{a.load_percent}%</td></tr>
            ))}</tbody>
          </table></div>
          {data.recent.length > 0 && (<>
            <h2>Past 7 days</h2>
            {data.recent.map((i: any) => (
              <p key={i.id} className="muted">{dateTime(i.started_at)}: {i.title} ({i.areas.join(", ")}). Resolved {dateTime(i.resolved_at)}{i.credited_hours ? `; ${i.credited_hours} h credited` : ""}.</p>
            ))}
          </>)}
        </>
      )}
    </section>
  );
}
