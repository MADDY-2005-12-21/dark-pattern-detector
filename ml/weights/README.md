# Model weights

No weights are shipped with this repository.

* Put your trained detector at `ml/weights/best.pt` (or set `DPD_YOLO_WEIGHTS` in `backend/.env`).
* Produce it with `python ml/train.py` (see docs/installation.md, Colab section), or use any Ultralytics-compatible
  detector whose class names are `button, checkbox, input_field, popup, qr_code`.
* Weights from the base paper (Jang et al.) are not redistributed here; check the authors' repository for availability.
* Until a file exists, the API reports `yolo.status = "weights_missing"` and all other modules keep working.
