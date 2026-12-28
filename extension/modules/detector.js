/* DOM scanner: UI component counts and popup tracking. Reads structure only; never reads input values. */
(function () {
  const DPD = window.DPD;
  const seen = new WeakSet();
  const popups = [];

  function counts() {
    const q = (s) => Array.from(document.querySelectorAll(s)).filter(DPD.isVisible).length;
    return {
      buttons: q("button,[role=button],input[type=button],input[type=submit]"),
      checkboxes: q("input[type=checkbox],[role=checkbox]"),
      inputs: q("input:not([type=checkbox]):not([type=radio]):not([type=button]):not([type=submit]):not([type=hidden]),textarea,select"),
      popups: findPopupEls().length,
    };
  }

  function findPopupEls() {
    const out = new Set(document.querySelectorAll("dialog[open],[role=dialog],[role=alertdialog],[aria-modal=true]"));
    const vw = innerWidth, vh = innerHeight;
    document.querySelectorAll("div,section,aside").forEach((el) => {
      const cs = getComputedStyle(el);
      if ((cs.position === "fixed" || cs.position === "absolute") && parseInt(cs.zIndex || "0", 10) >= 1000) {
        const r = el.getBoundingClientRect();
        if (r.width * r.height >= 0.12 * vw * vh && r.width > 150 && r.height > 100 && DPD.isVisible(el) && DPD.cleanText(el.textContent).length > 5) out.add(el);
      }
    });
    return Array.from(out).filter(DPD.isVisible).filter((el) => !Array.from(out).some((o) => o !== el && o.contains(el)));
  }

  function closeInfo(el) {
    const cands = Array.from(el.querySelectorAll("button,[role=button],a,span,div,svg,i")).filter((c) => {
      const label = ((c.getAttribute("aria-label") || "") + " " + (c.className && c.className.baseVal === undefined ? c.className : "") + " " + DPD.cleanText(c.textContent)).toLowerCase();
      return /(^|\W)(close|dismiss|cancel)(\W|$)|^\s*[x×✕✖]\s*$/.test(label) && c.children.length < 3;
    });
    if (!cands.length) return { has_close: false };
    const c = cands.sort((a, b) => a.getBoundingClientRect().width - b.getBoundingClientRect().width)[0];
    const r = c.getBoundingClientRect();
    const px = Math.min(r.width, r.height);
    const contrast = DPD.contrast(c);
    return { has_close: true, close_px: Math.round(px * 10) / 10, close_low_contrast: contrast !== null && contrast < 2 };
  }

  function scanPopups() {
    findPopupEls().forEach((el) => {
      if (seen.has(el)) return;
      seen.add(el);
      const r = el.getBoundingClientRect();
      const pct = Math.min(100, Math.round(((Math.max(0, r.width) * Math.max(0, r.height)) / (innerWidth * innerHeight)) * 100));
      const clone = el.cloneNode(true);
      clone.querySelectorAll("input,textarea,select,script,style").forEach((n) => n.remove()); // never include form contents
      popups.push(Object.assign({
        text: DPD.cleanText(clone.textContent).slice(0, 300), element: DPD.cssPath(el), t: Date.now(),
        appeared_without_action: !DPD.anyRecentAction(1500), covers_viewport_pct: pct,
      }, closeInfo(el)));
    });
  }

  DPD.detector = { counts, scanPopups, popups: () => popups.slice(), restore: (arr) => { /* popups are per-page-load */ } };
})();
