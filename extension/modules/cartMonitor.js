/* Cart behaviour monitor. OBSERVES ONLY: never clicks, ticks, or edits anything. */
(function () {
  const DPD = window.DPD;
  const options = new Map();   // key -> option record (initial state captured at first sight)
  const additions = [];
  let baselineRows = null;
  let lastBadge = null;
  const ADDON = /insurance|protection|warranty|care plan|donat|extended|priority|gift wrap|express|add[- ]?on|premium|membership|subscribe|newsletter|marketing|promotional|offers? and updates|partners/i;
  const ROW_SEL = "[class*=cart-item],[class*=cartItem],[class*=line-item],[data-cart-item],[class*=basket-item],[class*=cart_item],tr.cart_item,li[class*=cart]";
  const BADGE_SEL = "[class*=cart-count],[class*=cart-badge],[class*=cartCount],#cart-count,[data-cart-count]";

  function labelOf(inp) {
    let t = "";
    if (inp.labels && inp.labels.length) t = Array.from(inp.labels).map((l) => l.textContent).join(" ");
    if (!t) { const l = inp.closest("label"); if (l) t = l.textContent; }
    if (!t) t = inp.getAttribute("aria-label") || "";
    if (!t && inp.parentElement) t = inp.parentElement.textContent;
    return DPD.cleanText(t).slice(0, 140);
  }

  function scanOptions() {
    document.querySelectorAll("input[type=checkbox],input[type=radio]").forEach((inp) => {
      if (inp.disabled) return;
      const label = labelOf(inp);
      const box = inp.closest("label,li,tr,div") || inp.parentElement;
      const price = DPD.moneyIn(label)[0] ?? DPD.moneyIn(DPD.cleanText(box ? box.textContent : "").slice(0, 200))[0] ?? null;
      const key = DPD.cssPath(inp) + "|" + label.slice(0, 40);
      let rec = options.get(key);
      if (!rec) {
        if (!(inp.checked || price || ADDON.test(label))) return; // ignore irrelevant controls
        rec = { label, price, preselected: !!inp.checked && !DPD.wasInteracted(inp), kind: inp.type, element: DPD.cssPath(inp), t: Date.now(), user_interacted: false };
        options.set(key, rec);
      }
      if (DPD.wasInteracted(inp)) rec.user_interacted = true;
    });
  }

  function rowName(row) { return DPD.cleanText(row.textContent).replace(/[\d₹$€£.,]+/g, "").trim().slice(0, 80) || "item"; }

  function scanAdditions() {
    const rows = Array.from(document.querySelectorAll(ROW_SEL)).filter(DPD.isVisible);
    if (baselineRows === null) { baselineRows = new Set(rows); }
    else {
      rows.forEach((r) => {
        if (baselineRows.has(r)) return;
        baselineRows.add(r);
        const act = DPD.recentAction(5000, /add|cart|buy|bag|quantity|qty|\+|plus|apply|move|save|update|select/i) || DPD.anyRecentAction(1500);
        additions.push({ name: rowName(r), price: DPD.moneyIn(r.textContent)[0] ?? null, user_action: !!act, element: DPD.cssPath(r), t: Date.now() });
      });
    }
    const badge = document.querySelector(BADGE_SEL);
    if (badge) {
      const n = parseInt(DPD.cleanText(badge.textContent), 10);
      if (!isNaN(n)) {
        if (lastBadge !== null && n > lastBadge && !DPD.recentAction(5000)) additions.push({ name: "Cart count increased from " + lastBadge + " to " + n, price: null, user_action: false, element: DPD.cssPath(badge), t: Date.now() });
        lastBadge = n;
      }
    }
  }

  DPD.cart = {
    scan() { scanOptions(); scanAdditions(); },
    exportOptions: () => Array.from(options.values()).slice(0, 60),
    exportAdditions: () => additions.slice(-60),
    clear() { options.clear(); additions.length = 0; baselineRows = null; lastBadge = null; },
    count: () => options.size,
  };
})();
