# TODO - Remaining Project Work

## Phase 1: Verify current implementation

1. [ ] Verify screenshot capture using captureVisibleTab.
2. [ ] Review extension monitoring and evidence reporting.
3. [ ] Confirm current backend and dashboard startup instructions.
4. [ ] Preserve the latest 52-test and demo evaluation results.

## Phase 2: Dataset preparation and YOLO

5. [ ] Download the actual dataset using Git LFS.
6. [ ] Inspect dataset files using ml/check_dataset.py.
7. [ ] Resolve the dataset size discrepancy (README: 1,960; paper: 4,066).
8. [ ] Verify ml/data.yaml and dataset class names.
9. [ ] Prepare website-level train, validation, and test splits.
10. [ ] Train YOLO using Google Colab and ml/train.py.
11. [ ] Copy the trained best.pt file into ml/weights/.
12. [ ] Run ml/evaluate.py --split test.
13. [ ] Record YOLO precision, recall, mAP, and other available metrics.

## Phase 3: Independent evaluation

14. [ ] Select real shopping websites for evaluation.
15. [ ] Check website terms and obtain permission where required.
16. [ ] Collect observations and independently label ground truth.
17. [ ] Evaluate detector performance on the collected data.
18. [ ] Report false positives, false negatives, precision, recall, and F1.

## Phase 4: Research and documentation

19. [ ] Conduct a literature survey on dark-pattern and fake-timer detection.
20. [ ] Identify and document the research gap supported by the literature.
21. [ ] Update architecture, implementation, and evaluation documentation.
22. [ ] Prepare final project report and demonstration.

## Optional future improvements

23. [ ] Export feedback for evaluation.
24. [ ] Add authentication if the backend is exposed beyond localhost.
