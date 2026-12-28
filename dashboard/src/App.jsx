import React, { useEffect, useState } from "react";
import Overview from "./pages/Overview.jsx";
import History from "./pages/History.jsx";
import AnalysisDetail from "./pages/AnalysisDetail.jsx";
import Analytics from "./pages/Analytics.jsx";
import Feedback from "./pages/Feedback.jsx";

const NAV = [["#/", "Overview"], ["#/history", "Analysis history"], ["#/analytics", "Analytics"], ["#/feedback", "Feedback"]];

export default function App() {
  const [hash, setHash] = useState(window.location.hash || "#/");
  useEffect(() => { const f = () => setHash(window.location.hash || "#/"); window.addEventListener("hashchange", f); return () => window.removeEventListener("hashchange", f); }, []);
  const m = hash.match(/^#\/analysis\/(\d+)/);
  let page;
  if (m) page = <AnalysisDetail id={Number(m[1])} />;
  else if (hash.startsWith("#/history")) page = <History />;
  else if (hash.startsWith("#/analytics")) page = <Analytics />;
  else if (hash.startsWith("#/feedback")) page = <Feedback />;
  else page = <Overview />;
  const active = m ? "#/history" : NAV.find(([h]) => h !== "#/" && hash.startsWith(h))?.[0] || "#/";
  return (
    <div className="layout">
      <nav className="side">
        <h1>Dark Pattern Detector</h1>
        {NAV.map(([h, l]) => <a key={h} href={h} className={active === h ? "active" : ""}>{l}</a>)}
      </nav>
      <main className="main">{page}</main>
      <div className="watermark">MADHAVAN AI&amp;DS</div>
    </div>
  );
}
