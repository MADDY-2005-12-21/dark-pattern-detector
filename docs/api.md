# API (also served interactively at /docs)

| Method | Path | Purpose |
|---|---|---|
| GET | /api/health | service, DB and YOLO status |
| POST | /api/analyze | evidence JSON (+ optional `screenshot_b64`) in one call |
| POST | /api/analyze/evidence | evidence only; returns full analysis (id, verdict, results, timelines, `processing_ms`) |
| POST | /api/analyze/screenshot | multipart `file` (+ optional `analysis_id`): run YOLO, attach and annotate |
| GET | /api/history | `limit, offset, verdict, domain` |
| GET | /api/history/{id} | summary |
| GET | /api/analysis/{id} | full detail: results, evidence, timers, offers, price observations, timer events, visual, feedback |
| GET | /api/analysis/{id}/screenshot | image (`?annotated=true`) |
| GET | /api/statistics | totals, verdict/category counts, daily trend, top domains, feedback counts |
| POST | /api/feedback | `{analysis_id, result_id?, agrees, suggested_verdict?, comment}` |
| GET | /api/feedback | stored feedback |
| DELETE | /api/analysis/{id} | delete an analysis and its evidence |

## Evidence payload (abridged)
```json
{"url": "https://shop/p/1", "title": "...",
 "timers": [{"id": "div#t", "label": "Offer ends in", "element": "div#t", "obs": [{"t": 1700000000000, "value_s": 59, "raw": "00:59"}], "reload_events": []}],
 "offers": [{"id": "o", "obs": [{"t": 1700000000000, "price": 499, "original_price": 999, "available": true}]}],
 "charges": [], "totals": [], "disclosures": [], "cart_options": [], "cart_additions": [],
 "subscription": [], "popups": [], "dom_counts": {}}
```
`t` is browser epoch milliseconds. Sizes are capped; unknown fields are ignored. Errors: 400 (bad image/verdict filter), 404, 415, 422 (validation).
