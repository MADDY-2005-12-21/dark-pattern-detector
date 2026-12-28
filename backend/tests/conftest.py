import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.database import db as dbmod
from app.database.db import Base, make_engine, get_db
from app.main import app
from app.services import analysis as svc

T0 = 1_700_000_000_000


def timer_track(values, step_s=1.0, tid="t1", label="Offer ends in", reloads=(), start=T0):
    """values: list of remaining seconds, sampled every step_s of real time (or [(t_offset_s, value)])."""
    obs = []
    for i, v in enumerate(values):
        if isinstance(v, tuple):
            ts, val = v
        else:
            ts, val = i * step_s, v
        obs.append({"t": int(start + ts * 1000), "value_s": val, "raw": f"{int(val//60):02d}:{int(val%60):02d}"})
    return {"id": tid, "label": label, "element": "div#" + tid, "obs": obs, "reload_events": [int(start + r * 1000) for r in reloads]}


def offer_track(n=60, step_s=2, price=499.0, available=lambda i: True, start=T0, tid="o1"):
    return {"id": tid, "element": "div.price", "obs": [{"t": int(start + i * step_s * 1000), "price": price, "original_price": 999.0, "available": available(i), "text": "Deal price"} for i in range(n)]}


def payload(**kw):
    base = {"url": "https://shop.example/product/1", "title": "Test", "timers": [], "offers": []}
    base.update(kw)
    return base


@pytest.fixture()
def client(tmp_path, monkeypatch):
    eng = make_engine("sqlite://")
    Base.metadata.create_all(eng)
    Session = sessionmaker(bind=eng, autoflush=False, expire_on_commit=False)

    def override():
        s = Session()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = override
    monkeypatch.setattr(svc.settings, "storage_dir", str(tmp_path / "storage"))
    with TestClient(app) as c:
        c.Session = Session
        yield c
    app.dependency_overrides.clear()
