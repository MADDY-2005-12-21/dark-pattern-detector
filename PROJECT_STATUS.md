# Project Status

Legend: DONE = implemented and tested; PARTIAL = implemented, but testing is incomplete; BLOCKED = requires resources or data not yet available.

## Done (tested)

- Backend API, SQLite database, validation, and CORS.
- Backend test suite: **52 tests passed** in the latest recorded run.
- Timer verification engine: progression, resets, increases, stalls, rate drift, reload restarts, expiry, offer persistence, glitch filtering, and recurring-promotion handling.
- Hidden-cost, discount, cart/preselected-option, subscription, and popup detectors with evidence fusion.
- Chrome extension loaded and tested manually in Chrome against the local demo environment. Monitoring and evidence reporting were verified.
- Dashboard: Overview, History, Analysis Details, timer timeline, Analytics, and Feedback. Dashboard built and rendered against the local backend.
- ML scripts compile; website-level split logic has unit tests; prediction handles missing model weights gracefully.
- Timer regression fixes verified:
  - Reload restarts after an expired persistent offer do not incorrectly increase the evidence level.
  - The first post-expiry offer observation is used to determine whether the offer actually changed.
- Latest demo evaluation using e2e/score_history.py:
  - Exact expected verdict matches: 12/12.
  - TP: 7, FP: 2, FN: 0, TN: 63.
  - Precision: 0.78, recall: 1.00, F1: 0.88, false-positive rate: 0.03.

## Partial

- Screenshot capture using captureVisibleTab is implemented, but its complete workflow still needs dedicated verification.
- The 12 demo scenarios verify expected behaviour on handcrafted pages. They do not establish general real-world detection accuracy.
- The older evaluation in docs/evaluation_results.md records a separate Chromium-shim run. Its metrics must not be combined with the later score_history.py results.

## Blocked / not done

- YOLO model weights are missing: ml/weights/best.pt does not exist. No trained YOLO model metrics are available yet.
- Dataset has not been downloaded and inspected. The repository contains a Git LFS dataset reference/archive whose actual contents and size still need verification.
- YOLO training and test evaluation have not been completed.
- Independent evaluation on real shopping websites has not been completed.
- Ground-truth labels for external evaluation must be collected independently of the detector rules.
- A literature survey is still required before making research novelty claims.

## Important evaluation limitations

- The 12 demo scenarios are handcrafted and their expected outcomes are based on the project's documented rules.
- A 12/12 match means all 12 tested scenarios matched their expected verdicts; it does not mean 100% real-world accuracy.
- The latest score_history.py metrics and the older Chromium-shim evaluation are separate runs using different evaluation procedures.
- YOLO metrics must not be reported until a trained model is evaluated on a held-out test set.
