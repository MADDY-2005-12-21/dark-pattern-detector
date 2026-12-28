# Testing

| Layer | Command | Covers |
|---|---|---|
| Backend unit/API | `cd backend && pytest` | timer progression/reset/expiry/offer persistence/glitches, price, cart, subscription, popup, fusion, endpoints, DB relations/cascade, CORS, screenshot interface (stubbed model), split logic |
| Extension helpers | `node --test extension/tests/util.test.js` | timer-text and money parsing (no dependencies) |
| End-to-end | `python e2e/run_e2e.py` (needs `pip install playwright httpx && playwright install chromium`) | real Chromium + real extension content scripts + backend on 12 demo pages; writes `docs/evaluation_results.{json,md}` |
| YOLO | `python ml/evaluate.py` | needs real weights; **not run in the build environment** |

## What the e2e harness does and does not prove
- It injects the extension's real `modules/*.js` and `content.js` into pages via a small `chrome.storage`/`chrome.runtime` shim, simulates the user pressing Start, real reloads and a real click, collects the payload and sends it to the live API.
- It does **not** load the manifest, the service worker or the popup (the build sandbox's Chromium refused unpacked extensions). Test those manually (docs/installation.md).
- Expected verdicts (`demo-sites/ground_truth.json`) follow from the page design and the documented rules; this is a verification set, not an independent benchmark, and 12 pages cannot estimate real-world precision/recall. Collect real, independently labelled observations for the report.

## Manual checklist for the extension
Load unpacked without errors; popup shows backend online; Start -> badge ON; reload keeps monitoring; Analyze -> verdict card; screenshot note appears or screenshot is stored; Stop; Reset; "Open full report" opens the dashboard detail page.
