import React from "react";
import { LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid, ReferenceLine } from "recharts";

export default function TimerChart({ id, points, events }) {
  if (!points || !points.length) return null;
  const t0 = points[0].t;
  const data = points.map((p) => ({ s: Math.round(((p.t - t0) / 1000) * 10) / 10, remaining: p.value_s }));
  const marks = (events || []).filter((e) => ["reset", "restart_after_reload", "restart_after_expiry", "increase"].includes(e.type) && e.timer === id);
  const reloads = (events || []).filter((e) => e.type === "consistent_across_reload" && e.timer === id);
  return (
    <div className="card">
      <h3>Timer progression <span className="small muted">{id}</span></h3>
      <ResponsiveContainer width="100%" height={240}>
        <LineChart data={data} margin={{ left: 0, right: 12, bottom: 18, top: 16 }}>
          <CartesianGrid stroke="#3a3a7a" strokeDasharray="3 3" />
          <XAxis dataKey="s" type="number" domain={["dataMin", "dataMax"]} stroke="#b9b9dd" label={{ value: "seconds since first reading", position: "insideBottom", offset: -8, fill: "#b9b9dd", fontSize: 12 }} height={46} />
          <YAxis stroke="#b9b9dd" label={{ value: "remaining (s)", angle: -90, position: "insideLeft", fill: "#b9b9dd", fontSize: 12 }} />
          <Tooltip contentStyle={{ background: "#16163f", border: "1px solid #3a3a7a" }} />
          <Line type="linear" dataKey="remaining" stroke="#22e4ff" dot={false} strokeWidth={2} isAnimationActive={false} />
          {marks.map((e, i) => <ReferenceLine key={"m" + i} x={Math.round(((e.t - t0) / 1000) * 10) / 10} stroke="#ff3ea5" strokeDasharray="4 3" label={{ value: e.type.replace(/_/g, " "), fill: "#ff3ea5", fontSize: 11, position: "top" }} />)}
        </LineChart>
      </ResponsiveContainer>
      <p className="small muted">Expected for a real deadline: a straight line falling one second per second. Pink dashed lines mark detected resets/restarts{reloads.length ? `; ${reloads.length} reload(s) kept the countdown consistent` : ""}.</p>
    </div>
  );
}
