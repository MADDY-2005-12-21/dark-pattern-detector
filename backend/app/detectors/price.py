"""Hidden-cost and misleading-discount detectors (rule based)."""
import re
from ..schemas import EvidencePayload
from .common import Finding, EvidenceItem, strength_from_signals

# fee types that are normally expected / not by themselves deceptive
EXPECTED_KINDS = {"shipping", "tax", "gst", "vat", "delivery"}
STAGE_ORDER = {"product": 0, "cart": 1, "checkout": 2}


def detect_hidden_costs(p: EvidencePayload) -> Finding | None:
    if not p.charges and len({t.stage for t in p.totals}) < 2:
        return None
    f = Finding(category="hidden_cost", verdict="normal", evidence_strength="none", explanation="")
    limits = ["Prices are read from page text; currency, quantity and coupons can change totals legitimately."]
    disclosed_kinds = set()
    for d in p.disclosures:
        for k in re.findall(r"shipping|delivery|tax|gst|vat|fee|handling|convenience|service|processing|packaging|charges?", d.text.lower()):
            disclosed_kinds.add(k)
    generic_disclosed = any(k in disclosed_kinds for k in ("fee", "charge", "charges"))
    late = []
    for c in p.charges:
        if c.stage == "product":
            continue
        kind = c.kind.lower()
        if c.amount <= 0:
            continue
        disclosed = kind in disclosed_kinds or (generic_disclosed and kind not in EXPECTED_KINDS)
        if kind in EXPECTED_KINDS:
            f.evidence.append(EvidenceItem("charge", f"{kind.capitalize()} of {c.amount:g} shown at {c.stage} (usually expected).", c.t, c.element, {"kind": kind, "amount": c.amount, "disclosed_earlier": disclosed}))
            continue
        f.evidence.append(EvidenceItem("charge", f"'{c.text or kind}' charge of {c.amount:g} first shown at {c.stage}; earlier disclosure {'found' if disclosed else 'not found'}.", c.t, c.element, {"kind": kind, "amount": c.amount, "disclosed_earlier": disclosed}))
        if not disclosed:
            late.append(c)
    # total jump between stages
    by_stage = {}
    for t in sorted(p.totals, key=lambda x: x.t):
        by_stage.setdefault(t.stage, t)
    jump_pct = None
    stages = sorted(by_stage, key=lambda s: STAGE_ORDER[s])
    if len(stages) >= 2:
        a, b = by_stage[stages[0]], by_stage[stages[-1]]
        if a.amount > 0:
            jump_pct = (b.amount - a.amount) / a.amount * 100
            f.evidence.append(EvidenceItem("price_change", f"Displayed total changed from {a.amount:g} ({stages[0]}) to {b.amount:g} ({stages[-1]}), {jump_pct:+.1f}%.", b.t, b.element, {"from": a.amount, "to": b.amount, "pct": round(jump_pct, 1)}))
    undisclosed_sum = sum(c.amount for c in late)
    base = by_stage[stages[0]].amount if stages else None
    if not late:
        f.verdict = "normal"
        f.explanation = "Additional charges (if any) were expected types or were mentioned earlier."
        f.reasons = ["No undisclosed non-standard fees were found."]
    else:
        signals = ["undisclosed fee first shown late"]
        if len(late) >= 2:
            signals.append("several undisclosed fees")
        if base and undisclosed_sum / base >= 0.05:
            signals.append(f"fees add {undisclosed_sum / base * 100:.0f}% to the listed price")
        f.verdict = "strong_evidence" if len(signals) >= 3 else "suspicious"
        f.evidence_strength = strength_from_signals(len(signals))
        f.reasons = [s.capitalize() + "." for s in signals]
        f.explanation = "Charges not mentioned on earlier pages appeared late: " + ", ".join(f"{c.text or c.kind} ({c.amount:g})" for c in late) + "."
        f.element = late[0].element
        f.t = late[0].t
    if not stages or len(stages) < 2:
        limits.append("Only one purchase stage was observed, so the listed price could not be compared with the checkout total.")
    f.limitations = limits
    return f


def detect_misleading_discount(p: EvidencePayload) -> Finding | None:
    obs = [(tr, o) for tr in p.offers for o in tr.obs if o.original_price is not None or o.discount_text]
    if not obs:
        return None
    f = Finding(category="misleading_discount", verdict="normal", evidence_strength="none", explanation="Discount presentation matches the prices shown.")
    seen = set()
    bad = []
    for tr, o in obs:
        key = (o.price, o.original_price, o.discount_text)
        if key in seen:
            continue
        seen.add(key)
        if o.price is not None and o.original_price is not None:
            if o.original_price < o.price:
                bad.append((tr, o, "the 'original' price is lower than the current price"))
                continue
            m = re.search(r"(\d{1,3})\s*%", o.discount_text or "")
            if m and o.original_price > 0:
                actual = (o.original_price - o.price) / o.original_price * 100
                if abs(actual - float(m.group(1))) > 5:
                    bad.append((tr, o, f"claimed {m.group(1)}% off but prices imply {actual:.0f}%"))
    if bad:
        f.verdict = "suspicious"
        f.evidence_strength = "low" if len(bad) == 1 else "moderate"
        f.reasons = [b[2].capitalize() + "." for b in bad]
        f.explanation = "The discount shown is not consistent with the prices: " + "; ".join(b[2] for b in bad) + "."
        for tr, o, why in bad:
            f.evidence.append(EvidenceItem("discount_mismatch", why, o.t, tr.element, {"price": o.price, "original_price": o.original_price, "text": o.discount_text}))
        f.element, f.t = bad[0][0].element, bad[0][1].t
    f.limitations = ["The original (struck-through) price cannot be verified against past selling prices."]
    return f
