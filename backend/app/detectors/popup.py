"""Suspicious popup behaviour: nagging, hidden close controls and confirm-shaming wording."""
import re
from ..schemas import EvidencePayload
from .common import Finding, EvidenceItem, strength_from_signals

SHAME = re.compile(r"no,? thanks?,? i (?:don'?t|do not|hate|prefer|like to pay)|i(?: don'?t|'ll) (?:want|need) (?:to )?(?:save|a discount|deals)|i prefer to (?:pay|miss)|i (?:don'?t )?like (?:paying|losing)|no,? i(?:'m| am) (?:not|fine)", re.I)


def detect_popups(p: EvidencePayload) -> Finding | None:
    if not p.popups:
        return None
    f = Finding(category="suspicious_popup", verdict="normal", evidence_strength="none", explanation="")
    issues = []
    n = len(p.popups)
    if n >= 3:
        issues.append(f"{n} popups appeared during the session (nagging)")
        f.evidence.append(EvidenceItem("popup_count", f"{n} popups were observed.", p.popups[-1].t, p.popups[-1].element, {"n": n}))
    for pu in p.popups:
        if not pu.has_close or (pu.close_px is not None and pu.close_px < 14) or pu.close_low_contrast:
            issues.append("a popup's close control is missing, tiny or low contrast")
            f.evidence.append(EvidenceItem("popup_close", "The close control is hard to see or find.", pu.t, pu.element, {"close_px": pu.close_px, "has_close": pu.has_close}))
            break
    for pu in p.popups:
        if SHAME.search(pu.text):
            issues.append("a popup uses confirm-shaming wording")
            f.evidence.append(EvidenceItem("popup_wording", pu.text[:200], pu.t, pu.element, {}))
            break
    if any(pu.appeared_without_action and pu.covers_viewport_pct >= 40 for pu in p.popups):
        issues.append("a large popup covered the page without a user action")
        pu = next(x for x in p.popups if x.appeared_without_action and x.covers_viewport_pct >= 40)
        f.evidence.append(EvidenceItem("popup_interrupt", f"Popup covering {pu.covers_viewport_pct:.0f}% of the viewport appeared unprompted.", pu.t, pu.element, {}))
    f.limitations = ["Cookie banners, login prompts and legal notices are legitimate popups; only the listed behaviours are flagged."]
    if not issues:
        f.explanation = "Popups observed showed no hidden-close, nagging or confirm-shaming behaviour."
        f.reasons = ["No flagged popup behaviours."]
        return f
    issues = list(dict.fromkeys(issues))
    f.verdict = "strong_evidence" if len(issues) >= 3 else "suspicious"
    f.evidence_strength = strength_from_signals(len(issues))
    f.reasons = [i.capitalize() + "." for i in issues]
    f.explanation = "Popup behaviour that may pressure the user: " + "; ".join(issues) + "."
    f.element = f.evidence[0].element
    f.t = f.evidence[0].t
    return f
