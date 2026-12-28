"""Score the analyses stored in YOUR running backend against demo-sites/ground_truth.json.

    python e2e/score_history.py                       # backend at http://127.0.0.1:8000
    python e2e/score_history.py --api http://127.0.0.1:8000 --show-mismatches

For every scenario it takes the NEWEST analysis of the scenario's last page (e.g. the checkout page for hidden-charge),
compares the target module's verdict with the expected one, and computes precision / recall / F1 / false-positive rate
over scenarios x modules exactly like e2e/run_e2e.py. Scenarios you never analysed are listed as MISSING and are not scored.
Standard library only. These numbers verify the demo set; they are not an independent benchmark.
"""
import argparse, json, sys, urllib.request
from pathlib import Path
from urllib.parse import urlparse

FLAGGED = {"suspicious", "strong_evidence"}
ORDER = ["normal", "inconclusive", "suspicious", "strong_evidence"]
CATEGORIES = ["fake_urgency_timer", "hidden_cost", "misleading_discount", "cart_manipulation", "subscription_trap", "suspicious_popup"]
GT = Path(__file__).resolve().parents[1] / "demo-sites" / "ground_truth.json"


def get(api, path):
    with urllib.request.urlopen(api + path, timeout=20) as r:
        return json.load(r)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--api", default="http://127.0.0.1:8000")
    ap.add_argument("--show-mismatches", action="store_true")
    a = ap.parse_args()
    try:
        items = get(a.api, "/api/history?limit=200")["items"]
    except Exception as e:
        sys.exit(f"Cannot reach the backend at {a.api}: {e}")
    scenarios = json.loads(GT.read_text())["scenarios"]
    latest = {}                                   # page file name -> newest analysis summary (history is newest first)
    for it in items:
        page = Path(urlparse(it["url"]).path).name
        latest.setdefault(page, it)
    rows, missing = [], []
    for sc in scenarios:
        last = sc["pages"][-1]
        it = latest.get(last)
        if not it:
            missing.append(sc["id"]); continue
        d = get(a.api, f"/api/analysis/{it['id']}")
        by_cat = {}
        for r in d["results"]:
            if r["category"] not in by_cat or ORDER.index(r["verdict"]) > ORDER.index(by_cat[r["category"]]):
                by_cat[r["category"]] = r["verdict"]
        rows.append({"sc": sc, "id": it["id"], "by_cat": by_cat, "got": by_cat.get(sc["category"], "not_applicable"), "detail": d})
    tp = fp = fn = tn = 0
    print(f"{'scenario':28} {'module':20} {'expected':16} {'got':16} analysis")
    for r in rows:
        sc = r["sc"]
        ok = "OK " if r["got"] == sc["expected"] else "XX "
        print(f"{sc['id']:28} {sc['category']:20} {sc['expected']:16} {r['got']:16} #{r['id']} {ok}")
        for c in CATEGORIES:
            exp_pos = c == sc["category"] and sc["expected"] in FLAGGED
            got_pos = r["by_cat"].get(c) in FLAGGED
            tp += exp_pos and got_pos; fn += exp_pos and not got_pos; fp += (not exp_pos) and got_pos; tn += (not exp_pos) and not got_pos
    if missing:
        print("\nMISSING (not analysed yet, not scored):", ", ".join(missing))
    if not rows:
        sys.exit("Nothing to score yet.")
    f = lambda v: "n/a" if v is None else f"{v:.2f}"
    prec = tp / (tp + fp) if tp + fp else None
    rec = tp / (tp + fn) if tp + fn else None
    f1 = 2 * prec * rec / (prec + rec) if prec and rec else None
    fpr = fp / (fp + tn) if fp + tn else None
    exact = sum(1 for r in rows if r["got"] == r["sc"]["expected"])
    print(f"\nScored {len(rows)} scenarios x {len(CATEGORIES)} modules.  TP {tp}  FP {fp}  FN {fn}  TN {tn}")
    print(f"Precision {f(prec)}  Recall {f(rec)}  F1 {f(f1)}  False-positive rate {f(fpr)}  Exact verdict matches {exact}/{len(rows)}")
    bad = [r for r in rows if r["got"] != r["sc"]["expected"]]
    if bad and a.show_mismatches:
        print("\n--- Mismatches (send this section to your guide/assistant) ---")
        for r in bad:
            d, sc = r["detail"], r["sc"]
            print(f"\n{sc['id']}: expected {sc['expected']}, got {r['got']} (analysis #{r['id']}, {d['url']})")
            print("  overall:", d["verdict"], "|", d["summary"])
            for res in d["results"]:
                print(f"  - {res['category']}: {res['verdict']} | {res['explanation']}")
            print("  not assessed:", ", ".join(d["modules_not_applicable"]) or "none")
            if sc["category"] == "cart_manipulation":
                opts = [o for o in d.get("observations", [])]  # not exposed; evidence list below shows what was seen
            for res in d["results"]:
                for e in res["evidence"][:6]:
                    print(f"      evidence: {e['description']}")
    if bad and not a.show_mismatches:
        print("\nRe-run with --show-mismatches for details of the failed scenarios.")


if __name__ == "__main__":
    main()
