import React from "react";
import { PieChart, Pie, Cell, Tooltip, Legend, ResponsiveContainer, BarChart, Bar, XAxis, YAxis, CartesianGrid } from "recharts";
import { getStats } from "../api";
import { useLoad, ErrorBox, Empty, VERDICT_COLOR, VERDICT_LABEL } from "../components/Common.jsx";

const CAT_COLORS = ["#22e4ff", "#a56bff", "#ff3ea5", "#7ad7ff", "#d19bff", "#ff8fcd"];
const tip = { contentStyle: { background: "#16163f", border: "1px solid #3a3a7a" } };

export default function Analytics() {
  const { data: st, error } = useLoad(getStats);
  if (error) return <ErrorBox error={error} />;
  if (!st) return <Empty>Loading...</Empty>;
  const verdictData = Object.entries(st.verdicts).filter(([, v]) => v > 0).map(([k, v]) => ({ name: VERDICT_LABEL[k], key: k, value: v }));
  const catData = st.categories.map((c) => ({ name: c.label, value: c.suspicious + c.strong_evidence })).filter((c) => c.value > 0);
  return (
    <>
      <h2>Analytics</h2>
      <p className="sub">{st.total_analyses} analyses across {st.websites_analysed} website(s). Feedback: {st.feedback.total} item(s), {st.feedback.disagreements} disagreement(s).</p>
      <div className="grid g2">
        <div className="card"><h3>Verdict distribution</h3>
          {verdictData.length ? <ResponsiveContainer width="100%" height={280}><PieChart><Pie data={verdictData} dataKey="value" nameKey="name" outerRadius={95} label>{verdictData.map((d) => <Cell key={d.key} fill={VERDICT_COLOR[d.key]} />)}</Pie><Tooltip {...tip} /><Legend /></PieChart></ResponsiveContainer> : <Empty>No data yet.</Empty>}
        </div>
        <div className="card"><h3>Dark pattern category distribution (flagged findings)</h3>
          {catData.length ? <ResponsiveContainer width="100%" height={280}><PieChart><Pie data={catData} dataKey="value" nameKey="name" outerRadius={95} label>{catData.map((d, i) => <Cell key={d.name} fill={CAT_COLORS[i % CAT_COLORS.length]} />)}</Pie><Tooltip {...tip} /><Legend /></PieChart></ResponsiveContainer> : <Empty>No flagged findings yet.</Empty>}
        </div>
      </div>
      <div className="card"><h3>Detection trend (analyses per day)</h3>
        {st.trend.length ? <ResponsiveContainer width="100%" height={280}><BarChart data={st.trend}><CartesianGrid stroke="#3a3a7a" strokeDasharray="3 3" /><XAxis dataKey="date" stroke="#b9b9dd" /><YAxis allowDecimals={false} stroke="#b9b9dd" /><Tooltip {...tip} /><Legend />
          {["strong_evidence", "suspicious", "inconclusive", "normal"].map((k) => <Bar key={k} dataKey={k} name={VERDICT_LABEL[k]} stackId="a" fill={VERDICT_COLOR[k]} />)}</BarChart></ResponsiveContainer> : <Empty>No data yet.</Empty>}
      </div>
      <div className="card"><h3>Website analysis statistics</h3>
        {st.top_domains.length ? <table><thead><tr><th>Website</th><th>Analyses</th></tr></thead><tbody>{st.top_domains.map((d) => <tr key={d.domain}><td>{d.domain}</td><td>{d.analyses}</td></tr>)}</tbody></table> : <Empty>No data yet.</Empty>}
      </div>
    </>
  );
}
