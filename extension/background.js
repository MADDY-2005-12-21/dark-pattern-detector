import { getSettings, health, analyzeEvidence, uploadScreenshot, getAnalysis, sendFeedback } from "./modules/api.js";

async function toTab(tabId, msg) {
  try {
    return await chrome.tabs.sendMessage(tabId, msg);
  } catch (e) {
    // content script missing (tab opened before install): inject it on demand (needs activeTab from a user gesture)
    await chrome.scripting.executeScript({ target: { tabId }, files: ["modules/util.js", "modules/detector.js", "modules/timer.js", "modules/priceMonitor.js", "modules/cartMonitor.js", "modules/subscriptionMonitor.js", "content.js"] });
    return await chrome.tabs.sendMessage(tabId, msg);
  }
}

async function analyze(tabId, windowId) {
  const col = await toTab(tabId, { type: "DPD_COLLECT" });
  if (!col || !col.ok) throw new Error("Could not collect page evidence");
  let result = await analyzeEvidence(col.payload);
  let screenshotNote = null;
  try {
    const dataUrl = await chrome.tabs.captureVisibleTab(windowId, { format: "png" }); // only on user-initiated analysis
    await uploadScreenshot(result.id, dataUrl);
    result = await getAnalysis(result.id);
  } catch (e) {
    screenshotNote = "Screenshot not analysed: " + (e.message || e);
  }
  const out = { ok: true, analysis: result, screenshotNote };
  await chrome.storage.local.set({ ["dpd:last:" + tabId]: out });
  return out;
}

async function setBadge(tabId, on) {
  try {
    await chrome.action.setBadgeText({ tabId, text: on ? "ON" : "" });
    await chrome.action.setBadgeBackgroundColor({ tabId, color: "#A56BFF" });
  } catch (e) { /* tab may be gone */ }
}

chrome.runtime.onMessage.addListener((msg, _sender, send) => {
  (async () => {
    try {
      switch (msg.type) {
        case "START": { const r = await toTab(msg.tabId, { type: "DPD_START" }); await setBadge(msg.tabId, true); send(r); break; }
        case "STOP": { const r = await toTab(msg.tabId, { type: "DPD_STOP" }); await setBadge(msg.tabId, false); send(r); break; }
        case "RESET": send(await toTab(msg.tabId, { type: "DPD_RESET" })); break;
        case "STATUS": {
          let st = null;
          try { st = await chrome.tabs.sendMessage(msg.tabId, { type: "DPD_STATUS" }); } catch (e) { st = { ok: false }; }
          const last = (await chrome.storage.local.get("dpd:last:" + msg.tabId))["dpd:last:" + msg.tabId] || null;
          send({ ok: true, status: st.status || null, last }); break;
        }
        case "ANALYZE": send(await analyze(msg.tabId, msg.windowId)); break;
        case "HEALTH": send({ ok: true, health: await health(), settings: await getSettings() }); break;
        case "FEEDBACK": send({ ok: true, r: await sendFeedback(msg.body) }); break;
        case "SETTINGS": await chrome.storage.local.set(msg.settings); send({ ok: true }); break;
        default: send({ ok: false, error: "unknown message" });
      }
    } catch (e) {
      send({ ok: false, error: String(e.message || e) });
    }
  })();
  return true;
});

chrome.tabs.onUpdated.addListener(async (tabId, info, tab) => {
  if (info.status !== "complete" || !tab.url || !/^https?:/.test(tab.url)) return;
  const key = "dpd:enabled:" + new URL(tab.url).origin;
  const on = (await chrome.storage.local.get(key))[key];
  setBadge(tabId, !!on);
});
