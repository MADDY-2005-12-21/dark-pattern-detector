export const API = "http://127.0.0.1:8000";

async function req(path, init) {
  const res = await fetch(API + path, init);

  if (!res.ok) {
    throw new Error(
      `${res.status} ${res.statusText}: ${(await res.text()).slice(0, 160)}`
    );
  }

  return res.json();
}

export const getStats = () => req("/api/statistics");

export const getHistory = (q = {}) => {
  const p = new URLSearchParams(
    Object.entries(q).filter(([, v]) => v)
  );
  return req("/api/history?" + p.toString());
};

export const getAnalysis = (id) =>
  req(`/api/analysis/${id}`);

export const getFeedback = () =>
  req("/api/feedback");

export const postFeedback = (body) =>
  req("/api/feedback", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body)
  });

export const deleteAnalysis = (id) =>
  req(`/api/analysis/${id}`, { method: "DELETE" });

export const screenshotUrl = (id, annotated) =>
  `${API}/api/analysis/${id}/screenshot${annotated ? "?annotated=true" : ""}`;
