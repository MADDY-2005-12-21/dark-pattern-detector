"""Subscription/free-trial term analysis (regex + visibility metadata from the extension)."""
import re
from ..schemas import EvidencePayload
from .common import Finding, EvidenceItem, strength_from_signals

TRIAL = re.compile(r"free trial|\b\d+[- ]?(?:day|week|month)s?\s+(?:free|trial)|try (?:it )?free|trial period|first (?:month|week) free", re.I)
RECUR = re.compile(r"auto[- ]?renew|automatically (?:renew|charge|bill)|recurring|billed (?:monthly|annually|yearly|weekly)|per (?:month|year|week)|/\s?(?:mo|month|yr|year)\b|renew(?:s|ed|al)?\b|subscription (?:will|continues)", re.I)
PRICE = re.compile(r"(?:₹|Rs\.?|INR|\$|€|£)\s?\d[\d,]*(?:\.\d{1,2})?|\d[\d,]*(?:\.\d{1,2})?\s?(?:USD|INR|EUR|GBP)", re.I)
CANCEL = re.compile(r"cancel(?:l?ation)?\s*(?:anytime|any time|at any time|online|in|via|from|by|before|within)|how to cancel|cancel (?:your|the) (?:subscription|trial|plan)|no (?:commitment|contract)", re.I)
END_DATE = re.compile(r"(?:ends?|until|before|on)\s+(?:\w+\s+\d{1,2}|\d{1,2}[/-]\d{1,2}|day \d+)|after (?:your )?(?:\d+|the)[- ]?(?:day|week|month)s?", re.I)


def detect_subscription(p: EvidencePayload) -> Finding | None:
    sn = p.subscription
    if not sn:
        return None
    text_all = " ".join(s.text for s in sn)
    has_trial = bool(TRIAL.search(text_all))
    has_recur = bool(RECUR.search(text_all))
    if not (has_trial or has_recur):
        return None
    f = Finding(category="subscription_trap", verdict="normal", evidence_strength="none", explanation="")
    recur_snips = [s for s in sn if RECUR.search(s.text) or TRIAL.search(s.text)]
    issues = []
    if has_trial and has_recur and not any(PRICE.search(s.text) for s in recur_snips if RECUR.search(s.text)):
        issues.append("recurring price after the trial is not stated next to the renewal terms")
    elif has_recur and not PRICE.search(text_all):
        issues.append("recurring price is not stated")
    low_vis = [s for s in recur_snips if (s.font_px is not None and s.font_px < 12) or (s.contrast is not None and s.contrast < 3) or (s.opacity is not None and s.opacity < 0.6)]
    if low_vis:
        issues.append("renewal/trial terms are shown in small or low-contrast text")
    if has_recur and not CANCEL.search(text_all):
        issues.append("no cancellation information was found")
    if has_trial and not END_DATE.search(text_all):
        issues.append("trial end date/length of the free period is not clearly stated")
    for s in recur_snips[:6]:
        f.evidence.append(EvidenceItem("subscription_text", s.text[:240], s.t, s.element, {"font_px": s.font_px, "contrast": s.contrast, "low_visibility": s in low_vis}))
    f.limitations = ["Terms may be disclosed on another page or step that was not visible during analysis.",
                     "Automatic renewal alone is not deceptive; the finding depends on how clearly it is disclosed."]
    if not issues:
        f.explanation = "Subscription/trial terms were found and appear to be disclosed clearly (price, visibility, cancellation)."
        f.reasons = ["Recurring terms are visible and include price and cancellation information."]
        return f
    f.verdict = "strong_evidence" if len(issues) >= 3 else "suspicious"
    f.evidence_strength = strength_from_signals(len(issues))
    f.reasons = [i.capitalize() + "." for i in issues]
    f.explanation = "Subscription terms may be unclear: " + "; ".join(issues) + "."
    f.element = recur_snips[0].element if recur_snips else None
    f.t = recur_snips[0].t if recur_snips else None
    return f
