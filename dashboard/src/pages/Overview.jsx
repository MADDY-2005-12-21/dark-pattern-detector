import React from "react";
import { BarChart, Bar, XAxis, YAxis, Tooltip, Legend, ResponsiveContainer, CartesianGrid } from "recharts";
import { getStats, getHistory } from "../api";
import { useLoad, ErrorBox, Pill, Empty, fmtDate, displayDomain, VERDICT_COLOR, VERDICT_LABEL } from "../components/Common.jsx";

export default function Overview() {
  const s = useLoad(getStats);
  const h = useLoad(() => getHistory({ limit: 6 }));
  const st = s.data;
  return (
    <>
      <h2>Overview</h2>
      <p className="sub">Live statistics from the analysis database.</p>
      <ErrorBox error={s.error} />
      {st && (
        <>
          <div className="grid g5">
            {[["Websites analysed", st.websites_analysed], ["Suspicious findings", st.verdicts.suspicious], ["Strong evidence", st.verdicts.strong_evidence], ["Normal", st.verdicts.normal], ["Inconclusive", st.verdicts.inconclusive]].map(([k, v]) => (
              <div className="card stat" key={k}><b>{v}</b><span>{k}</span></div>
            ))}
          </div>
          <div className="card">
            <h3>Detection categories (module verdicts)</h3>
            {st.categories.length === 0 ? <Empty>No analyses yet. Analyse a page with the extension.</Empty> : (
              <ResponsiveContainer width="100%" height={300}>
                <BarChart data={st.categories} margin={{ left: 0, right: 10 }}>
                  <CartesianGrid stroke="#3a3a7a" strokeDasharray="3 3" />
                  <XAxis dataKey="label" stroke="#b9b9dd" tick={{ fontSize: 12 }} />
                  <YAxis allowDecimals={false} stroke="#b9b9dd" />
                  <Tooltip contentStyle={{ background: "#16163f", border: "1px solid #3a3a7a" }} />
                  <Legend />
                  {["strong_evidence", "suspicious", "inconclusive", "normal"].map((k) => <Bar key={k} dataKey={k} name={VERDICT_LABEL[k]} stackId="a" fill={VERDICT_COLOR[k]} />)}
                </BarChart>
              </ResponsiveContainer>
            )}
          </div>
        </>
      )}
      <div className="card">
        <h3>Recent analyses</h3>
        {h.data && h.data.items.length === 0 && <Empty>Nothing analysed yet.</Empty>}
        {h.data && h.data.items.length > 0 && (
          <table><thead><tr><th>Website</th><th>Date</th><th>Verdict</th><th></th></tr></thead><tbody>
            {h.data.items.map((a) => <tr key={a.id}><td>{displayDomain(a.domain)}<div className="small muted">{a.url}</div></td><td>{fmtDate(a.created_at)}</td><td><Pill v={a.verdict} /></td><td><a href={`#/analysis/${a.id}`}>View</a></td></tr>)}
          </tbody></table>
        )}
      </div>
    </>
  );
}
