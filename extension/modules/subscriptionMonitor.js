/* Subscription / free-trial language scanner (text + visibility metadata; no form values are read). */
(function () {
  const DPD = window.DPD;
  const KEY = /trial|subscri|renew|recurring|per month|per year|\/\s?(?:mo|month|yr|year)\b|billed|auto-?pay|cancel/i;
  const seen = new Map();

  function scan() {
    const els = document.querySelectorAll("p,span,small,label,div,li,td,a,em,i,sub,sup,footer,button,h1,h2,h3");
    for (const el of els) {
      if (seen.size >= 40) break;
      if (el.children.length > 6 || el.closest("script,style,textarea,input,select,[contenteditable=true]")) continue;
      const text = DPD.cleanText(el.textContent);
      if (text.length < 12 || text.length > 400 || !KEY.test(text)) continue;
      if (seen.has(text) || !DPD.isVisible(el)) continue;
      // keep deepest element only
      if (Array.from(el.children).some((c) => KEY.test(c.textContent || "") && DPD.cleanText(c.textContent).length > 11)) continue;
      const cs = getComputedStyle(el);
      seen.set(text, { text: text.slice(0, 400), element: DPD.cssPath(el), font_px: Math.round(parseFloat(cs.fontSize) * 10) / 10, contrast: DPD.contrast(el), opacity: DPD.effectiveOpacity(el), t: Date.now() });
    }
  }

  DPD.subscription = {
    scan,
    export: () => Array.from(seen.values()),
    clear: () => seen.clear(),
    count: () => seen.size,
  };
})();
