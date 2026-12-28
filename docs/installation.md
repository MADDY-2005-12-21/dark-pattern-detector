# Installation

## Backend (Python 3.10+)
```bash
cd backend
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --port 8000
```
`GET http://127.0.0.1:8000/api/health` shows the YOLO state: `weights_missing`, `ultralytics_missing`, `ready` or `error`. Interactive API docs: `/docs`. The first run creates `dpd.sqlite3` and `storage/`.

## Extension
1. Chrome -> `chrome://extensions` -> Developer mode -> **Load unpacked** -> select `extension/`.
2. Open a page, click the extension icon, **Start monitoring**, keep the page open (optionally reload it), then **Analyze now**.
3. Backend/dashboard URLs are editable in the popup settings (defaults `http://127.0.0.1:8000`, `http://localhost:5173`). To use a non-local backend add it to `host_permissions` in `manifest.json`.

## Dashboard (Node 18+)
```bash
cd dashboard && npm install && npm run dev        # http://localhost:5173
# optional: VITE_API_URL=http://127.0.0.1:8000 (see .env.example)
```

## Demo pages
```bash
cd demo-sites && python -m http.server 8080       # open http://127.0.0.1:8080/index.html
```
Content scripts run on any http(s) page, so the demo pages work without extra setup.

## YOLO weights and training (Google Colab)
1. Get the dataset from https://github.com/B4E2/B4E2-DarkPattern-YOLO-DataSet (the repository now appears under the name B4E2-DarkLens-YOLO-DataSet; the paper also lists Kaggle/Roboflow). It is a single ~187 MB Roboflow export zip stored with **Git LFS**: a plain `git clone` only fetches a 134-byte pointer, so install git-lfs and run `git lfs pull`, or download the file from the GitHub page. Unzip it, then run `python ml/check_dataset.py <folder>` to see the real image/label counts and class ids (the repository README says 1,960 samples, the paper says 4,066 images - report what you actually find). Use the export's own `data.yaml` (or edit `ml/data.yaml` to match). The backend expects class names `button, checkbox, input_field, popup, qr_code`; if the export calls a class `Input Bar`, rename it in the YAML or the detector's output will use that name.
2. If the dataset has no per-website split, create `manifest.csv` (`image,site`) and run `python ml/split_by_website.py ...` so one website never appears in two splits.
3. Colab: `!pip install ultralytics`, upload/mount the dataset, then `!python ml/train.py --data ml/data.yaml --model yolo11s.pt --epochs 100` (use a small model unless you have a large GPU; `yolo12x.pt` needs a recent ultralytics and lots of VRAM).
4. Copy `runs/detect/dpd_ui_detector/weights/best.pt` to `ml/weights/best.pt` (or set `DPD_YOLO_WEIGHTS`).
5. `python ml/evaluate.py --split test` for precision/recall/mAP and FPS with hardware details; `python ml/predict.py shot.png` for annotated output.
