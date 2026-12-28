"""Sanity-check a YOLO-format dataset before training (run it on the real dataset after unzipping).

    python ml/check_dataset.py path/to/dataset            # expects <split>/images + <split>/labels (Roboflow) or images/<split> + labels/<split>
Reports: images/labels per split, images without labels, malformed label lines, class histogram per split.
It reports what it finds; it does not assume the paper's numbers (the paper says 4,066 images, the repository README says 1,960).
"""
import argparse, json, sys
from collections import Counter
from pathlib import Path

IMG = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


def find_splits(root: Path):
    out = {}
    for split in ("train", "valid", "val", "test"):
        for imgs, labs in ((root / split / "images", root / split / "labels"), (root / "images" / split, root / "labels" / split)):
            if imgs.is_dir():
                out[split] = (imgs, labs)
                break
    return out


def check(root: Path):
    report = {}
    for split, (imgs, labs) in find_splits(root).items():
        images = [p for p in imgs.iterdir() if p.suffix.lower() in IMG]
        hist, bad, missing = Counter(), [], 0
        for p in images:
            lf = labs / (p.stem + ".txt")
            if not lf.is_file():
                missing += 1
                continue
            for n, line in enumerate(lf.read_text().splitlines(), 1):
                parts = line.split()
                if not parts:
                    continue
                try:
                    c = int(parts[0]); vals = [float(v) for v in parts[1:5]]
                    if len(parts) < 5 or any(v < 0 or v > 1 for v in vals):
                        raise ValueError
                    hist[c] += 1
                except ValueError:
                    bad.append(f"{lf.name}:{n}")
        report[split] = {"images": len(images), "images_without_label_file": missing, "malformed_lines": bad[:10], "n_malformed": len(bad), "class_instances": dict(sorted(hist.items()))}
    return report


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("root")
    r = check(Path(ap.parse_args().root))
    if not r:
        sys.exit("No <split>/images folders found. Check the path and the dataset's own data.yaml.")
    print(json.dumps(r, indent=2))
    ids = {c for s in r.values() for c in s["class_instances"]}
    print("class ids seen:", sorted(ids), "(compare with the names: order in the dataset's data.yaml)")


if __name__ == "__main__":
    main()
