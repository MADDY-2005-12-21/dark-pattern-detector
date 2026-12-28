/* Countdown timer tracker: finds countdown text, records timestamped readings, survives reloads via storage. */
(function () {
  const DPD = window.DPD;
  const CONTEXT_RE = /timer|countdown|count-down|ends? in|ending|hurry|limited|offer|sale|deal|expires?|remaining|time left|left\b|only|flash|clock/i;
  const MAX_OBS = 2500;

  let graceUntil = 0; // ignore readings briefly after start: pages often show a placeholder before their script runs
  const tracks = new Map(); // id -> {id,label,element,el,obs[],reload_events[],lastPush}

  function contextOf(el) {
    let label = "", cur = el;
    for (let i = 0; i < 3 && cur && cur !== document.body; i++, cur = cur.parentElement) {
      const t = DPD.cleanText(cur.textContent);
      if (t.length <= 140) label = t; else break;
    }
    const attrs = [el.id, el.className && el.className.baseVal === undefined ? el.className : "", el.parentElement && el.parentElement.className, el.getAttribute("aria-label")].join(" ");
    return { label: label.slice(0, 120), attrs };
  }

  function candidateElements(root) {
    const sel = "span,div,p,strong,b,time,li,em,small,td,h1,h2,h3,h4,h5,h6,[class*=timer],[class*=count],[id*=timer],[id*=count]";
    const list = root.nodeType === 1 && root.matches && root.matches(sel) ? [root] : [];
    return list.concat(Array.from(root.querySelectorAll ? root.querySelectorAll(sel) : []));
  }

  function scan(root) {
    root = root || document.body;
    if (!root) return;
    const parsed = new Map();
    for (const el of candidateElements(root)) {
      if (el.children.length > 8) continue;
      const text = DPD.cleanText(el.textContent);
      if (!text || text.length > 80) continue;
      const ctx = contextOf(el);
      const withCtx = CONTEXT_RE.test(ctx.attrs + " " + ctx.label);
      const v = DPD.parseTimerText(text, withCtx);
      if (v === null || v > 60 * 86400) continue;
      if (!DPD.isVisible(el)) continue;
      parsed.set(el, { v, text, ctx });
    }
    for (const [el, info] of parsed) {
      // prefer the deepest element that parses: skip if a descendant also parses to the same time
      let hasChild = false;
      for (const other of parsed.keys()) if (other !== el && el.contains(other)) { hasChild = true; break; }
      if (hasChild) continue;
      const id = DPD.cssPath(el);
      let tr = tracks.get(id);
      if (!tr) {
        tr = { id, label: info.ctx.label, element: id, el, obs: [], reload_events: [], lastPush: 0, lastValue: null };
        tracks.set(id, tr);
      } else {
        tr.el = el;
      }
    }
  }

  function sample() {
    const now = Date.now();
    if (now < graceUntil) return;
    for (const tr of tracks.values()) {
      if (!tr.el || !tr.el.isConnected) { continue; }
      const text = DPD.cleanText(tr.el.textContent);
      const v = DPD.parseTimerText(text, true);
      if (v === null) continue;
      if (v !== tr.lastValue || now - tr.lastPush >= 3000) {
        tr.obs.push({ t: now, value_s: v, raw: text.slice(0, 40) });
        tr.lastValue = v;
        tr.lastPush = now;
        if (tr.obs.length > MAX_OBS) tr.obs.splice(1, tr.obs.length - MAX_OBS + 100);
      }
    }
  }

  function restore(saved, now) {
    if (!saved) return;
    for (const [id, s] of Object.entries(saved)) {
      tracks.set(id, { id, label: s.label, element: s.element, el: null, obs: s.obs || [], reload_events: (s.reload_events || []).concat(s.obs && s.obs.length ? [now] : []), lastPush: 0, lastValue: null });
    }
  }

  function serialize() {
    const out = {};
    for (const [id, t] of tracks) out[id] = { label: t.label, element: t.element, obs: t.obs, reload_events: t.reload_events };
    return out;
  }

  DPD.timers = {
    scan, sample, restore, serialize, setGrace: (ms) => { graceUntil = Date.now() + ms; },
    export: () => Array.from(tracks.values()).filter((t) => t.obs.length).map((t) => ({ id: t.id, label: t.label, element: t.element, obs: t.obs, reload_events: t.reload_events })),
    clear: () => tracks.clear(),
    count: () => tracks.size,
    readings: () => Array.from(tracks.values()).reduce((n, t) => n + t.obs.length, 0),
  };
})();
