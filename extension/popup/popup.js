const $ = (id) => document.getElementById(id);
const send = (msg) => chrome.runtime.sendMessage(msg);
const LABEL = { normal: "Normal", suspicious: "Suspicious", strong_evidence: "Strong evidence", inconclusive: "Inconclusive" };
let tab, settings, lastAnalysisId = null;

function say(t) { $("msg").textContent = t || ""; }
function esc(s) { const d = document.createElement("div"); d.textContent = s; return d.innerHTML; }

function renderStats(st) {
  const items = st ? [["Timers", st.timers], ["Readings", st.readings], ["Offers", st.offers], ["Options", st.options], ["Sub. text", st.subscription], ["Popups", st.popups]] : [];
  $("stats").innerHTML = items.map(([k, v]) => `<div><b>${v}</b>${k}</div>`).join("");
}

function renderResult(last) {
  if (!last || !last.analysis) { $("result").classList.add("hidden"); return; }
  const a = last.analysis;
  lastAnalysisId = a.id;
  $("result").classList.remove("hidden");
  $("verdict").textContent = LABEL[a.verdict];
  $("verdict").className = "pill v-" + a.verdict;
  $("summary").textContent = a.summary;
  $("findings").innerHTML = (a.results || []).filter((r) => r.verdict !== "normal").slice(0, 5).map((r) => `<li><b>${esc(r.label)}</b> (${LABEL[r.verdict].toLowerCase()}): ${esc(r.explanation)}</li>`).join("") || "<li>No flagged findings.</li>";
  const v = a.visual || {};
  $("vis").textContent = v.status === "ready" ? `Visual detector found ${Object.entries(v.counts || {}).map(([k, n]) => n + " " + k).join(", ") || "no components"} (components only, not a verdict).` : (last.screenshotNote || (v.status ? "Visual detector: " + v.status.replace(/_/g, " ") + "." : ""));
  $("open").href = `${settings.dashboardUrl}/#/analysis/${a.id}`;
}

async function refresh() {
  const r = await send({ type: "STATUS", tabId: tab.id });
  const st = r.status;
  const on = !!(st && st.active);
  $("state").textContent = on ? "monitoring" : "off";
  $("state").className = "pill" + (on ? " on" : "");
  $("toggle").textContent = on ? "Stop monitoring" : "Start monitoring";
  $("toggle").className = on ? "" : "primary";
  $("analyze").disabled = !on;
  renderStats(st);
  renderResult(r.last);
}

async function init() {
  [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  if (!tab || !/^https?:/.test(tab.url || "")) { say("Open an http(s) shopping page to use the detector."); $("toggle").disabled = true; }
  else $("site").textContent = new URL(tab.url).host;
  const h = await send({ type: "HEALTH" });
  settings = h.settings || { backendUrl: "", dashboardUrl: "http://localhost:5173" };
  $("backendUrl").value = settings.backendUrl; $("dashboardUrl").value = settings.dashboardUrl;
  if (h.ok) { $("backend").textContent = "backend online"; $("backend").className = "pill ok"; }
  else { $("backend").textContent = "backend offline"; $("backend").className = "pill bad"; say("Start the backend (see docs/installation.md). " + (h.error || "")); }
  if (tab) await refresh();
}

$("toggle").onclick = async () => {
  const on = $("toggle").textContent.startsWith("Stop");
  say(on ? "Stopping…" : "Starting… keep the page open and optionally reload it a few times.");
  const r = await send({ type: on ? "STOP" : "START", tabId: tab.id });
  say(r.ok ? "" : "Error: " + r.error);
  refresh();
};
$("analyze").onclick = async () => {
  $("analyze").disabled = true; say("Analysing…");
  const r = await send({ type: "ANALYZE", tabId: tab.id, windowId: tab.windowId });
  say(r.ok ? (r.screenshotNote || "") : "Error: " + r.error);
  await refresh();
};
$("reset").onclick = async () => { await send({ type: "RESET", tabId: tab.id }); say("Observations cleared for this site."); refresh(); };
$("wrong").onclick = async () => {
  if (!lastAnalysisId) return;
  const r = await send({ type: "FEEDBACK", body: { analysis_id: lastAnalysisId, agrees: false, comment: "Reported from the extension popup" } });
  say(r.ok ? "Thanks - feedback stored." : "Error: " + r.error);
};
$("save").onclick = async () => {
  await send({ type: "SETTINGS", settings: { backendUrl: $("backendUrl").value.trim(), dashboardUrl: $("dashboardUrl").value.trim() } });
  say("Saved."); init();
};
setInterval(() => { if (tab) refresh(); }, 2000);
init();
