"""Preselected options and unexpected cart additions. The extension only observes; it never edits the cart."""
import re
from ..schemas import EvidencePayload
from .common import Finding, EvidenceItem, strength_from_signals

ADDON_RE = re.compile(r"insurance|protection|warranty|care plan|donation|donate|extended|priority|gift wrap|express|add[- ]?on|premium|membership|prime|subscribe|newsletter|marketing|offers? and updates", re.I)
CONSENT_RE = re.compile(r"newsletter|marketing|promotional|share my (?:data|information)|offers? and updates|partners", re.I)


def detect_cart(p: EvidencePayload) -> Finding | None:
    opts = [o for o in p.cart_options if o.preselected and not o.user_interacted]
    adds = [a for a in p.cart_additions]
    if not p.cart_options and not adds:
        return None
    f = Finding(category="cart_manipulation", verdict="normal", evidence_strength="none", explanation="")
    signals = []
    for o in opts:
        paid = (o.price or 0) > 0
        looks_addon = bool(ADDON_RE.search(o.label))
        if paid or (looks_addon and CONSENT_RE.search(o.label)):
            kind = "paid add-on" if paid else "marketing/consent option"
            f.evidence.append(EvidenceItem("preselected_option", f"'{o.label[:80]}' was already selected{f' (adds {o.price:g})' if paid else ''} without user action ({kind}).", o.t, o.element, {"label": o.label, "price": o.price}))
            signals.append(("preselected paid add-on" if paid else "preselected consent option", paid))
    unexpected = [a for a in adds if a.user_action is False]
    for a in unexpected:
        f.evidence.append(EvidenceItem("unexpected_addition", f"'{a.name[:80]}' appeared in the cart with no matching user click beforehand.", a.t, a.element, {"name": a.name, "price": a.price}))
        signals.append(("cart item added without a user action", (a.price or 0) > 0))
    unknown = [a for a in adds if a.user_action is None]
    f.limitations = ["User actions are inferred from trusted click events; keyboard or voice actions and site scripts can look like a missing click.",
                     "Pre-selected options can be legitimate defaults when clearly shown and free."]
    if unknown:
        f.limitations.append(f"{len(unknown)} cart addition(s) had no user-action information.")
    if not signals:
        f.explanation = "No preselected paid options or unexplained cart additions were observed."
        f.reasons = ["Optional items were either unselected, free, or caused by a user action."]
        return f
    paid_n = sum(1 for s in signals if s[1])
    f.reasons = sorted({s[0].capitalize() + "." for s in signals})
    f.verdict = "strong_evidence" if (len(signals) >= 2 and paid_n >= 1 and any(s[0].startswith("cart item") for s in signals) and any(s[0].startswith("preselected") for s in signals)) else "suspicious"
    f.evidence_strength = strength_from_signals(len({s[0] for s in signals}) + (1 if len(signals) >= 3 else 0))
    f.explanation = f"{len(signals)} cart/selection observation(s) suggest items or options were added for the user: " + "; ".join(sorted({s[0] for s in signals})) + "."
    f.element = f.evidence[0].element
    f.t = f.evidence[0].t
    return f
