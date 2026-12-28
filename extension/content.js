/* Content-script orchestrator. Inert until the user enables monitoring for this site.
   OBSERVES ONLY: it never clicks, submits forms, purchases or changes the cart. */
(function () {
  if (window.__dpdLoaded) return;
  window.__dpdLoaded = true;
  const DPD = window.DPD;
  const MAX_AGE_MS = 30 * 60 * 1000;
  const origin = location.origin;
  const pageKey = "dpd:s:" + origin + location.pathname;
  const stageKey = "dpd:p:" + origin;
  const enabledKey = "dpd:enabled:" + origin;

  let active = false, starting = null, initialization = null;
  let observer = null, timers = [], startedAt = 0, scanQueued = false;

  function start() {
    if (active) return Promise.resolve();
    if (starting) return starting;

    starting = (async () => {
      startedAt = Date.now();
      const saved = await DPD.store.get(pageKey);
      const stage = await DPD.store.get(stageKey);
    const fresh = saved && Date.now() - (saved.lastActive || 0) < MAX_AGE_MS;
    if (fresh) { DPD.timers.restore(saved.timers, Date.now()); DPD.prices.restore(saved.offers, null); }
    if (stage && Date.now() - (stage.lastActive || 0) < MAX_AGE_MS) DPD.prices.restore(null, stage);
    DPD.timers.setGrace(1500);
      active = true;
    fullScan();
    timers.push(setInterval(() => { DPD.timers.sample(); }, 1000));
    timers.push(setInterval(() => { DPD.prices.sampleOffers(); DPD.detector.scanPopups(); }, 2000));
    timers.push(setInterval(() => { fullScan(); persist(); }, 5000));
    observer = new MutationObserver(() => {
      if (scanQueued) return;
      scanQueued = true;
      setTimeout(() => { scanQueued = false; if (active) { DPD.timers.scan(); DPD.detector.scanPopups(); DPD.cart.scan(); } }, 400);
    });
    observer.observe(document.documentElement, { childList: true, subtree: true });
    window.addEventListener("pagehide", persist);
    })().finally(() => {
      starting = null;
    });

    return starting;
  }

  function fullScan() {
    DPD.timers.scan(); DPD.timers.sample();
    DPD.prices.scan(); DPD.cart.scan(); DPD.subscription.scan(); DPD.detector.scanPopups();
  }

  function persist() {
    DPD.store.set(pageKey, { lastActive: Date.now(), timers: DPD.timers.serialize(), offers: DPD.prices.serializeOffers() });
    DPD.store.set(stageKey, Object.assign({ lastActive: Date.now() }, DPD.prices.serializeStages()));
  }

  function stop() {
    active = false;
    timers.forEach(clearInterval); timers = [];
    if (observer) { observer.disconnect(); observer = null; }
    persist();
  }

  async function reset() {
    DPD.timers.clear(); DPD.prices.clear(); DPD.cart.clear(); DPD.subscription.clear();
    await DPD.store.remove(pageKey); await DPD.store.remove(stageKey);
  }

  async function collect() {
    if (initialization) await initialization;
    if (starting) await starting;
    if (active) fullScan();
    const stages = DPD.prices.exportStages();
    // privacy: URL without query string/hash; no form values, passwords or payment fields are ever read
    return {
      url: location.origin + location.pathname, title: document.title.slice(0, 200), captured_at: Date.now(),
      timers: DPD.timers.export(), offers: DPD.prices.exportOffers(),
      charges: stages.charges, totals: stages.totals, disclosures: stages.disclosures,
      cart_options: DPD.cart.exportOptions(), cart_additions: DPD.cart.exportAdditions(),
      subscription: DPD.subscription.export(), popups: DPD.detector.popups(), dom_counts: DPD.detector.counts(),
    };
  }

  function status() {
    return { active, since: startedAt, timers: DPD.timers.count(), readings: DPD.timers.readings(), offers: DPD.prices.count(), options: DPD.cart.count(), subscription: DPD.subscription.count(), popups: DPD.detector.popups().length, stage: DPD.pageStage(), origin, url: location.origin + location.pathname };
  }

  chrome.runtime.onMessage.addListener((msg, _s, send) => {
    (async () => {
      switch (msg && msg.type) {
        case "DPD_START": await DPD.store.set(enabledKey, true); await start(); send({ ok: true, status: status() }); break;
        case "DPD_STOP": await DPD.store.remove(enabledKey); stop(); send({ ok: true, status: status() }); break;
        case "DPD_STATUS": send({ ok: true, status: status() }); break;
        case "DPD_COLLECT": send({ ok: true, payload: await collect() }); break;
        case "DPD_RESET": await reset(); send({ ok: true, status: status() }); break;
        default: send({ ok: false, error: "unknown message" });
      }
    })();
    return true;
  });

  initialization = DPD.store.get(enabledKey).then((on) => {
    if (on) return start();
  });
})();
