"""YOLO visual UI-component detector (Button, Checkbox, Input Field, Popup, QR Code).

Detection confidence is the object detector's confidence that a UI component is present.
It is NOT a dark-pattern probability and is never merged into a verdict score.
The API keeps working if weights or ultralytics are missing (status explains why).
"""
import time
from pathlib import Path

import cv2
import numpy as np

CLASSES = ["button", "checkbox", "input_field", "popup", "qr_code"]
COLORS = {"button": (255, 228, 34), "checkbox": (255, 107, 165), "input_field": (165, 107, 255),
          "popup": (165, 62, 255), "qr_code": (0, 200, 255)}   # BGR


def norm_class(name: str) -> str:
    n = name.strip().lower().replace("-", "_").replace(" ", "_")
    return {"pop_up": "popup", "inputfield": "input_field", "qrcode": "qr_code"}.get(n, n)


class YoloEngine:
    def __init__(self, weights: str, conf: float = 0.25, imgsz: int = 640):
        self.weights, self.conf, self.imgsz = weights, conf, imgsz
        self._model = None
        self.status = "not_loaded"
        self.detail = ""

    def load(self):
        if self._model is not None:
            return
        p = Path(self.weights)
        if not p.is_file():
            self.status, self.detail = "weights_missing", f"No weights file at {p.resolve()}. See docs/installation.md (ml/weights)."
            return
        try:
            from ultralytics import YOLO  # heavy import, done lazily
        except Exception as e:  # ImportError, or torch failing to load
            self.status, self.detail = "ultralytics_missing", f"{type(e).__name__}: {e}"
            return
        try:
            self._model = YOLO(str(p))
            self.status, self.detail = "ready", str(p)
        except Exception as e:
            self.status, self.detail = "error", f"{type(e).__name__}: {e}"

    def info(self) -> dict:
        if self._model is None and self.status == "not_loaded":
            self.load()
        return {"status": self.status, "detail": self.detail, "weights": self.weights, "classes": CLASSES}

    def _run(self, img: np.ndarray) -> list[tuple[str, float, list[float]]]:
        res = self._model.predict(img, conf=self.conf, imgsz=self.imgsz, verbose=False)[0]
        names = res.names
        out = []
        for b in res.boxes:
            out.append((norm_class(names[int(b.cls)]), float(b.conf), [float(v) for v in b.xyxy[0].tolist()]))
        return out

    def detect(self, image_bytes: bytes) -> dict:
        img = cv2.imdecode(np.frombuffer(image_bytes, np.uint8), cv2.IMREAD_COLOR)
        if img is None:
            raise ValueError("Could not decode image")
        h, w = img.shape[:2]
        if self._model is None and self.status in ("not_loaded",):
            self.load()
        base = {"status": self.status, "detail": self.detail, "image_width": w, "image_height": h, "detections": [], "counts": {},
                "note": "Confidence is the object detector's confidence in the UI component, not a dark-pattern probability."}
        if self._model is None:
            return base
        t0 = time.perf_counter()
        raw = self._run(img)
        ms = (time.perf_counter() - t0) * 1000
        dets = [{"class": c, "confidence": round(cf, 4), "bbox": [round(v, 1) for v in bb]} for c, cf, bb in raw]
        counts = {}
        for d in dets:
            counts[d["class"]] = counts.get(d["class"], 0) + 1
        base.update(detections=dets, counts=counts, inference_ms=round(ms, 1))
        return base

    @staticmethod
    def annotate(image_bytes: bytes, detections: list[dict]) -> bytes:
        img = cv2.imdecode(np.frombuffer(image_bytes, np.uint8), cv2.IMREAD_COLOR)
        for d in detections:
            x1, y1, x2, y2 = [int(v) for v in d["bbox"]]
            col = COLORS.get(d["class"], (255, 255, 255))
            cv2.rectangle(img, (x1, y1), (x2, y2), col, 2)
            label = f"{d['class']} {d['confidence']:.2f}"
            (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
            cv2.rectangle(img, (x1, max(0, y1 - th - 6)), (x1 + tw + 6, y1), col, -1)
            cv2.putText(img, label, (x1 + 3, max(th, y1 - 4)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (10, 10, 31), 1, cv2.LINE_AA)
        ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 88])
        return buf.tobytes()
