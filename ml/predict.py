"""Run the detector on screenshots and save annotated copies:  python ml/predict.py shot1.png shot2.png"""
import argparse, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.detectors.yolo import YoloEngine  # same engine the API uses (so results match production)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("images", nargs="+")
    ap.add_argument("--weights", default=str(Path(__file__).parent / "weights" / "best.pt"))
    ap.add_argument("--conf", type=float, default=0.25)
    ap.add_argument("--out", default="predictions")
    a = ap.parse_args()
    eng = YoloEngine(a.weights, a.conf)
    out = Path(a.out); out.mkdir(exist_ok=True)
    for p in a.images:
        data = Path(p).read_bytes()
        res = eng.detect(data)
        print(p, res["status"], res.get("counts"), res.get("inference_ms"), "ms")
        if res["status"] != "ready":
            print("  ->", res["detail"]); continue
        (out / (Path(p).stem + "_annotated.jpg")).write_bytes(eng.annotate(data, res["detections"]))
        (out / (Path(p).stem + ".json")).write_text(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
