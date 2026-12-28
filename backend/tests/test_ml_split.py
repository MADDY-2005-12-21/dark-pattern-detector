import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "ml"))
from split_by_website import split_sites


def test_no_site_in_two_splits_and_deterministic():
    sites = {f"site{i}": (i % 7) + 1 for i in range(60)}
    a = split_sites(sites, seed=1)
    assert a == split_sites(sites, seed=1)
    assert set(a) == set(sites) and set(a.values()) == {"train", "val", "test"}
    sizes = {k: sum(n for s, n in sites.items() if a[s] == k) for k in ("train", "val", "test")}
    assert sizes["train"] > sizes["val"] and sizes["train"] > sizes["test"]


def test_check_dataset_reports_counts_and_bad_lines(tmp_path):
    from check_dataset import check
    for split in ("train", "valid"):
        (tmp_path / split / "images").mkdir(parents=True); (tmp_path / split / "labels").mkdir(parents=True)
    (tmp_path / "train/images/a.jpg").write_bytes(b"x"); (tmp_path / "train/labels/a.txt").write_text("0 0.5 0.5 0.2 0.2\n3 0.1 0.1 0.1 0.1\n")
    (tmp_path / "train/images/b.jpg").write_bytes(b"x")                      # no label file
    (tmp_path / "valid/images/c.jpg").write_bytes(b"x"); (tmp_path / "valid/labels/c.txt").write_text("1 2.0 0.5 0.2 0.2\nnot a label\n")
    r = check(tmp_path)
    assert r["train"]["images"] == 2 and r["train"]["images_without_label_file"] == 1 and r["train"]["class_instances"] == {0: 1, 3: 1}
    assert r["valid"]["n_malformed"] == 2
