"""Pydantic schemas. The extension sends an EvidencePayload; the backend never trusts it blindly
(sizes are capped, unknown fields ignored)."""
from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, Field

Verdict = Literal["normal", "suspicious", "strong_evidence", "inconclusive"]


class Lenient(BaseModel):
    model_config = ConfigDict(extra="ignore")


class TimerObs(Lenient):
    t: int                       # epoch ms (browser clock)
    value_s: float               # remaining seconds shown by the timer
    raw: str = ""


class TimerTrack(Lenient):
    id: str
    label: str = ""              # nearby wording, e.g. "Offer ends in"
    element: str = ""
    obs: list[TimerObs] = Field(default_factory=list, max_length=5000)
    reload_events: list[int] = Field(default_factory=list, max_length=200)


class OfferObs(Lenient):
    t: int
    price: float | None = None
    original_price: float | None = None
    discount_text: str = ""
    text: str = ""
    available: bool = True       # purchase control present/enabled and no "sold out/expired" wording


class OfferTrack(Lenient):
    id: str
    element: str = ""
    obs: list[OfferObs] = Field(default_factory=list, max_length=5000)


class Charge(Lenient):
    kind: str                    # shipping|tax|fee|handling|convenience|service|processing|packaging|other
    amount: float
    stage: Literal["product", "cart", "checkout"] = "checkout"
    text: str = ""
    t: int = 0
    element: str = ""


class StageTotal(Lenient):
    stage: Literal["product", "cart", "checkout"]
    amount: float
    t: int = 0
    element: str = ""


class Disclosure(Lenient):
    text: str
    stage: str = "product"
    t: int = 0
    element: str = ""


class CartOption(Lenient):
    label: str
    price: float | None = None
    preselected: bool = False
    user_interacted: bool = False
    kind: str = "checkbox"
    element: str = ""
    t: int = 0


class CartAddition(Lenient):
    name: str
    price: float | None = None
    user_action: bool | None = None   # True: trusted click on add-to-cart-like control just before; None: unknown
    element: str = ""
    t: int = 0


class SubSnippet(Lenient):
    text: str = Field(max_length=600)
    element: str = ""
    font_px: float | None = None
    contrast: float | None = None
    opacity: float | None = None
    t: int = 0


class PopupObs(Lenient):
    text: str = Field(default="", max_length=400)
    element: str = ""
    t: int = 0
    has_close: bool = True
    close_px: float | None = None
    close_low_contrast: bool = False
    appeared_without_action: bool = False
    covers_viewport_pct: float = 0.0


class DomCounts(Lenient):
    buttons: int = 0
    checkboxes: int = 0
    inputs: int = 0
    popups: int = 0


class EvidencePayload(Lenient):
    url: str = Field(max_length=2048)
    title: str = Field(default="", max_length=512)
    captured_at: int = 0
    timers: list[TimerTrack] = Field(default_factory=list, max_length=50)
    offers: list[OfferTrack] = Field(default_factory=list, max_length=50)
    charges: list[Charge] = Field(default_factory=list, max_length=200)
    totals: list[StageTotal] = Field(default_factory=list, max_length=100)
    disclosures: list[Disclosure] = Field(default_factory=list, max_length=100)
    cart_options: list[CartOption] = Field(default_factory=list, max_length=100)
    cart_additions: list[CartAddition] = Field(default_factory=list, max_length=100)
    subscription: list[SubSnippet] = Field(default_factory=list, max_length=100)
    popups: list[PopupObs] = Field(default_factory=list, max_length=100)
    dom_counts: DomCounts = Field(default_factory=DomCounts)
    screenshot_b64: str | None = None


class FeedbackIn(BaseModel):
    analysis_id: int
    result_id: int | None = None
    agrees: bool
    suggested_verdict: Verdict | None = None
    comment: str = Field(default="", max_length=2000)


def to_jsonable(o: Any):
    return o
