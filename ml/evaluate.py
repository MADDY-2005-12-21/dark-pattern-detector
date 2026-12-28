"""Evaluate trained weights on the TEST split (not the split used to pick the checkpoint) and measure speed.

    python ml/evaluate.py --weights ml/weights/best.pt --data ml/data.yaml --split test
Prints precision, recall, mAP@50, mAP@50-95 per class and overall, plus FPS with hardware details.
Speed is measured on the machine you run this on; always report the hardware together with the FPS.
"""
import argparse, json, platform, time
from pathlib import Path


def hardware():
    info = {"platform": platform.platform(), "python": platform.python_version(), "processor": platform.processor()}
    try:
        import torch
        info["torch"] = torch.__version__
        info["cuda"] = torch.cuda.is_available()
        if torch.cuda.is_available():
            info["gpu"] = torch.cuda.get_device_name(0)
    except Exception:
        pass
    return info


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--weights", default=str(Path(__file__).parent / "weights" / "best.pt"))
    ap.add_argument("--data", default=str(Path(__file__).with_name("data.yaml")))
    ap.add_argument("--split", default="test", choices=["val", "test"])
    ap.add_argument("--imgsz", type=int, default=640)
    ap.add_argument("--device", default=None)
    ap.add_argument("--fps-images", type=int, default=100)
    ap.add_argument("--out", default=str(Path(__file__).with_name("eval_results.json")))
    a = ap.parse_args()
    if not Path(a.weights).is_file():
        raise SystemExit(f"Weights not found: {a.weights}. Train first (ml/train.py) - nothing is reported without a real model.")
    from ultralytics import YOLO
    import numpy as np
    model = YOLO(a.weights)
    m = model.val(data=a.data, split=a.split, imgsz=a.imgsz, device=a.device, plots=False)
    names = model.names
    per_class = {names[int(c)]: {"precision": float(p), "recall": float(r), "mAP50": float(m50), "mAP50-95": float(m5095)}
                 for c, p, r, m50, m5095 in zip(m.box.ap_class_index, m.box.p, m.box.r, m.box.ap50, m.box.ap)}
    # FPS: end-to-end predict() on random-noise frames after warm-up (measures model + pre/post-processing)
    img = (np.random.rand(a.imgsz, a.imgsz, 3) * 255).astype("uint8")
    for _ in range(5):
        model.predict(img, imgsz=a.imgsz, verbose=False, device=a.device)
    t0 = time.perf_counter()
    for _ in range(a.fps_images):
        model.predict(img, imgsz=a.imgsz, verbose=False, device=a.device)
    fps = a.fps_images / (time.perf_counter() - t0)
    out = {"split": a.split, "overall": {"precision": float(m.box.mp), "recall": float(m.box.mr), "mAP50": float(m.box.map50), "mAP50-95": float(m.box.map)},
           "per_class": per_class, "fps": round(fps, 1), "fps_images": a.fps_images, "imgsz": a.imgsz, "hardware": hardware()}
    Path(a.out).write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
