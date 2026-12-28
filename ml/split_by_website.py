"""Leakage-safe dataset split: all screenshots of one website go to the SAME split.

Input : CSV with columns  image,site   (image = path relative to --images-dir; site = website/app identifier)
Output: <out>/images/{train,val,test}/ and <out>/labels/{train,val,test}/ (YOLO label .txt files copied alongside)
    python ml/split_by_website.py --manifest manifest.csv --images-dir raw/images --labels-dir raw/labels --out dataset
"""
import argparse, csv, random, shutil
from collections import defaultdict
from pathlib import Path


def split_sites(sites, ratios=(0.7, 0.15, 0.15), seed=42):
    """Return {site: split}. Sites are shuffled with a fixed seed and assigned greedily by image count."""
    sites = dict(sites)  # site -> n_images
    names = sorted(sites)
    random.Random(seed).shuffle(names)
    total = sum(sites.values())
    targets = dict(zip(("train", "val", "test"), (r * total for r in ratios)))
    filled = {k: 0 for k in targets}
    out = {}
    for s in names:
        # put the site in the split that is furthest below its target share
        k = max(targets, key=lambda k: (targets[k] - filled[k]) / max(targets[k], 1))
        out[s] = k
        filled[k] += sites[s]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--images-dir", required=True)
    ap.add_argument("--labels-dir", required=True)
    ap.add_argument("--out", default="dataset")
    ap.add_argument("--seed", type=int, default=42)
    a = ap.parse_args()
    rows = list(csv.DictReader(open(a.manifest, newline="")))
    count = defaultdict(int)
    for r in rows:
        count[r["site"]] += 1
    assign = split_sites(count, seed=a.seed)
    for r in rows:
        split = assign[r["site"]]
        img = Path(a.images_dir) / r["image"]
        lab = Path(a.labels_dir) / (Path(r["image"]).stem + ".txt")
        for kind, src in (("images", img), ("labels", lab)):
            if src.is_file():
                dst = Path(a.out) / kind / split
                dst.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst / src.name)
    per = defaultdict(int)
    for s, k in assign.items():
        per[k] += count[s]
    print("images per split:", dict(per), "| sites per split:", {k: sum(1 for v in assign.values() if v == k) for k in per})


if __name__ == "__main__":
    main()
