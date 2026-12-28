from dataclasses import dataclass, field, asdict
from typing import Any

VERDICT_RANK = {"normal": 0, "inconclusive": 1, "suspicious": 2, "strong_evidence": 3}


@dataclass
class EvidenceItem:
    kind: str
    description: str
    t: int | None = None
    element: str | None = None
    data: dict[str, Any] = field(default_factory=dict)


@dataclass
class Finding:
    category: str
    verdict: str                     # normal | suspicious | strong_evidence | inconclusive
    evidence_strength: str           # none | low | moderate | high  (ordinal, NOT a probability)
    explanation: str
    reasons: list[str] = field(default_factory=list)
    limitations: list[str] = field(default_factory=list)
    evidence: list[EvidenceItem] = field(default_factory=list)
    element: str | None = None
    t: int | None = None
    timer_events: list[dict] = field(default_factory=list)   # only used by the timer engine

    def to_dict(self):
        return asdict(self)


def strength_from_signals(n_independent: int) -> str:
    return "none" if n_independent <= 0 else "low" if n_independent == 1 else "moderate" if n_independent == 2 else "high"
