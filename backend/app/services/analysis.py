import base64
import re
import uuid
from pathlib import Path
from urllib.parse import urlparse

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import settings
from ..database import models as m
from ..detectors.common import Finding
from ..detectors.fusion import run_detectors, fuse, visual_notes, MODULES
from ..detectors.yolo import YoloEngine
from ..schemas import EvidencePayload

yolo = YoloEngine(settings.yolo_weights, settings.yolo_conf, settings.yolo_imgsz)
MAX_IMAGE_BYTES = 10 * 1024 * 1024
MAX_STORED_OBS = 600


def storage_dir() -> Path:
    p = Path(settings.storage_dir)
    p.mkdir(parents=True, exist_ok=True)
    return p


def decode_b64_image(b64: str) -> bytes:
    if "," in b64[:100]:
        b64 = b64.split(",", 1)[1]
    data = base64.b64decode(b64, validate=False)
    if len(data) > MAX_IMAGE_BYTES:
        raise ValueError("Screenshot too large")
    return data


def _downsample(seq, n=MAX_STORED_OBS):
    if len(seq) <= n:
        return seq
    step = len(seq) / n
    return [seq[int(i * step)] for i in range(n)] + [seq[-1]]


def _domain(url: str) -> str:
    return (urlparse(url).netloc or "unknown")[:255]


def save_visual(db: Session, a: m.Analysis, image_bytes: bytes) -> dict:
    vis = yolo.detect(image_bytes)
    d = storage_dir()
    stem = f"a{a.id}_{uuid.uuid4().hex[:8]}"
    raw = d / f"{stem}.png"
    raw.write_bytes(image_bytes)
    a.screenshot_path = str(raw)
    if vis["detections"]:
        ann = d / f"{stem}_annotated.jpg"
        ann.write_bytes(YoloEngine.annotate(image_bytes, vis["detections"]))
        a.annotated_path = str(ann)
    a.visual = vis
    return vis


def run_analysis(db: Session, p: EvidencePayload, image_bytes: bytes | None = None) -> m.Analysis:
    findings = run_detectors(p)
    fused = fuse(p, findings)
    a = m.Analysis(url=p.url, domain=_domain(p.url), title=p.title, verdict=fused["verdict"], summary=fused["summary"],
                   limitations=fused["limitations"], modules_not_applicable=fused["modules_not_applicable"],
                   dom_counts=p.dom_counts.model_dump(), visual={})
    db.add(a)
    db.flush()
    # raw observations (traceable evidence source)
    for tr in p.timers:
        for o in _downsample(sorted(tr.obs, key=lambda x: x.t)):
            db.add(m.Observation(analysis_id=a.id, kind="timer", key=tr.id, t_ms=o.t, data={"value_s": o.value_s, "raw": o.raw, "label": tr.label}))
        for r in tr.reload_events:
            db.add(m.Observation(analysis_id=a.id, kind="reload", key=tr.id, t_ms=r, data={}))
    for tr in p.offers:
        for o in _downsample(sorted(tr.obs, key=lambda x: x.t)):
            db.add(m.Observation(analysis_id=a.id, kind="offer", key=tr.id, t_ms=o.t, data=o.model_dump()))
    for kind, items in (("charge", p.charges), ("total", p.totals), ("cart_option", p.cart_options), ("cart_addition", p.cart_additions), ("subscription", p.subscription), ("popup", p.popups)):
        for it in items:
            db.add(m.Observation(analysis_id=a.id, kind=kind, key=getattr(it, "element", "") or "", t_ms=getattr(it, "t", None), data=it.model_dump()))
    for f in findings:
        r = m.DetectionResult(analysis_id=a.id, category=f.category, verdict=f.verdict, evidence_strength=f.evidence_strength,
                              explanation=f.explanation, element=f.element, t_ms=f.t, reasons=f.reasons, limitations=f.limitations)
        db.add(r)
        db.flush()
        for e in f.evidence:
            db.add(m.Evidence(result_id=r.id, analysis_id=a.id, kind=e.kind, description=e.description, t_ms=e.t, element=e.element, data=e.data))
        for te in f.timer_events:
            db.add(m.TimerEvent(analysis_id=a.id, timer_key=te.get("track") or f.element or "", event_type=te["type"], t_ms=te.get("t"), detail=te))
    if image_bytes:
        save_visual(db, a, image_bytes)
    db.commit()
    return a


def attach_screenshot(db: Session, a: m.Analysis, image_bytes: bytes) -> dict:
    vis = save_visual(db, a, image_bytes)
    db.commit()
    return vis


def summary_dict(a: m.Analysis) -> dict:
    flagged = sorted({r.category for r in a.results if r.verdict in ("suspicious", "strong_evidence")})
    return {"id": a.id, "url": a.url, "domain": a.domain, "title": a.title, "created_at": a.created_at.isoformat(),
            "verdict": a.verdict, "summary": a.summary, "categories": flagged, "n_findings": len(a.results),
            "has_screenshot": bool(a.screenshot_path), "has_annotated": bool(a.annotated_path)}


