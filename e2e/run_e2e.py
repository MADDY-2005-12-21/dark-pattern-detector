"""End-to-end verification: real Chromium + the real extension content scripts + the real FastAPI backend.

What is exercised:   modules/*.js and content.js (loaded with a small chrome.* shim), demo pages, REST API,
                     detectors, evidence fusion, SQLite, screenshot upload path.
What is NOT covered: manifest loading, background.js service worker, popup UI (Chromium in the build
                     sandbox refused to load unpacked extensions) - see docs/testing.md.
Usage:  python e2e/run_e2e.py            (needs: pip install playwright httpx ; playwright chromium)
Output: docs/evaluation_results.json and docs/evaluation_results.md  (measured values only)
"""
import asyncio, json, os, platform, shutil, subprocess, sys, tempfile, time
from pathlib import Path

import httpx
from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parents[1]
EXT = ROOT / "extension"
DEMO = ROOT / "demo-sites"
API = "http://127.0.0.1:8000"
SITE = "http://127.0.0.1:8080"
FLAGGED = {"suspicious", "strong_evidence"}
CATEGORIES = ["fake_urgency_timer", "hidden_cost", "misleading_discount", "cart_manipulation", "subscription_trap", "suspicious_popup"]
SCRIPTS = ["modules/util.js", "modules/detector.js", "modules/timer.js", "modules/priceMonitor.js", "modules/cartMonitor.js", "modules/subscriptionMonitor.js", "content.js"]

SHIM = """
(() => {
  const P = "__dpd_ext_", ls = window.localStorage;
  window.chrome = { runtime: { onMessage: { addListener(fn) { (window.__dpdL = window.__dpdL || []).push(fn); } } },
    storage: { local: {
      get(k, cb) { const o = {}; const v = ls.getItem(P + k); if (v !== null) o[k] = JSON.parse(v); cb(o); },
      set(o, cb) { for (const k in o) ls.setItem(P + k, JSON.stringify(o[k])); cb && cb(); },
      remove(k, cb) { ls.removeItem(P + k); cb && cb(); } } } };
  window.__dpdSend = (msg) => new Promise((res) => { (window.__dpdL || []).forEach((fn) => fn(msg, {}, res)); });
  const run = () => { %s };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", run); else run();
})();
"""


def init_script():
    return SHIM % "\n".join(f"(function(){{\n{(EXT / s).read_text()}\n}})();" for s in SCRIPTS)


async def run_scenario(browser, sc, client):
    ctx = await browser.new_context(viewport={"width": 1280, "height": 720})
    page = await ctx.new_page()
    await page.add_init_script(init_script())
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    per = sc["monitor_seconds"]
    await page.goto(f"{SITE}/{sc['pages'][0]}")
    await page.evaluate("__dpdSend({type:'DPD_START'})")           # the user pressing "Start monitoring"
    for _ in range(sc.get("reloads", 0)):
        await asyncio.sleep(per)
        await page.reload()                                          # monitoring auto-resumes from the stored flag
    for nxt in sc["pages"][1:]:
        await asyncio.sleep(per)
        await page.click("a.btn")                                    # trusted click (real input event)
        await page.wait_for_url(f"**/{nxt}")
    await asyncio.sleep(per)
    col = await page.evaluate("__dpdSend({type:'DPD_COLLECT'})")
    payload = col["payload"]
    t0 = time.perf_counter()
    r = await client.post(f"{API}/api/analyze/evidence", json=payload)
    rt = (time.perf_counter() - t0) * 1000
    r.raise_for_status()
    res = r.json()
    shot = await page.screenshot()
    sr = await client.post(f"{API}/api/analyze/screenshot", files={"file": ("s.png", shot, "image/png")}, data={"analysis_id": str(res["id"])})
    visual = sr.json()["visual"]["status"] if sr.status_code == 200 else f"http {sr.status_code}"
    await ctx.close()
    by_cat = {}
    for f in res["results"]:
        order = ["normal", "inconclusive", "suspicious", "strong_evidence"]
        if f["category"] not in by_cat or order.index(f["verdict"]) > order.index(by_cat[f["category"]]):
            by_cat[f["category"]] = f["verdict"]
    return {"id": sc["id"], "analysis_id": res["id"], "expected_category": sc["category"], "expected": sc["expected"],
            "category_verdict": by_cat.get(sc["category"], "not_applicable"), "overall": res["verdict"], "by_category": by_cat,
            "summary": res["summary"], "api_processing_ms": res["processing_ms"], "api_roundtrip_ms": round(rt, 1),
            "payload_kb": round(len(json.dumps(payload)) / 1024, 1), "yolo_status": visual, "page_errors": errors}


