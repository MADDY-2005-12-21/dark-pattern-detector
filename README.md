# Dark Pattern Detector

Evidence-based, uncertainty-aware detection of dark patterns on e-commerce pages. Chrome extension (Manifest V3) +
FastAPI backend (SQLite, optional YOLO UI-component detector) + React dashboard.

**Base paper:** Jang et al., *Building UI/UX Dataset for Dark Pattern Detection and YOLOv12x-based Real-Time Object
Recognition Detection System*, arXiv:2512.18269 (2025). That paper detects UI components (button, checkbox, input field,
popup, QR code). It does **not** decide whether a component is deceptive. This project adds behavioural monitoring
and graded, explained verdicts on top of component detection. Whether each addition is novel has **not** been
established by a literature search; do not claim novelty without one.

**Main contribution:** fake-urgency detection by timer monitoring + offer-validity verification (`backend/app/detectors/timer.py`).
Supporting modules: hidden costs, misleading discounts, cart/preselected options, subscription terms, suspicious popups.

Verdicts: `normal`, `suspicious`, `strong_evidence`, `inconclusive`. No numeric "dark pattern score" is computed; YOLO
confidence is never treated as dark-pattern confidence.

## Layout
```
extension/   MV3 extension (content scripts, service worker, popup)
backend/     FastAPI app, detectors, SQLAlchemy models, pytest suite
ml/          YOLO train / evaluate / predict scripts, website-level split tool, data.yaml, weights/ (empty)
dashboard/   React + Vite + Recharts
demo-sites/  controlled pages with known behaviour + ground_truth.json
e2e/         real-Chromium end-to-end verification
docs/        architecture, installation, testing, API, measured results
```

## Quick start (details: docs/installation.md)
```bash
cd backend && pip install -r requirements.txt && cp .env.example .env
uvicorn app.main:app --port 8000                       # API + docs at /docs
cd ../dashboard && npm install && npm run dev           # http://localhost:5173
cd ../demo-sites && python -m http.server 8080          # demo pages
# Chrome: chrome://extensions -> Developer mode -> Load unpacked -> extension/
```

## Status
See `PROJECT_STATUS.md` (what is implemented and tested, what is not) and `TODO.md`.
Watermark: MADHAVAN AI&DS.
