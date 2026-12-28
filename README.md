# Dark Pattern Detector

Evidence-based, uncertainty-aware detection of dark patterns on e-commerce pages, using a Chrome extension (Manifest V3), a FastAPI backend and a React dashboard.

The system observes page behaviour over time and returns explained verdicts. It does not click, submit, purchase or change the cart.

## What it checks

| Module | What it looks at |
|---|---|
| Countdown timer / offer validity (main contribution) | Resets, increases, stalls, rate drift, reload restarts, and offers that persist after expiry |
| Hidden costs | Charges and totals across page stages |
| Discount presentation | Potentially misleading discounts |
| Cart options | Preselected options and cart additions |
| Subscription terms | How subscription terms are presented |
| Popup behaviour | Suspicious popups |

## Verdicts

`strong_evidence` > `suspicious` > `inconclusive` > `normal`

The overall verdict is the highest-ranked module verdict. No numeric "dark pattern score" is computed. A verdict is guidance about observed behaviour, not a legal or intent determination.

## Architecture

```
Chrome extension  ->  FastAPI backend  ->  SQLite
 (page evidence       (rule detectors +        |
  + screenshot)        evidence fusion,        v
                       optional YOLO)     React dashboard
```

YOLO detects UI components (button, checkbox, input field, popup, QR code). It only adds context notes and never changes a verdict.

**Stack:** Python, FastAPI, SQLAlchemy, SQLite, OpenCV, Ultralytics YOLO, JavaScript, React, Vite, Recharts, Docker.

## Project layout

```
extension/    content scripts, service worker, popup
backend/      API, detectors, database models, pytest suite
dashboard/    overview, history, analysis detail, analytics, feedback
ml/           train / evaluate / predict scripts, weights, dataset audit notes
demo-sites/   controlled pages with ground_truth.json
e2e/          end-to-end verification scripts
docs/         architecture, installation, testing, API, results
```

## Getting started

Requires Python 3.10+, Node 18+ and Chrome.

```bash
# 1. Backend (API docs at http://127.0.0.1:8000/docs)
cd backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --port 8000

# 2. Dashboard (new terminal, from the project root)
cd dashboard && npm install && npm run dev          # http://localhost:5173

# 3. Demo pages (new terminal, from the project root)
cd demo-sites && python -m http.server 8080         # http://127.0.0.1:8080
```

**Extension:** open `chrome://extensions`, enable Developer mode, choose **Load unpacked** and select `extension/`.

The extension defaults to a hosted backend (Railway) and dashboard (Vercel). For local use, set the backend URL to `http://127.0.0.1:8000` and the dashboard URL to `http://localhost:5173` in the popup settings.

**Usage:** open a page, click **Start monitoring**, keep the page open (reload if useful), then click **Analyze now**.

## Data and privacy

- Monitoring starts only when you enable it for a site.
- Page URLs are sent without the query string or hash.
- **Analyze now** also captures the visible tab and uploads the screenshot to the configured backend. Avoid using it on pages showing personal information.
- The API has no authentication. Do not expose it publicly with real data.

## Testing

```bash
cd backend && pytest                                # 52 tests
node --test extension/tests/util.test.js            # 5 tests
python e2e/run_e2e.py                               # needs playwright and httpx
```

## Results

### Rule detectors (12 handcrafted demo scenarios)

| Exact verdict matches | Precision | Recall | F1 | False-positive rate |
|---|---|---|---|---|
| 12/12 | 0.78 | 1.00 | 0.88 | 0.03 |

From the latest `e2e/score_history.py` run recorded in `PROJECT_STATUS.md`. These pages were built around the documented rules, so the figures **do not indicate real-world accuracy**.

### YOLO UI-component detector (test split)

| Class | Precision | Recall | mAP50 | mAP50-95 |
|---|---|---|---|---|
| **All** | 0.66 | 0.37 | 0.38 | 0.20 |
| Button | 0.69 | 0.66 | 0.66 | 0.33 |
| Input field | 0.70 | 0.55 | 0.64 | 0.34 |
| Checkbox | 0.44 | 0.38 | 0.30 | 0.14 |
| Popup | 0.48 | 0.24 | 0.32 | 0.21 |
| QR code | n/a | 0.00 | 0.00 | 0.00 |

About 9.5 FPS on CPU (100 images, 640 px). Source: `ml/final_test_results.json`.

## Limitations

- The test split has only 2 QR-code annotations, so QR detection is not usable or reliably measured.
- Source families and capture identifiers overlap across train, validation and test, so generalisation to unseen websites is not established.
- The dataset archive has 1,962 images, while the base paper reports 4,066 screenshots; equivalence is not confirmed.
- No independent evaluation on real shopping websites yet.
- The full screenshot capture workflow still needs dedicated verification.

## Base paper

Jang et al., *Building UI/UX Dataset for Dark Pattern Detection and YOLOv12x-based Real-Time Object Recognition Detection System*, arXiv:2512.18269 (2025). The paper detects UI components and does not decide whether they are deceptive. This project adds behavioural monitoring and graded verdicts. Novelty has not been established by a literature survey.

Dataset: [B4E2 DarkPattern YOLO DataSet](https://github.com/B4E2/B4E2-DarkPattern-YOLO-DataSet)

---

<p align="right"><b>MADHAVAN AI&amp;DS</b></p>
