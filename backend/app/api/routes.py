import time
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import models as m
from ..database.db import get_db
from ..schemas import EvidencePayload, FeedbackIn
from ..services import analysis as svc

router = APIRouter(prefix="/api")
VERDICTS = {"normal", "suspicious", "strong_evidence", "inconclusive"}


def _get(db: Session, aid: int) -> m.Analysis:
    a = db.get(m.Analysis, aid)
    if not a:
        raise HTTPException(404, f"Analysis {aid} not found")
    return a


@router.get("/health", summary="Service status, database and YOLO engine state")
def health(db: Session = Depends(get_db)):
    db.execute(select(1))
    return {"status": "ok", "database": "ok", "yolo": svc.yolo.info()}


@router.post("/analyze", summary="Analyse evidence (and optionally a base64 screenshot) in one call")
def analyze(payload: EvidencePayload, db: Session = Depends(get_db)):
    t0 = time.perf_counter()
    img = None
    if payload.screenshot_b64:
        try:
            img = svc.decode_b64_image(payload.screenshot_b64)
        except Exception as e:
            raise HTTPException(400, f"Invalid screenshot: {e}")
    try:
        a = svc.run_analysis(db, payload, img)
    except ValueError as e:
        raise HTTPException(400, str(e))
    out = svc.detail_dict(a)
    out["processing_ms"] = round((time.perf_counter() - t0) * 1000, 1)
    return out


@router.post("/analyze/evidence", summary="Analyse behavioural/DOM evidence only (no screenshot)")
def analyze_evidence(payload: EvidencePayload, db: Session = Depends(get_db)):
    t0 = time.perf_counter()
    payload.screenshot_b64 = None
    a = svc.run_analysis(db, payload, None)
    out = svc.detail_dict(a)
    out["processing_ms"] = round((time.perf_counter() - t0) * 1000, 1)
    return out


@router.post("/analyze/screenshot", summary="Run YOLO on a screenshot; attach it to an analysis when analysis_id is given")
async def analyze_screenshot(file: UploadFile = File(...), analysis_id: int | None = Form(None), db: Session = Depends(get_db)):
    data = await file.read()
    if not data or len(data) > svc.MAX_IMAGE_BYTES:
        raise HTTPException(400, "Empty or too large image (max 10 MB)")
    if file.content_type and not file.content_type.startswith("image/"):
        raise HTTPException(415, "Upload an image file")
    try:
        if analysis_id is not None:
            a = _get(db, analysis_id)
            vis = svc.attach_screenshot(db, a, data)
        else:
            vis = svc.yolo.detect(data)
    except ValueError as e:
        raise HTTPException(400, str(e))
    return {"analysis_id": analysis_id, "visual": vis}


@router.get("/history", summary="Paginated analysis history")
def history(limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0), verdict: str | None = None, domain: str | None = None, db: Session = Depends(get_db)):
    q = select(m.Analysis).order_by(m.Analysis.created_at.desc(), m.Analysis.id.desc())
    if verdict:
        if verdict not in VERDICTS:
            raise HTTPException(400, "Unknown verdict")
        q = q.where(m.Analysis.verdict == verdict)
    if domain:
        q = q.where(m.Analysis.domain.contains(domain))
    rows = db.scalars(q.limit(limit).offset(offset)).all()
    return {"items": [svc.summary_dict(a) for a in rows], "limit": limit, "offset": offset}


@router.get("/history/{aid}", summary="History entry (summary)")
def history_item(aid: int, db: Session = Depends(get_db)):
    return svc.summary_dict(_get(db, aid))


@router.get("/analysis/{aid}", summary="Full analysis detail with evidence and timelines")
def analysis_detail(aid: int, db: Session = Depends(get_db)):
    return svc.detail_dict(_get(db, aid))


@router.get("/analysis/{aid}/screenshot", summary="Screenshot image (annotated=true for YOLO boxes)")
def screenshot(aid: int, annotated: bool = False, db: Session = Depends(get_db)):
    a = _get(db, aid)
    path = a.annotated_path if annotated and a.annotated_path else a.screenshot_path
    if not path or not Path(path).is_file():
        raise HTTPException(404, "No screenshot stored for this analysis")
    return FileResponse(path)


@router.get("/statistics", summary="Aggregate statistics for the dashboard")
def statistics(db: Session = Depends(get_db)):
    return svc.statistics(db)


@router.post("/feedback", summary="Report an incorrect (or confirm a correct) classification")
def feedback(fb: FeedbackIn, db: Session = Depends(get_db)):
    a = _get(db, fb.analysis_id)
    if fb.result_id is not None and not any(r.id == fb.result_id for r in a.results):
        raise HTTPException(400, "result_id does not belong to this analysis")
    row = m.Feedback(analysis_id=a.id, result_id=fb.result_id, agrees=fb.agrees, suggested_verdict=fb.suggested_verdict, comment=fb.comment)
    db.add(row)
    db.commit()
    return {"id": row.id, "status": "stored"}


@router.get("/feedback", summary="List stored feedback (newest first)")
def list_feedback(limit: int = Query(100, ge=1, le=500), db: Session = Depends(get_db)):
    rows = db.scalars(select(m.Feedback).order_by(m.Feedback.created_at.desc(), m.Feedback.id.desc()).limit(limit)).all()
    return {"items": [{"id": f.id, "analysis_id": f.analysis_id, "result_id": f.result_id, "agrees": f.agrees,
                       "suggested_verdict": f.suggested_verdict, "comment": f.comment, "created_at": f.created_at.isoformat(),
                       "url": f.analysis.url, "verdict": f.analysis.verdict} for f in rows]}


@router.delete("/analysis/{aid}", summary="Delete an analysis and its evidence")
def delete(aid: int, db: Session = Depends(get_db)):
    a = _get(db, aid)
    for pth in (a.screenshot_path, a.annotated_path):
        if pth and Path(pth).is_file():
            Path(pth).unlink()
    db.delete(a)
    db.commit()
    return {"status": "deleted"}
