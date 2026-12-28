import React, { useState } from "react";
import { getHistory } from "../api";
import { useLoad, ErrorBox, Pill, Empty, fmtDate, displayDomain } from "../components/Common.jsx";

export default function History() {
  const [verdict, setVerdict] = useState("");
  const [domain, setDomain] = useState("");
  const { data, error, loading } = useLoad(() => getHistory({ verdict, domain, limit: 200 }), [verdict, domain]);
  return (
    <>
      <h2>Analysis history</h2>
      <p className="sub">Every analysis stored by the backend, newest first.</p>
      <div className="row">
        <select value={verdict} onChange={(e) => setVerdict(e.target.value)}>
          <option value="">All verdicts</option><option value="normal">Normal</option><option value="suspicious">Suspicious</option><option value="strong_evidence">Strong evidence</option><option value="inconclusive">Inconclusive</option>
        </select>
        <input placeholder="Filter by website" value={domain} onChange={(e) => setDomain(e.target.value)} />
      </div>
      <ErrorBox error={error} />
      <div className="card">
        {loading && <Empty>Loading...</Empty>}
        {data && data.items.length === 0 && <Empty>No analyses match.</Empty>}
        {data && data.items.length > 0 && (
          <table><thead><tr><th>Website</th><th>Date</th><th>Verdict</th><th>Flagged categories</th><th></th></tr></thead><tbody>
            {data.items.map((a) => (
              <tr key={a.id}>
                <td>{displayDomain(a.domain)}<div className="small muted">{a.url}</div></td><td>{fmtDate(a.created_at)}</td><td><Pill v={a.verdict} /></td>
                <td className="small">{a.categories.length ? a.categories.map((c) => c.replace(/_/g, " ")).join(", ") : <span className="muted">none</span>}</td>
                <td><a href={`#/analysis/${a.id}`}>View details</a></td>
              </tr>
            ))}
          </tbody></table>
        )}
      </div>
    </>
  );
}
