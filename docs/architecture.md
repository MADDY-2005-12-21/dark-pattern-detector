# Architecture

```mermaid
flowchart LR
  W[E-commerce page] --> CS[content scripts<br/>timer / price / cart / subscription / popup / DOM scan]
  CS -->|collect evidence| BG[background service worker]
  BG -->|POST /api/analyze/evidence| API[FastAPI]
  BG -->|captureVisibleTab -> POST /api/analyze/screenshot| API
  API --> T[Timer verification] & H[Hidden cost / discount] & C[Cart] & S[Subscription] & P[Popup] & Y[YOLO components]
  T & H & C & S & P --> F[Evidence fusion]
  Y -.context only.-> F
  F --> DB[(SQLite)]
  DB --> D[React dashboard]
  BG --> POP[Extension popup]
```

## Data flow
1. The user turns monitoring on for a site. Content scripts sample the DOM (timers every 1 s, offers every 2 s, MutationObserver for new nodes). State is kept in `chrome.storage.local` so reloads/navigation can be compared.
2. "Analyze now": the service worker asks the content script for an `EvidencePayload` (URL without query string, timestamped readings, prices, option states, subscription text with font size/contrast, popups). It posts it to the backend, then uploads a screenshot (only on this user action).
3. Backend runs each detector, fuses findings, stores analysis, observations, timer events, results and evidence (traceable to the observation/element/timestamp).
4. Popup and dashboard read the stored result.

## Timer verdict rules (`detectors/timer.py`)
| Verdict | Condition |
|---|---|
| inconclusive | fewer than 3 readings or span under 10 s; or timer expired but offer availability afterwards was not observed |
| normal | progression matches real time (within 2 s / 15 %); offer ended/changed after expiry, or no expiry yet (limitation noted) |
| suspicious | any single anomaly: reset, increase, restart after reload/expiry, stall, rate mismatch, offer unchanged after expiry |
| strong_evidence | at least 2 independent signals among: repeated resets (>=2); offer unchanged across a reset; offer unchanged after expiry |

Recurring-promotion wording ("daily", "today only", ...) caps strong_evidence at suspicious. A single reset never produces strong evidence. One-sample glitches that contradict their neighbours (e.g. a placeholder after reload) are ignored and reported.

## Fusion
Precedence `strong_evidence > suspicious > inconclusive > normal`. A page with no applicable module is `inconclusive` ("nothing to assess"). Each finding keeps its evidence list, reasons and limitations. `evidence_strength` (none/low/moderate/high) is an ordinal count of independent signals, not a probability. YOLO output adds a context note only.

## Privacy
Reads page text structure only. Never reads input values, passwords or payment fields; never clicks, submits or edits the cart; URL query strings are stripped; inert until the user enables monitoring on a site. Content scripts are registered for all sites (needed to resume monitoring after a reload) but do nothing unless enabled.

## Known limitations
- User actions are inferred from trusted click events; preselection is judged from the state when monitoring started.
- Offer availability is a heuristic (enabled purchase button, no "sold out/expired" wording).
- Cross-page comparison (hidden costs) relies on stored stage data within 30 minutes on the same origin.
- Layout/class-name heuristics will miss unusual sites.
