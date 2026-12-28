import React, { useState } from "react";
import { postFeedback } from "../api";

export default function FeedbackForm({ analysisId, results, onDone }) {
  const [resultId, setResultId] = useState("");
  const [agrees, setAgrees] = useState("false");
  const [verdict, setVerdict] = useState("");
  const [comment, setComment] = useState("");
  const [msg, setMsg] = useState("");
  const submit = async () => {
    try {
      await postFeedback({ analysis_id: analysisId, result_id: resultId ? Number(resultId) : null, agrees: agrees === "true", suggested_verdict: verdict || null, comment });
      setMsg("Thank you - feedback stored."); setComment(""); onDone && onDone();
    } catch (e) { setMsg("Error: " + e.message); }
  };
  return (
    <div>
      <div className="row">
        <select value={resultId} onChange={(e) => setResultId(e.target.value)}>
          <option value="">Whole analysis</option>
          {(results || []).map((r) => <option key={r.id} value={r.id}>{r.label}</option>)}
        </select>
        <select value={agrees} onChange={(e) => setAgrees(e.target.value)}><option value="false">I disagree</option><option value="true">I agree</option></select>
        <select value={verdict} onChange={(e) => setVerdict(e.target.value)}>
          <option value="">Correct verdict (optional)</option><option value="normal">Normal</option><option value="suspicious">Suspicious</option><option value="strong_evidence">Strong evidence</option><option value="inconclusive">Inconclusive</option>
        </select>
      </div>
      <textarea rows={3} style={{ width: "100%" }} placeholder="What was wrong or missing? (optional)" value={comment} onChange={(e) => setComment(e.target.value)} />
      <div className="row" style={{ marginTop: 8 }}><button className="primary" onClick={submit}>Submit feedback</button><span className="small muted">{msg}</span></div>
    </div>
  );
}
