/* Backend client (ES module, used by the background service worker only). */
export const DEFAULTS = { backendUrl: "https://backend-production-cd29ea09.up.railway.app", dashboardUrl: "https://dark-pattern-detector-dashboard.vercel.app" };

export async function getSettings() {
  const s = await chrome.storage.local.get(["backendUrl", "dashboardUrl"]);
  return { backendUrl: (s.backendUrl || DEFAULTS.backendUrl).replace(/\/$/, ""), dashboardUrl: (s.dashboardUrl || DEFAULTS.dashboardUrl).replace(/\/$/, "") };
}

async function request(path, init = {}, timeoutMs = 20000) {
  const { backendUrl } = await getSettings();
  const ctl = new AbortController();
  const timer = setTimeout(() => ctl.abort(), timeoutMs);
  try {
    const res = await fetch(backendUrl + path, { ...init, signal: ctl.signal });
    if (!res.ok) throw new Error(`Backend returned ${res.status}: ${(await res.text()).slice(0, 200)}`);
    return await res.json();
  } catch (e) {
    if (e.name === "AbortError") throw new Error("Backend request timed out");
    throw e;
  } finally { clearTimeout(timer); }
}

export const health = () => request("/api/health", {}, 4000);
export const analyzeEvidence = (payload) => request("/api/analyze/evidence", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
export const getAnalysis = (id) => request(`/api/analysis/${id}`);
export async function uploadScreenshot(analysisId, dataUrl) {
  const blob = await (await fetch(dataUrl)).blob();
  const fd = new FormData();
  fd.append("file", blob, "screenshot.png");
  fd.append("analysis_id", String(analysisId));
  return request("/api/analyze/screenshot", { method: "POST", body: fd }, 60000);
}
export const sendFeedback = (body) => request("/api/feedback", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