def metrics(rows):
    tp = fp = fn = tn = 0
    cells = []
    for r in rows:
        for c in CATEGORIES:
            exp_pos = (c == r["expected_category"] and r["expected"] in FLAGGED)
            got_pos = r["by_category"].get(c) in FLAGGED
            tp += exp_pos and got_pos; fn += exp_pos and not got_pos; fp += (not exp_pos) and got_pos; tn += (not exp_pos) and not got_pos
            if (not exp_pos) and got_pos or (exp_pos and not got_pos):
                cells.append(f"{r['id']}: {c} expected {'flag' if exp_pos else 'no flag'}, got {r['by_category'].get(c, 'n/a')}")
    prec = tp / (tp + fp) if tp + fp else None
    rec = tp / (tp + fn) if tp + fn else None
    f1 = 2 * prec * rec / (prec + rec) if prec and rec else None
    fpr = fp / (fp + tn) if fp + tn else None
    exact = sum(1 for r in rows if r["category_verdict"] == r["expected"])
    return {"TP": tp, "FP": fp, "FN": fn, "TN": tn, "precision": prec, "recall": rec, "f1": f1, "false_positive_rate": fpr,
            "exact_verdict_matches": f"{exact}/{len(rows)}", "mismatches": cells}


async def main():
    gt = json.loads((DEMO / "ground_truth.json").read_text())["scenarios"]
    tmp = Path(tempfile.mkdtemp())
    env = dict(os.environ, DPD_DATABASE_URL=f"sqlite:///{tmp}/e2e.sqlite3", DPD_STORAGE_DIR=str(tmp / "storage"))
    api = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--port", "8000", "--log-level", "warning"], cwd=ROOT / "backend", env=env)
    web = subprocess.Popen([sys.executable, "-m", "http.server", "8080", "--bind", "127.0.0.1"], cwd=DEMO, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        async with httpx.AsyncClient(timeout=60) as client:
            for _ in range(40):
                try:
                    if (await client.get(f"{API}/api/health")).status_code == 200: break
                except Exception: await asyncio.sleep(0.5)
            health = (await client.get(f"{API}/api/health")).json()
            async with async_playwright() as p:
                browser = await p.chromium.launch()
                sem = asyncio.Semaphore(6)
                async def guarded(sc):
                    async with sem:
                        return await run_scenario(browser, sc, client)
                t0 = time.time()
                rows = await asyncio.gather(*[guarded(sc) for sc in gt])
                wall = time.time() - t0
                version = browser.version
                await browser.close()
    finally:
        api.terminate(); web.terminate()
    m = metrics(rows)
    out = {"environment": {"chromium": version, "python": platform.python_version(), "os": platform.platform(), "cpu_count": os.cpu_count(), "wall_seconds": round(wall)},
           "yolo": health["yolo"], "scenarios": rows, "metrics": m,
           "caveats": ["Verification set: 12 hand-built demo pages whose expected verdicts come from the same documented rules; not an independent benchmark.",
                       "Extension content scripts ran in Chromium via a chrome.* shim; manifest/background/popup were not exercised.",
                       "YOLO metrics are NOT reported: no trained weights exist in this environment."]}
    (ROOT / "docs").mkdir(exist_ok=True)
    (ROOT / "docs" / "evaluation_results.json").write_text(json.dumps(out, indent=2))
    f = lambda v: "n/a" if v is None else f"{v:.2f}"
    lat = sorted(r["api_processing_ms"] for r in rows)
    md = ["# Measured evaluation results (end-to-end verification set)", "",
          "Generated by `python e2e/run_e2e.py`. Values below were **measured**, not estimated.", "",
          f"Environment: Chromium {version}, Python {platform.python_version()}, {os.cpu_count()} CPU(s), wall time {round(wall)} s.", "",
          "| Scenario | Module | Expected | Got (module) | Overall | API ms |", "|---|---|---|---|---|---|"]
    for r in rows:
        ok = "OK" if r["category_verdict"] == r["expected"] else "MISMATCH"
        md.append(f"| {r['id']} | {r['expected_category']} | {r['expected']} | {r['category_verdict']} ({ok}) | {r['overall']} | {r['api_processing_ms']} |")
    md += ["", f"Flag detection over {len(rows)} scenarios x {len(CATEGORIES)} modules ({len(rows) * len(CATEGORIES)} cells; flagged = suspicious or strong evidence):", "",
           f"- TP {m['TP']}, FP {m['FP']}, FN {m['FN']}, TN {m['TN']}", f"- Precision {f(m['precision'])}, recall {f(m['recall'])}, F1 {f(m['f1'])}, false-positive rate {f(m['false_positive_rate'])}",
           f"- Exact verdict matches (target module): {m['exact_verdict_matches']}",
           f"- API processing time per analysis: median {lat[len(lat)//2]} ms, max {lat[-1]} ms (payload sizes {min(r['payload_kb'] for r in rows)}-{max(r['payload_kb'] for r in rows)} KB)",
           f"- YOLO status during run: `{health['yolo']['status']}` (no YOLO metrics reported)", ""]
    if m["mismatches"]:
        md += ["Mismatches:", *[f"- {x}" for x in m["mismatches"]], ""]
    md += ["Caveats:", *[f"- {c}" for c in out["caveats"]]]
    (ROOT / "docs" / "evaluation_results.md").write_text("\n".join(md))
    print("\n".join(md))


asyncio.run(main())
