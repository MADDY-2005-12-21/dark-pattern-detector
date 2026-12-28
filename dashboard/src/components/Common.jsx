import React, { useEffect, useState } from "react";

export const VERDICT_LABEL = { normal: "Normal", suspicious: "Suspicious", strong_evidence: "Strong evidence", inconclusive: "Inconclusive" };
export const VERDICT_COLOR = { normal: "#22e4ff", suspicious: "#a56bff", strong_evidence: "#ff3ea5", inconclusive: "#b9b9dd" };
export const STRENGTH_LABEL = { none: "none", low: "low", moderate: "moderate", high: "high" };

export const displayDomain = (domain) => domain === "127.0.0.1:8080" ? "localhost:8080" : domain;

export const Pill = ({ v }) => <span className={"pill " + v}>{VERDICT_LABEL[v] || v}</span>;

export function useLoad(fn, deps = []) {
  const [state, set] = useState({ loading: true, data: null, error: null });
  useEffect(() => {
    let alive = true;
    set((s) => ({ ...s, loading: true, error: null }));
    fn().then((data) => alive && set({ loading: false, data, error: null })).catch((e) => alive && set({ loading: false, data: null, error: String(e.message || e) }));
    return () => { alive = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);
  return state;
}

export const ErrorBox = ({ error }) => error ? <div className="err"><b>Could not reach the backend.</b> {error}<br /><span className="small muted">Start it with <code>uvicorn app.main:app</code> in <code>backend/</code> (see docs/installation.md).</span></div> : null;
export const fmtTime = (ms) => ms ? new Date(ms).toLocaleTimeString() : "-";
export const fmtDate = (iso) => new Date(iso).toLocaleString();
export const Empty = ({ children }) => <div className="empty">{children}</div>;
