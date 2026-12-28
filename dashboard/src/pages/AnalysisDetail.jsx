import React, { useState } from "react";
import { LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid } from "recharts";
import { getAnalysis, screenshotUrl } from "../api";
import { useLoad, ErrorBox, Pill, Empty, fmtDate, fmtTime, STRENGTH_LABEL } from "../components/Common.jsx";
import TimerChart from "../components/TimerChart.jsx";
import FeedbackForm from "../components/FeedbackForm.jsx";

export default function AnalysisDetail({ id }) {
  const [tick, setTick] = useState(0);
  const [annotated, setAnnotated] = useState(true);
  const { data: a, error, loading } = useLoad(() => getAnalysis(id), [id, tick]);
  if (loading && !a) return <Empty>Loading...</Empty>;
  if (error) return <><a href="#/history">&larr; History</a><ErrorBox error={error} /></>;
  const vis = a.visual || {};
  const hasShot = a.has_screenshot;
  return (
    <>
      <a href="#/history">&larr; History</a>
      <h2 style={{ marginTop: 8 }}>{a.title || a.domain} <Pill v={a.verdict} /></h2>
      <p className="sub">{a.url} &middot; {fmtDate(a.created_at)}</p>
      <div className="card"><h3>Verdict</h3><p>{a.summary}</p>
        <p className="small muted">Not assessed (no relevant data): {a.modules_not_applicable.join(", ") || "none"}</p>
        <ul className="small muted">{a.limitations.map((l, i) => <li key={i}>{l}</li>)}</ul></div>

      <div className="grid g2">
        <div className="card">
          <h3>Screenshot and detected UI components</h3>
          {hasShot ? (
            <>
              <div className="row small"><label><input type="checkbox" checked={annotated} onChange={(e) => setAnnotated(e.target.checked)} /> show detector boxes</label></div>
              <img className="shot" alt="screenshot" src={screenshotUrl(a.id, annotated && a.has_annotated)} />
            </>
          ) : <Empty>No screenshot stored for this analysis.</Empty>}
          <p className="small muted">Detector status: <b>{vis.status || "no screenshot analysed"}</b>{vis.inference_ms ? ` · ${vis.inference_ms} ms` : ""}. Detector confidence measures UI-component recognition, not dark-pattern likelihood.</p>
          {vis.detections && vis.detections.length > 0 && (
            <table><thead><tr><th>Component</th><th>Detector confidence</th></tr></thead><tbody>
              {vis.detections.map((d, i) => <tr key={i}><td>{d.class.replace("_", " ")}</td><td>{d.confidence.toFixed(2)}</td></tr>)}
            </tbody></table>
          )}
          {a.visual_notes.map((n, i) => <p key={i} className="small">{n}</p>)}
          <p className="small muted">DOM counts: {Object.entries(a.dom_counts || {}).map(([k, v]) => `${v} ${k}`).join(", ")}</p>
        </div>
        <div>
          {Object.entries(a.timers).map(([k, pts]) => <TimerChart key={k} id={k} points={pts} events={a.timer_events} />)}
          {Object.keys(a.timers).length === 0 && <div className="card"><h3>Timer progression</h3><Empty>No timers were observed.</Empty></div>}
          {Object.entries(a.offers).map(([k, pts]) => (
            <div className="card" key={k}>
              <h3>Offer price over time <span className="small muted">{k}</span></h3>
              <ResponsiveContainer width="100%" height={160}>
                <LineChart data={pts.map((p) => ({ s: Math.round((p.t - pts[0].t) / 100) / 10, price: p.price }))}>
                  <CartesianGrid stroke="#3a3a7a" strokeDasharray="3 3" /><XAxis dataKey="s" stroke="#b9b9dd" /><YAxis stroke="#b9b9dd" domain={["auto", "auto"]} />
                  <Tooltip contentStyle={{ background: "#16163f", border: "1px solid #3a3a7a" }} />
                  <Line type="stepAfter" dataKey="price" stroke="#a56bff" dot={false} strokeWidth={2} isAnimationActive={false} />
                </LineChart>
              </ResponsiveContainer>
              <p className="small muted">Offer available at last reading: {String(pts[pts.length - 1].available)}</p>
            </div>
          ))}
        </div>
      </div>

      <div className="card">
        <h3>Findings and evidence</h3>
        {a.results.length === 0 && <Empty>No module had anything to assess.</Empty>}
        {a.results.map((r) => (
          <div className={"finding " + r.verdict} key={r.id}>
            <div className="row" style={{ marginBottom: 4 }}><b>{r.label}</b><Pill v={r.verdict} /><span className="small muted">evidence strength: {STRENGTH_LABEL[r.evidence_strength]}</span></div>
            <p style={{ margin: "4px 0" }}>{r.explanation}</p>
            {r.reasons.length > 0 && <ul className="small">{r.reasons.map((x, i) => <li key={i}>{x}</li>)}</ul>}
            {r.evidence.map((e) => (
              <div className="ev" key={e.id}>{e.description}<div><code>{e.kind}{e.t ? " · " + fmtTime(e.t) : ""}{e.element ? " · " + e.element : ""}</code></div></div>
            ))}
            {r.limitations.length > 0 && <p className="small muted">Limitations: {r.limitations.join(" ")}</p>}
          </div>
        ))}
      </div>

      {a.price_changes.length > 0 && (
        <div className="card"><h3>Price observations</h3>
          <table><thead><tr><th>Type</th><th>Stage</th><th>Amount</th><th>Text</th></tr></thead><tbody>
            {a.price_changes.map((p, i) => <tr key={i}><td>{p.kind === "total" ? "total" : p.kind}</td><td>{p.stage}</td><td>{p.amount}</td><td className="small muted">{p.text || ""}</td></tr>)}
          </tbody></table></div>
      )}

      <div className="card"><h3>Is this result wrong?</h3>
        <FeedbackForm analysisId={a.id} results={a.results} onDone={() => setTick((t) => t + 1)} />
        {a.feedback.length > 0 && <p className="small muted">{a.feedback.length} feedback item(s) stored for this analysis.</p>}
      </div>
    </>
  );
}
