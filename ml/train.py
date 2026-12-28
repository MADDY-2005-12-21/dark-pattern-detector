"""Fine-tune a YOLO detector on the UI-component dataset (transfer learning from pretrained weights).

Example (Colab GPU):
    pip install ultralytics
    python ml/train.py --data ml/data.yaml --model yolo11s.pt --epochs 100 --imgsz 640 --batch 16
The base paper used YOLOv12x; pass --model yolo12x.pt (needs an ultralytics version that supports YOLOv12
and a large GPU). On a small GPU/CPU start with a small model (yolo11n/s, yolo12n/s).
Nothing here fabricates metrics: results are whatever Ultralytics measures on YOUR data.
"""
import argparse
from pathlib import Path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(Path(__file__).with_name("data.yaml")))
    ap.add_argument("--model", default="yolo11s.pt", help="pretrained checkpoint to fine-tune")
    ap.add_argument("--epochs", type=int, default=100)
    ap.add_argument("--imgsz", type=int, default=640)
    ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--device", default=None, help="e.g. 0 or cpu")
    ap.add_argument("--name", default="dpd_ui_detector")
    ap.add_argument("--export", default=None, help="optional export format after training, e.g. onnx")
    a = ap.parse_args()

    from ultralytics import YOLO  # imported late so --help works without ultralytics
    model = YOLO(a.model)
    model.train(data=a.data, epochs=a.epochs, imgsz=a.imgsz, batch=a.batch, device=a.device, name=a.name, exist_ok=True, plots=True)
    metrics = model.val(data=a.data, split="val", device=a.device)
    best = Path(model.trainer.save_dir) / "weights" / "best.pt"
    print(f"\nBest weights: {best}\nCopy to ml/weights/best.pt to use them in the backend.")
    print(f"val mAP50={metrics.box.map50:.4f} mAP50-95={metrics.box.map:.4f} P={metrics.box.mp:.4f} R={metrics.box.mr:.4f}")
    if a.export:
        print("Exported:", YOLO(str(best)).export(format=a.export))


if __name__ == "__main__":
    main()
