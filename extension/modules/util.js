/* Shared helpers. All modules live on window.DPD (content-script isolated world). */
(function () {
  const DPD = (window.DPD = window.DPD || {});

  DPD.now = () => Date.now();

  DPD.cssPath = function (el) {
    if (!el || el.nodeType !== 1) return "";
    const parts = [];
    let cur = el;
    for (let depth = 0; cur && cur.nodeType === 1 && depth < 4 && cur !== document.body; depth++) {
      let s = cur.tagName.toLowerCase();
      if (cur.id) { parts.unshift(s + "#" + CSS.escape(cur.id)); break; }
      const cls = (cur.getAttribute("class") || "").trim().split(/\s+/).filter(Boolean).slice(0, 2);
      if (cls.length) s += "." + cls.map((c) => CSS.escape(c)).join(".");
      const sib = cur.parentElement ? Array.from(cur.parentElement.children).filter((c) => c.tagName === cur.tagName) : [];
      if (sib.length > 1) s += ":nth-of-type(" + (sib.indexOf(cur) + 1) + ")";
      parts.unshift(s);
      cur = cur.parentElement;
    }
    return parts.join(" > ").slice(0, 300);
  };

  DPD.isVisible = function (el) {
    if (!el || !el.getBoundingClientRect) return false;
    const r = el.getBoundingClientRect();
    if (r.width < 1 || r.height < 1) return false;
    const cs = getComputedStyle(el);
    return cs.visibility !== "hidden" && cs.display !== "none" && parseFloat(cs.opacity) > 0.01;
  };

  DPD.cleanText = (s) => (s || "").replace(/\s+/g, " ").trim();

  /* ---- money ---- */
  DPD.MONEY_RE = /(?:₹|Rs\.?|INR|\$|€|£)\s?\d[\d,]*(?:\.\d{1,2})?|\d[\d,]*(?:\.\d{1,2})?\s?(?:USD|INR|EUR|GBP)\b/gi;
  DPD.parseMoney = function (s) {
    if (!s) return null;
    const m = String(s).match(/\d[\d,]*(?:\.\d{1,2})?/);
    if (!m) return null;
    const v = parseFloat(m[0].replace(/,/g, ""));
    return isFinite(v) ? v : null;
  };
  DPD.moneyIn = function (s) {
    const found = (s || "").match(DPD.MONEY_RE);
    return found ? found.map(DPD.parseMoney).filter((v) => v !== null) : [];
  };

  /* ---- timer text ---- */
  // returns seconds or null. twoPartOk: allow MM:SS (needs timer context to avoid clock times like 10:30)
  DPD.parseTimerText = function (text, twoPartOk) {
    if (!text) return null;
    const t = text.replace(/\u00a0/g, " ");
    let m = t.match(/(?:^|[^\d:.])(\d{1,3})\s*:\s*(\d{2})\s*:\s*(\d{2})(?![\d:]|\s?(?:am|pm))/i);
    if (m) return +m[1] * 3600 + +m[2] * 60 + +m[3];
    m = t.match(/(?:^|[^\d])(?:(\d+)\s*d(?:ays?)?\s*)?(\d+)\s*h(?:rs?|ours?)?\s*[: ]?\s*(\d+)\s*m(?:ins?|inutes?)?(?:\s*[: ]?\s*(\d+)\s*s(?:ecs?|econds?)?)?/i);
    if (m) return (+(m[1] || 0)) * 86400 + +m[2] * 3600 + +m[3] * 60 + +(m[4] || 0);
    if (twoPartOk) {
      m = t.match(/(?:^|[^\d:.])(\d{1,2})\s*:\s*(\d{2})(?![\d:]|\s?(?:am|pm))/i);
      if (m && +m[2] < 60) return +m[1] * 60 + +m[2];
      m = t.match(/(?:^|[^\d])(\d+)\s*m(?:ins?|inutes?)?\s*[: ]?\s*(\d+)\s*s(?:ecs?|econds?)?/i);
      if (m) return +m[1] * 60 + +m[2];
    }
    return null;
  };

  /* ---- colour contrast (WCAG ratio) ---- */
  function parseRGBA(c) {
    const m = (c || "").match(/rgba?\(([^)]+)\)/);
    if (!m) return null;
    const p = m[1].split(/[ ,\/]+/).filter(Boolean).map(parseFloat);
    return { r: p[0], g: p[1], b: p[2], a: p.length > 3 ? p[3] : 1 };
  }
  const lum = ({ r, g, b }) => {
    const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b);
  };
  DPD.contrast = function (el) {
    try {
      const fg = parseRGBA(getComputedStyle(el).color);
      let bg = null, cur = el;
      while (cur && cur.nodeType === 1) {
        const c = parseRGBA(getComputedStyle(cur).backgroundColor);
        if (c && c.a > 0.5) { bg = c; break; }
        cur = cur.parentElement;
      }
      if (!bg) bg = { r: 255, g: 255, b: 255, a: 1 };
      if (!fg) return null;
      const l1 = lum(fg), l2 = lum(bg);
      return Math.round(((Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05)) * 100) / 100;
    } catch (e) { return null; }
  };
  DPD.effectiveOpacity = function (el) {
    let o = 1, cur = el;
    for (let i = 0; cur && cur.nodeType === 1 && i < 4; i++, cur = cur.parentElement) o *= parseFloat(getComputedStyle(cur).opacity) || 1;
    return Math.round(o * 100) / 100;
  };

  /* ---- trusted user-interaction log (read-only; used to tell user actions from site scripts) ---- */
  const actions = [];
  const interacted = new WeakSet();
  function logAction(e) {
    if (!e.isTrusted) return;
    const t = e.target && e.target.closest ? e.target.closest("button,a,input,label,[role=button],select") || e.target : e.target;
    const text = DPD.cleanText((t && (t.innerText || t.value || t.getAttribute && t.getAttribute("aria-label"))) || "").slice(0, 80);
    actions.push({ t: Date.now(), text, tag: t && t.tagName ? t.tagName.toLowerCase() : "" });
    if (actions.length > 100) actions.shift();
    if (t) interacted.add(t);
  }
  ["pointerdown", "click", "keydown", "change", "touchstart"].forEach((ev) => document.addEventListener(ev, logAction, true));
  DPD.recentAction = (withinMs, re) => actions.slice().reverse().find((a) => Date.now() - a.t <= withinMs && (!re || re.test(a.text))) || null;
  DPD.wasInteracted = (el) => interacted.has(el) || (el.labels && Array.from(el.labels).some((l) => interacted.has(l)));
  DPD.anyRecentAction = (withinMs) => !!DPD.recentAction(withinMs);

  /* ---- storage ---- */
  DPD.store = {
    get: (k) => new Promise((res) => { try { chrome.storage.local.get(k, (v) => res(v ? v[k] : undefined)); } catch (e) { res(undefined); } }),
    set: (k, v) => new Promise((res) => { try { chrome.storage.local.set({ [k]: v }, () => res()); } catch (e) { res(); } }),
    remove: (k) => new Promise((res) => { try { chrome.storage.local.remove(k, () => res()); } catch (e) { res(); } }),
  };

  DPD.pageStage = function () {
    const u = (location.pathname + " " + location.search).toLowerCase();
    if (/checkout|payment|pay\b|place-?order|billing|review-order/.test(u)) return "checkout";
    if (/cart|basket|\bbag\b/.test(u)) return "cart";
    return "product";
  };
})();