def detail_dict(a: m.Analysis) -> dict:
    d = summary_dict(a)
    results = []
    for r in a.results:
        results.append({"id": r.id, "category": r.category, "label": MODULES.get(r.category, r.category), "verdict": r.verdict,
                        "evidence_strength": r.evidence_strength, "explanation": r.explanation, "element": r.element, "t": r.t_ms,
                        "reasons": r.reasons, "limitations": r.limitations,
                        "evidence": [{"id": e.id, "kind": e.kind, "description": e.description, "t": e.t_ms, "element": e.element, "data": e.data} for e in r.evidence]})
    timers: dict[str, list] = {}
    offers: dict[str, list] = {}
    price_changes = []
    for o in a.observations:
        if o.kind == "timer":
            timers.setdefault(o.key, []).append({"t": o.t_ms, "value_s": o.data.get("value_s"), "raw": o.data.get("raw", "")})
        elif o.kind == "offer":
            offers.setdefault(o.key, []).append({"t": o.t_ms, **{k: o.data.get(k) for k in ("price", "original_price", "available", "discount_text")}})
        elif o.kind in ("charge", "total"):
            price_changes.append({"kind": o.kind, "t": o.t_ms, **o.data})
    for v in list(timers.values()) + list(offers.values()):
        v.sort(key=lambda x: x["t"] or 0)
    d.update({
        "results": results, "limitations": a.limitations, "modules_not_applicable": a.modules_not_applicable,
        "visual": a.visual, "visual_notes": visual_notes([r["category"] for r in results], a.visual),
        "dom_counts": a.dom_counts, "timers": timers, "offers": offers, "price_changes": price_changes,
        "timer_events": [{"timer": e.timer_key, "type": e.event_type, "t": e.t_ms, "detail": e.detail} for e in a.timer_events],
        "feedback": [{"id": f.id, "result_id": f.result_id, "agrees": f.agrees, "suggested_verdict": f.suggested_verdict, "comment": f.comment, "created_at": f.created_at.isoformat()} for f in a.feedback],
    })
    return d


def statistics(db: Session) -> dict:
    total = db.scalar(select(func.count(m.Analysis.id))) or 0

    def analytics_domain(domain: str) -> str:
        parsed = urlparse("//" + (domain or "unknown"))
        if parsed.hostname in {"localhost", "127.0.0.1"} and parsed.port == 8080:
            return "localhost:8080"
        return domain or "unknown"

    all_domains = [row[0] for row in db.execute(select(m.Analysis.domain).distinct())]
    domains = len({analytics_domain(d) for d in all_domains})

    verdicts = {v: 0 for v in ("normal", "suspicious", "strong_evidence", "inconclusive")}
    for v, c in db.execute(select(m.Analysis.verdict, func.count()).group_by(m.Analysis.verdict)):
        verdicts[v] = c

    cats: dict[str, dict] = {}
    for cat, v, c in db.execute(select(m.DetectionResult.category, m.DetectionResult.verdict, func.count()).group_by(m.DetectionResult.category, m.DetectionResult.verdict)):
        cats.setdefault(cat, {"category": cat, "label": MODULES.get(cat, cat), "normal": 0, "suspicious": 0, "strong_evidence": 0, "inconclusive": 0})[v] = c

    by_day: dict[str, dict] = {}
    for a in db.execute(select(m.Analysis.created_at, m.Analysis.verdict)):
        day = a[0].date().isoformat()
        by_day.setdefault(day, {"date": day, "normal": 0, "suspicious": 0, "strong_evidence": 0, "inconclusive": 0})[a[1]] += 1

    domain_counts: dict[str, int] = {}
    for d, c in db.execute(select(m.Analysis.domain, func.count()).group_by(m.Analysis.domain)):
        key = analytics_domain(d)
        domain_counts[key] = domain_counts.get(key, 0) + c
    top = [{"domain": d, "analyses": c} for d, c in sorted(domain_counts.items(), key=lambda item: item[1], reverse=True)[:10]]

    fb = db.scalar(select(func.count(m.Feedback.id))) or 0
    fb_disagree = db.scalar(select(func.count(m.Feedback.id)).where(m.Feedback.agrees.is_(False))) or 0

    return {"total_analyses": total, "websites_analysed": domains, "verdicts": verdicts,
            "flagged_total": verdicts["suspicious"] + verdicts["strong_evidence"], "categories": sorted(cats.values(), key=lambda x: x["category"]),
            "trend": sorted(by_day.values(), key=lambda x: x["date"]), "top_domains": top,
            "feedback": {"total": fb, "disagreements": fb_disagree}}
