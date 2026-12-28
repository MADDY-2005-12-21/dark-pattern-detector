import React, { useState } from "react";
import { getFeedback, getHistory } from "../api";
import { useLoad, ErrorBox, Pill, Empty, fmtDate } from "../components/Common.jsx";
import FeedbackForm from "../components/FeedbackForm.jsx";

export default function Feedback() {
  const [tick, setTick] = useState(0);
  const [aid, setAid] = useState("");
  const fb = useLoad(getFeedback, [tick]);
  const hist = useLoad(() => getHistory({ limit: 100 }));
  return (
    <>
      <h2>Feedback</h2>
      <p className="sub">Report incorrect classifications. Feedback is stored for future evaluation; it does not change past results.</p>
      <ErrorBox error={fb.error || hist.error} />
      <div className="card"><h3>Report a classification</h3>
        <div className="row"><select value={aid} onChange={(e) => setAid(e.target.value)}>
          <option value="">Choose an analysis...</option>
          {hist.data && hist.data.items.map((a) => <option key={a.id} value={a.id}>#{a.id} {a.domain} ({a.verdict})</option>)}
        </select></div>
        {aid && <FeedbackForm key={aid} analysisId={Number(aid)} results={[]} onDone={() => setTick((t) => t + 1)} />}
        <p className="small muted">To comment on a single finding, open the analysis details page.</p>
      </div>
      <div className="card"><h3>Stored feedback</h3>
        {fb.data && fb.data.items.length === 0 && <Empty>No feedback yet.</Empty>}
        {fb.data && fb.data.items.length > 0 && <table><thead><tr><th>Analysis</th><th>System verdict</th><th>User</th><th>Suggested</th><th>Comment</th><th>Date</th></tr></thead><tbody>
          {fb.data.items.map((f) => <tr key={f.id}><td><a href={`#/analysis/${f.analysis_id}`}>#{f.analysis_id}</a><div className="small muted">{f.url}</div></td><td><Pill v={f.verdict} /></td><td>{f.agrees ? "agrees" : "disagrees"}</td><td>{f.suggested_verdict ? <Pill v={f.suggested_verdict} /> : "-"}</td><td className="small">{f.comment}</td><td className="small">{fmtDate(f.created_at)}</td></tr>)}
        </tbody></table>}
      </div>
    </>
  );
}
