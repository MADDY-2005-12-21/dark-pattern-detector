"""Audit validation annotations against YOLO predictions without modifying labels."""

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

import cv2
from ultralytics import YOLO

NAMES = {0: "button", 1: "checkbox", 2: "input_field", 3: "popup", 4: "qr_code"}
COLORS = {
    0: (255, 0, 0),
    1: (0, 0, 255),
    2: (0, 165, 255),
    3: (0, 255, 0),
    4: (255, 0, 255),
}


def read_labels(path, width, height):
    items = []
    if not path.exists():
        return items

    for line in path.read_text().splitlines():
        parts = line.split()
        if len(parts) != 5:
            continue
        cls, xc, yc, bw, bh = map(float, parts)
        items.append({
            "cls": int(cls),
            "box": [
                (xc - bw / 2) * width,
                (yc - bh / 2) * height,
                (xc + bw / 2) * width,
                (yc + bh / 2) * height,
            ],
        })
    return items


def iou(a, b):
    x1, y1 = max(a[0], b[0]), max(a[1], b[1])
    x2, y2 = min(a[2], b[2]), min(a[3], b[3])
    intersection = max(0, x2 - x1) * max(0, y2 - y1)
    area_a = max(0, a[2] - a[0]) * max(0, a[3] - a[1])
    area_b = max(0, b[2] - b[0]) * max(0, b[3] - b[1])
    union = area_a + area_b - intersection
    return intersection / union if union else 0.0


def greedy_matches(gt, pred, threshold, class_aware):
    candidates = []
    for gi, g in enumerate(gt):
        for pi, p in enumerate(pred):
            if class_aware and g["cls"] != p["cls"]:
                continue
            score = iou(g["box"], p["box"])
            if score >= threshold:
                candidates.append((score, gi, pi))

    candidates.sort(reverse=True)
    used_gt, used_pred, matches = set(), set(), []
    for score, gi, pi in candidates:
        if gi not in used_gt and pi not in used_pred:
            used_gt.add(gi)
            used_pred.add(pi)
            matches.append((gi, pi, score))
    return matches, used_gt, used_pred


