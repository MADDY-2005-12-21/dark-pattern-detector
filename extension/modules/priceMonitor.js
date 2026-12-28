/* Price and offer tracking. Records offers over time, additional charges, stage totals and earlier disclosures. */
(function () {
  const DPD = window.DPD;
  const offers = new Map();   // id -> {id, element, obs[]}
  let charges = [], totals = [], disclosures = [];
  const chargeKeys = new Set(), discKeys = new Set();

  const CHARGE_KIND = [
    [/convenience/i, "convenience"], [/handling/i, "handling"], [/processing/i, "processing"], [/platform/i, "service"],
    [/service (?:fee|charge)/i, "service"], [/packag/i, "packaging"], [/shipping|delivery/i, "shipping"], [/\b(?:gst|vat|tax)\b/i, "tax"],
    [/surcharge|admin|booking fee|\bfee\b|\bcharge\b/i, "fee"],
  ];
  const CHARGE_LINE = /(convenience|handling|processing|platform|service|packaging|packing|shipping|delivery|gst|vat|tax|surcharge|admin|booking)[^\d₹$€£]{0,30}(?:fee|charges?)?[^\d₹$€£]{0,12}((?:₹|Rs\.?|INR|\$|€|£)\s?\d[\d,]*(?:\.\d{1,2})?)/i;
  const TOTAL_LINE = /(order total|grand total|total payable|amount payable|you pay|total amount|^total\b|\btotal:)[^\d₹$€£]{0,15}((?:₹|Rs\.?|INR|\$|€|£)\s?\d[\d,]*(?:\.\d{1,2})?)/i;
  const DISCLOSE = /(plus|excl\.?|excluding|extra|additional)\s+(?:shipping|tax|taxes|fees?|charges)|(?:fees?|charges|taxes)\s+(?:may |will )?(?:apply|extra|added|at checkout)|(?:convenience|handling|service|processing) (?:fee|charge)[^.]{0,40}(?:added|apply|applicable|at checkout)|shipping calculated at checkout/i;
  const EXPIRED = /sold out|out of stock|offer (?:has )?(?:expired|ended)|deal (?:has )?(?:expired|ended)|no longer available|unavailable|expired/i;
  const BUY = /add to cart|add to bag|buy now|buy it now|purchase|order now|checkout|add to basket/i;

  function kindOf(label) { for (const [re, k] of CHARGE_KIND) if (re.test(label)) return k; return "other"; }
  const isStruck = (el) => /^(DEL|S|STRIKE)$/.test(el.tagName) || /line-through/.test(getComputedStyle(el).textDecorationLine || getComputedStyle(el).textDecoration || "");

  function purchaseAvailable(container) {
    const scope = container || document.body;
    const buttons = Array.from(scope.querySelectorAll("button,input[type=submit],a,[role=button]")).filter(DPD.isVisible);
    const buy = buttons.filter((b) => BUY.test(DPD.cleanText(b.innerText || b.value || "")));
    const enabled = buy.some((b) => !b.disabled && b.getAttribute("aria-disabled") !== "true");
    const txt = DPD.cleanText((scope.innerText || "").slice(0, 3000));
    return enabled && !EXPIRED.test(txt);
  }

  function scanOffers() {
    const base = Array.from(document.querySelectorAll("[class*=price],[id*=price],[class*=amount],[class*=deal],[itemprop=price],del,s,strike"));
    const set = new Set();
    for (const el of base) {
      set.add(el);
      el.querySelectorAll("*").forEach((d) => set.add(d));
    }
    // keep deepest elements whose own text is a short money string
    let cands = Array.from(set).filter((el) => {
      if (!DPD.isVisible(el)) return false;
      const text = DPD.cleanText(el.textContent);
      return text.length <= 40 && DPD.moneyIn(text).length > 0;
    });
    cands = cands.filter((el) => !cands.some((o) => o !== el && el.contains(o)));
    const groups = new Map();
    for (const el of cands) {
      let box = el.parentElement;
      for (let i = 0; i < 3 && box && box.parentElement && box.querySelectorAll("del,s,strike,[class*=price]").length < 2; i++) box = box.parentElement;
      box = box || el;
      if (!groups.has(box)) groups.set(box, []);
      groups.get(box).push({ el, vals: DPD.moneyIn(DPD.cleanText(el.textContent)), struck: isStruck(el) });
    }
    let n = 0;
    for (const [box, items] of groups) {
      if (n++ >= 3) break;
      const current = items.find((i) => !i.struck);
      if (!current) continue;
      const original = items.find((i) => i.struck && i.vals[0] !== current.vals[0]);
      const boxText = DPD.cleanText(box.innerText || box.textContent).slice(0, 300);
      const dm = boxText.match(/\d{1,3}\s?%\s?off|save\s+(?:₹|Rs\.?|\$|€|£)\s?\d[\d,]*/i);
      const id = DPD.cssPath(box);
      let tr = offers.get(id);
      if (!tr) { tr = { id, element: id, obs: [], lastKey: "", lastPush: 0 }; offers.set(id, tr); }
      const obs = { t: Date.now(), price: current.vals[0], original_price: original ? original.vals[0] : null, discount_text: dm ? dm[0] : "", text: boxText.slice(0, 120), available: purchaseAvailable(box.closest("form,main,section,article") || document.body) };
      const key = [obs.price, obs.original_price, obs.available].join("|");
      if (key !== tr.lastKey || Date.now() - tr.lastPush >= 5000) {
        tr.obs.push(obs); tr.lastKey = key; tr.lastPush = Date.now();
        if (tr.obs.length > 2500) tr.obs.splice(1, 200);
      }
      if (DPD.pageStage() === "product" && !totals.some((t) => t.stage === "product")) {
        totals.push({ stage: "product", amount: obs.price, t: obs.t, element: id, key: "Tproduct" + obs.price });
        chargeKeys.add("Tproduct" + obs.price);
      }
    }
  }

  function scanChargesAndDisclosures() {
    const stage = DPD.pageStage();
    const els = Array.from(document.querySelectorAll("tr,li,div,p,span,dd,dt,td,small")).filter((e) => e.children.length <= 6);
    for (const el of els) {
      const text = DPD.cleanText(el.textContent);
      if (text.length < 4 || text.length > 140 || !DPD.isVisible(el)) continue;
      if (stage !== "product") {
        const tm = text.match(TOTAL_LINE);
        if (tm) {
          const amt = DPD.parseMoney(tm[2]);
          const key = "T" + stage + amt;
          if (amt !== null && !chargeKeys.has(key)) { chargeKeys.add(key); totals.push({ stage, amount: amt, t: Date.now(), element: DPD.cssPath(el), key }); }
        }
        const cm = text.match(CHARGE_LINE);
        if (cm) {
          const amt = DPD.parseMoney(cm[2]);
          const key = "C" + stage + cm[1].toLowerCase() + amt;
          if (amt !== null && amt > 0 && !chargeKeys.has(key)) { chargeKeys.add(key); charges.push({ kind: kindOf(text), amount: amt, stage, text: text.slice(0, 80), t: Date.now(), element: DPD.cssPath(el), key }); }
        }
      }
      if (DISCLOSE.test(text)) {
        const key = stage + text.slice(0, 60);
        if (!discKeys.has(key)) { discKeys.add(key); disclosures.push({ text: text.slice(0, 160), stage, t: Date.now(), element: DPD.cssPath(el), key }); }
      }
    }
  }

  DPD.prices = {
    scan() { scanOffers(); scanChargesAndDisclosures(); },
    sampleOffers: scanOffers,
    restore(offerState, stageState) {
      if (offerState) for (const [id, s] of Object.entries(offerState)) offers.set(id, { id, element: s.element, obs: s.obs || [], lastKey: "", lastPush: 0 });
      if (stageState) {
        charges = stageState.charges || []; totals = stageState.totals || []; disclosures = stageState.disclosures || [];
        charges.forEach((c) => c.key && chargeKeys.add(c.key));
        totals.forEach((t) => t.key && chargeKeys.add(t.key));
        disclosures.forEach((d) => d.key && discKeys.add(d.key));
      }
    },
    serializeOffers() { const o = {}; for (const [id, t] of offers) o[id] = { element: t.element, obs: t.obs }; return o; },
    serializeStages: () => ({ charges, totals, disclosures }),
    exportOffers: () => Array.from(offers.values()).filter((o) => o.obs.length).map((o) => ({ id: o.id, element: o.element, obs: o.obs })),
    exportStages: () => ({ charges: charges.slice(-100), totals: totals.slice(-50), disclosures: disclosures.slice(-50) }),
    clear() { offers.clear(); charges = []; totals = []; disclosures = []; chargeKeys.clear(); discKeys.clear(); },
    count: () => offers.size,
  };
})();
