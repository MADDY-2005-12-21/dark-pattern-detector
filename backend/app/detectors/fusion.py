"""Evidence fusion: combines module findings into one traceable verdict.

No numeric 'dark pattern score' is computed. Precedence is explicit and documented:
    strong_evidence > suspicious > inconclusive > normal
A page with no applicable module (nothing to assess) is reported as 'inconclusive'.
YOLO output is context only: it can add a corroborating note but never changes a verdict.
"""
from ..schemas import EvidencePayload
from .common import Finding, VERDICT_RANK
from .timer import analyse_timers
from .price import detect_hidden_costs, detect_misleading_discount
from .cart import detect_cart
from .subscription import detect_subscription
from .popup import detect_popups

MODULES = {"fake_urgency_timer": "Countdown timer / offer validity", "hidden_cost": "Hidden costs",
           "misleading_discount": "Discount presentation", "cart_manipulation": "Cart / preselected options",
           "subscription_trap": "Subscription terms", "suspicious_popup": "Popup behaviour"}

VERDICT_TEXT = {"strong_evidence": "Strong evidence", "suspicious": "Suspicious", "inconclusive": "Inconclusive", "normal": "Normal"}


def run_detectors(p: EvidencePayload) -> list[Finding]:
    findings: list[Finding] = analyse_timers(p)
    for fn in (detect_hidden_costs, detect_misleading_discount, detect_cart, detect_subscription, detect_popups):
        r = fn(p)
        if r is not None:
            findings.append(r)
    return findings


def fuse(p: EvidencePayload, findings: list[Finding]) -> dict:
    present = {f.category for f in findings}
    n_a = [MODULES[m] for m in MODULES if m not in present]
    if not findings:
        verdict = "inconclusive"
        summary = "No timers, prices, cart options, subscription terms or popups were observed, so there was nothing to assess."
    else:
        verdict = max((f.verdict for f in findings), key=lambda v: VERDICT_RANK[v])
        flagged = [f for f in findings if f.verdict in ("suspicious", "strong_evidence")]
        if flagged:
            top = [f"{MODULES[f.category]} ({VERDICT_TEXT[f.verdict].lower()})" for f in flagged]
            summary = f"{VERDICT_TEXT[verdict]}: " + "; ".join(dict.fromkeys(top)) + "."
        elif verdict == "inconclusive":
            summary = "Inconclusive: " + "; ".join(dict.fromkeys(f"{MODULES[f.category]}: {f.explanation}" for f in findings if f.verdict == "inconclusive"))
        else:
            summary = "Normal: the observed patterns showed no flagged behaviour."
    limits = ["Results describe what was observed during this session only.",
              "A verdict is evidence-based guidance, not a legal or intent determination."]
    if verdict == "normal":
        limits.append("Absence of flags does not prove the site is free of dark patterns.")
    return {"verdict": verdict, "summary": summary, "limitations": limits, "modules_not_applicable": n_a}


def visual_notes(categories: list[str], visual: dict) -> list[str]:
    """Context notes from YOLO. Never used to change a verdict."""
    notes = []
    counts = (visual or {}).get("counts") or {}
    if not counts:
        return notes
    if "cart_manipulation" in categories and counts.get("checkbox"):
        notes.append(f"The detector found {counts['checkbox']} checkbox(es) in the screenshot, consistent with the observed selection options.")
    if "suspicious_popup" in categories and counts.get("popup"):
        notes.append(f"The detector found {counts['popup']} popup(s) in the screenshot, consistent with the observed popup behaviour.")
    if notes:
        notes.append("Detector confidence measures UI-component recognition, not dark-pattern likelihood.")
    return notes
