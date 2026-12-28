# Report material (draft notes)

**Base paper vs this project.** The base paper contributes a 4,066-image, five-class UI-component dataset and YOLOv12x results it reports as 0.928 mAP@50 and 40.5 FPS (validation, hardware not stated). This project reuses visual component detection as context and adds DOM/behaviour monitoring, timer and offer-validity verification, four supporting modules, graded verdicts with limitations, a dashboard and history.

**Claims you can make today:** the pipeline works end-to-end on 12 controlled pages (see docs/evaluation_results.md) and the backend passes its unit tests.
**Claims you cannot make yet:** any YOLO accuracy/speed of your own; accuracy on real websites; novelty of any module (no literature search done); that the extension works in Chrome until you have loaded it.

**Suggested experiments:** (1) YOLO-only vs YOLO + behaviour vs full fusion on an independently labelled real-site set, split by website; (2) timer module ablation: reset-only rule vs reset + offer-validity rule, reporting false positives on sites with legitimate recurring promotions; (3) detection latency (time from first anomaly to verdict) and API response time.


**Dataset facts verified from the public repository (checked December 2026, files not downloadable from the build sandbox):** the repository README describes 1,960 labelled samples in five classes (Button, Checkbox, QR Code, Popup, Input Bar), while the paper reports 4,066 images and class instance counts of 1,691 / 1,045 / 1,537 / 210 / 430. The released data is one Roboflow YOLOv12 export zip. Resolve this discrepancy by counting the real files (`ml/check_dataset.py`) before quoting a dataset size in your report; consider asking the authors.
