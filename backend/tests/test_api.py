import base64
import cv2
import numpy as np
import pytest
from app.services import analysis as svc
from conftest import timer_track, offer_track, payload, T0


def png_bytes(w=320, h=200):
    img = np.full((h, w, 3), 240, np.uint8)
    cv2.rectangle(img, (20, 20), (120, 60), (0, 0, 0), 2)
    return cv2.imencode(".png", img)[1].tobytes()


def fake_payload():
    vals = []
    for _ in range(3):
        vals += [60 - i for i in range(20)]
    return payload(timers=[timer_track(vals)], offers=[offer_track(60, 1)])


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200 and r.json()["database"] == "ok" and "status" in r.json()["yolo"]


def test_analyze_evidence_and_detail(client):
    r = client.post("/api/analyze/evidence", json=fake_payload())
    assert r.status_code == 200
    d = r.json()
    assert d["verdict"] == "strong_evidence" and d["processing_ms"] >= 0
    res = d["results"][0]
    assert res["category"] == "fake_urgency_timer" and res["evidence"] and res["limitations"]
    assert d["timer_events"] and d["timers"]
    got = client.get(f"/api/analysis/{d['id']}").json()
    assert got["verdict"] == "strong_evidence"
    assert client.get(f"/api/history/{d['id']}").json()["categories"] == ["fake_urgency_timer"]


def test_validation_errors(client):
    assert client.post("/api/analyze/evidence", json={"title": "no url"}).status_code == 422
    assert client.get("/api/analysis/999").status_code == 404
    assert client.get("/api/history?verdict=bogus").status_code == 400


def test_history_filters_and_stats(client):
    client.post("/api/analyze/evidence", json=fake_payload())
    client.post("/api/analyze/evidence", json=payload(timers=[timer_track([300 - i for i in range(40)])], url="https://other.example/x"))
    h = client.get("/api/history").json()["items"]
    assert len(h) == 2
    assert [i["verdict"] for i in client.get("/api/history?verdict=normal").json()["items"]] == ["normal"]
    assert len(client.get("/api/history?domain=other").json()["items"]) == 1
    s = client.get("/api/statistics").json()
    assert s["total_analyses"] == 2 and s["websites_analysed"] == 2
    assert s["verdicts"]["strong_evidence"] == 1 and s["verdicts"]["normal"] == 1
    assert any(c["category"] == "fake_urgency_timer" for c in s["categories"])


def test_screenshot_without_weights_does_not_crash(client, monkeypatch):
    monkeypatch.setattr(svc.yolo, "detect", lambda image_bytes: {
        "status": "weights_missing",
        "detail": "Simulated missing weights for this test",
        "detections": [],
        "counts": {},
    })
    r = client.post("/api/analyze/screenshot", files={"file": ("s.png", png_bytes(), "image/png")})
    assert r.status_code == 200
    assert r.json()["visual"]["status"] == "weights_missing"
    assert r.json()["visual"]["detections"] == []


def test_screenshot_bad_inputs(client):
    assert client.post("/api/analyze/screenshot", files={"file": ("s.png", b"not an image", "image/png")}).status_code == 400
    assert client.post("/api/analyze/screenshot", files={"file": ("s.txt", b"abc", "text/plain")}).status_code == 415


def test_screenshot_with_stubbed_model_attaches_and_annotates(client, monkeypatch):
    # Interface test only: the model call is stubbed, real weights are NOT exercised here.
    monkeypatch.setattr(svc.yolo, "_model", object())
    monkeypatch.setattr(svc.yolo, "status", "ready")
    monkeypatch.setattr(svc.yolo, "_run", lambda img: [("checkbox", 0.91, [20, 20, 120, 60]), ("popup", 0.8, [150, 30, 300, 150])])
    aid = client.post("/api/analyze/evidence", json=fake_payload()).json()["id"]
    r = client.post("/api/analyze/screenshot", files={"file": ("s.png", png_bytes(), "image/png")}, data={"analysis_id": str(aid)})
    assert r.status_code == 200 and r.json()["visual"]["counts"] == {"checkbox": 1, "popup": 1}
    d = client.get(f"/api/analysis/{aid}").json()
    assert d["has_screenshot"] and d["has_annotated"] and d["visual"]["detections"][0]["class"] == "checkbox"
    assert client.get(f"/api/analysis/{aid}/screenshot?annotated=true").headers["content-type"].startswith("image/")
    # YOLO output never changes the verdict
    assert d["verdict"] == "strong_evidence"


def test_combined_analyze_with_base64_screenshot(client):
    p = fake_payload()
    p["screenshot_b64"] = "data:image/png;base64," + base64.b64encode(png_bytes()).decode()
    r = client.post("/api/analyze", json=p)
    assert r.status_code == 200 and r.json()["has_screenshot"]
    p["screenshot_b64"] = "!!!notbase64!!!"
    assert client.post("/api/analyze", json=p).status_code in (400, 200)  # lenient b64 -> either decode error or undecodable image
    

def test_feedback_roundtrip_and_validation(client):
    d = client.post("/api/analyze/evidence", json=fake_payload()).json()
    rid = d["results"][0]["id"]
    r = client.post("/api/feedback", json={"analysis_id": d["id"], "result_id": rid, "agrees": False, "suggested_verdict": "suspicious", "comment": "daily deal"})
    assert r.status_code == 200
    assert client.get(f"/api/analysis/{d['id']}").json()["feedback"][0]["suggested_verdict"] == "suspicious"
    assert client.post("/api/feedback", json={"analysis_id": d["id"], "result_id": 99999, "agrees": True}).status_code == 400
    assert client.post("/api/feedback", json={"analysis_id": 12345, "agrees": True}).status_code == 404
    assert client.post("/api/feedback", json={"analysis_id": d["id"], "agrees": False, "suggested_verdict": "evil"}).status_code == 422
    assert client.get("/api/statistics").json()["feedback"] == {"total": 1, "disagreements": 1}


def test_database_relations_and_cascade(client):
    from app.database import models as m
    d = client.post("/api/analyze/evidence", json=fake_payload()).json()
    with client.Session() as s:
        a = s.get(m.Analysis, d["id"])
        assert a.results and a.timer_events and a.observations
        assert all(e.analysis_id == a.id for r in a.results for e in r.evidence)
    assert client.delete(f"/api/analysis/{d['id']}").status_code == 200
    with client.Session() as s:
        for tbl in (m.Observation, m.TimerEvent, m.DetectionResult, m.Evidence):
            assert s.query(tbl).count() == 0


def test_cors_allows_extension_and_dashboard(client):
    r = client.options("/api/health", headers={"Origin": "chrome-extension://" + "a" * 32, "Access-Control-Request-Method": "GET"})
    assert r.headers.get("access-control-allow-origin") == "chrome-extension://" + "a" * 32
    r = client.options("/api/health", headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"})
    assert r.status_code == 200


def test_feedback_listing(client):
    d = client.post("/api/analyze/evidence", json=fake_payload()).json()
    client.post("/api/feedback", json={"analysis_id": d["id"], "agrees": True})
    items = client.get("/api/feedback").json()["items"]
    assert len(items) == 1 and items[0]["url"] and items[0]["verdict"] == "strong_evidence"


def test_timer_events_keyed_by_track_id(client):
    d = client.post("/api/analyze/evidence", json=fake_payload()).json()
    assert d["timer_events"] and all(e["timer"] in d["timers"] for e in d["timer_events"])