def draw_overlay(image, gt, pred, path, wrong_pairs):
    canvas = image.copy()

    for i, item in enumerate(gt):
        x1, y1, x2, y2 = map(int, item["box"])
        color = COLORS[item["cls"]]
        cv2.rectangle(canvas, (x1, y1), (x2, y2), color, 2)
        cv2.putText(
            canvas, f"GT {NAMES[item['cls']]}",
            (x1, max(15, y1 - 5)), cv2.FONT_HERSHEY_SIMPLEX,
            0.45, color, 1, cv2.LINE_AA
        )

    for i, item in enumerate(pred):
        x1, y1, x2, y2 = map(int, item["box"])
        color = COLORS[item["cls"]]
        cv2.rectangle(canvas, (x1, y1), (x2, y2), color, 1)
        cv2.putText(
            canvas, f"P {NAMES[item['cls']]} {item['conf']:.2f}",
            (x1, min(canvas.shape[0] - 5, y2 + 14)),
            cv2.FONT_HERSHEY_SIMPLEX, 0.4, color, 1, cv2.LINE_AA
        )

    for gi, pi, score in wrong_pairs:
        g, p = gt[gi], pred[pi]
        x = int((g["box"][0] + g["box"][2]) / 2)
        y = int((g["box"][1] + g["box"][3]) / 2)
        cv2.putText(
            canvas,
            f"CLASS MISMATCH IoU={score:.2f}",
            (max(5, x - 100), max(20, y)),
            cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 255, 255), 2, cv2.LINE_AA
        )

    path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(path), canvas)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--weights", default="runs/detect/ml/runs/yolo12n_pilot/weights/best.pt")
    parser.add_argument("--images", default="ml/dataset-b4e2/valid/images")
    parser.add_argument("--labels", default="ml/dataset-b4e2/valid/labels")
    parser.add_argument("--out", default="ml/runs/validation_audit")
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--conf", type=float, default=0.25)
    parser.add_argument("--iou", type=float, default=0.50)
    parser.add_argument("--checkbox-wide-ratio", type=float, default=2.0)
    args = parser.parse_args()

    image_dir, label_dir, out_dir = map(Path, (args.images, args.labels, args.out))
    model = YOLO(args.weights)
    image_paths = sorted(
        p for p in image_dir.iterdir()
        if p.suffix.lower() in {".jpg", ".jpeg", ".png"}
    )

    totals = defaultdict(lambda: {"tp": 0, "fp": 0, "fn": 0})
    image_rows, mismatch_rows, geometry_rows = [], [], []
    overlay_dir = out_dir / "review_overlays"

    for index, image_path in enumerate(image_paths, 1):
        image = cv2.imread(str(image_path))
        if image is None:
            print(f"WARNING: Could not read {image_path}")
            continue

        height, width = image.shape[:2]
        gt = read_labels(label_dir / f"{image_path.stem}.txt", width, height)

        result = model.predict(
            source=image, imgsz=args.imgsz, conf=args.conf,
            iou=args.iou, verbose=False
        )[0]

        pred = []
        if result.boxes is not None:
            for box in result.boxes:
                coords = box.xyxy[0].cpu().tolist()
                pred.append({
                    "cls": int(box.cls[0].item()),
                    "conf": float(box.conf[0].item()),
                    "box": coords,
                })

        matches, used_gt, used_pred = greedy_matches(gt, pred, args.iou, True)

        for cls in NAMES:
            class_gt = [i for i, g in enumerate(gt) if g["cls"] == cls]
            class_pred = [i for i, p in enumerate(pred) if p["cls"] == cls]
            class_matches = [
                (gi, pi) for gi, pi, _ in matches
                if gt[gi]["cls"] == cls
            ]
            totals[cls]["tp"] += len(class_matches)
            totals[cls]["fn"] += len(class_gt) - len(class_matches)
            totals[cls]["fp"] += len(class_pred) - len(class_matches)

        spatial_matches, spatial_gt, spatial_pred = greedy_matches(
            gt, pred, args.iou, False
        )
        wrong_pairs = [
            (gi, pi, score) for gi, pi, score in spatial_matches
            if gt[gi]["cls"] != pred[pi]["cls"]
        ]

        for gi, pi, score in wrong_pairs:
            mismatch_rows.append({
                "image": image_path.name,
                "gt_class": NAMES[gt[gi]["cls"]],
                "predicted_class": NAMES[pred[pi]["cls"]],
                "prediction_confidence": round(pred[pi]["conf"], 4),
                "iou": round(score, 4),
            })

        geometry_flags = []
        for gi, item in enumerate(gt):
            if item["cls"] != 1:
                continue
            x1, y1, x2, y2 = item["box"]
            box_width, box_height = x2 - x1, y2 - y1
            ratio = box_width / box_height if box_height > 0 else 0
            if ratio >= args.checkbox_wide_ratio:
                geometry_flags.append(gi)
                geometry_rows.append({
                    "image": image_path.name,
                    "annotation_index": gi,
                    "width_height_ratio": round(ratio, 3),
                    "normalized_width": round(box_width / width, 4),
                    "normalized_height": round(box_height / height, 4),
                })

        suspicious = bool(wrong_pairs or geometry_flags)
        image_rows.append({
            "image": image_path.name,
            "gt_count": len(gt),
            "prediction_count": len(pred),
            "class_aware_matches": len(matches),
            "wrong_class_spatial_matches": len(wrong_pairs),
            "wide_checkbox_annotations": len(geometry_flags),
            "review_overlay_saved": suspicious,
        })

        if suspicious:
            draw_overlay(
                image, gt, pred,
                overlay_dir / f"{image_path.stem}_review.jpg",
                wrong_pairs,
            )

        if index % 25 == 0 or index == len(image_paths):
            print(f"Processed {index}/{len(image_paths)} validation images")

    class_metrics = {}
    for cls, counts in totals.items():
        tp, fp, fn = counts["tp"], counts["fp"], counts["fn"]
        class_metrics[NAMES[cls]] = {
            **counts,
            "precision": round(tp / (tp + fp), 4) if tp + fp else 0,
            "recall": round(tp / (tp + fn), 4) if tp + fn else 0,
        }

    out_dir.mkdir(parents=True, exist_ok=True)
    report = {
        "split": "validation",
        "images_processed": len(image_rows),
        "confidence_threshold": args.conf,
        "iou_threshold": args.iou,
        "matching_method": "greedy one-to-one IoU matching",
        "class_aware_metrics": class_metrics,
        "wrong_class_spatial_matches": len(mismatch_rows),
        "wide_checkbox_annotation_flags": len(geometry_rows),
        "images_flagged_for_review": sum(r["review_overlay_saved"] for r in image_rows),
        "note": "Flags are review candidates, not proof of annotation errors. Labels were not modified.",
    }

    (out_dir / "summary.json").write_text(json.dumps(report, indent=2))

    for filename, rows in (
        ("per_image.csv", image_rows),
        ("wrong_class_matches.csv", mismatch_rows),
        ("checkbox_geometry_flags.csv", geometry_rows),
    ):
        if rows:
            with (out_dir / filename).open("w", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)
        else:
            (out_dir / filename).write_text("")

    print(json.dumps(report, indent=2))
    print(f"\nDetailed reports: {out_dir}")
    print(f"Review overlays: {overlay_dir}")


if __name__ == "__main__":
    main()
