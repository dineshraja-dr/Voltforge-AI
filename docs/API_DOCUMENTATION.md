# REST API Documentation (FastAPI — `http://127.0.0.1:8000`)

Interactive Swagger UI: **http://127.0.0.1:8000/docs** (or `http://localhost:8000/docs`).

## Endpoints
- `GET /api/v1/health` — Service and Gemini configuration/connection-test summary (never exposes API key).
- `GET /api/v1/settings/status` — Environment source, configured Gemini model, connection-test status, DB dialect, catalog/ruleset versions. The last test status is process-local and resets when the backend restarts.
- `POST /api/v1/settings/test-gemini` — Sends one minimal Gemini request when explicitly invoked; may consume quota. Success/failure and a safe message are exposed through settings status. App startup does not call Gemini.
- `GET /api/v1/catalog` — Search/filter component catalog (`category`, `manufacturer`, `search`, `track`).
- `GET /api/v1/standards` — Separated IEC & UL standards metadata (`track`).
- `GET /api/v1/rules` — Deterministic rules catalog (`track`).
- `GET /api/v1/calculations` — Calculation formulas & metadata.
- `GET /api/v1/designs` — List stored designs.
- `POST /api/v1/designs` — Create draft design.
- `GET /api/v1/designs/{design_id}` — Fetch full design state.
- `POST /api/v1/designs/{design_id}/parse-brief` — Parse brief via Gemini (or deterministic fallback).
- `POST /api/v1/designs/{design_id}/validate-specification` — Save engineer edits & audit spec (invalidates stale outputs).
- `POST /api/v1/designs/{design_id}/calculate` — Run deterministic calculations.
- `POST /api/v1/designs/{design_id}/select-components` — Select catalog components & evaluate compatibility.
- `POST /api/v1/designs/{design_id}/evaluate-rules` — Run deterministic rule engine.
- `POST /api/v1/designs/{design_id}/generate-layout` — Generate preliminary DIN-rail placement and a hypothetical DOL demonstration. The response includes the typed electrical model, connectivity report, separate power/control SVG pages, and legacy React Flow arrays. The generic symbols and terminal labels are unverified for both IEC and UL project tracks; this is not a standards-compliance or construction drawing.
- `POST /api/v1/designs/{design_id}/verify` — Run 10 verification gates.
- `POST /api/v1/designs/{design_id}/generate-report` — Build structured JSON report.
- `GET /api/v1/designs/{design_id}/report/html` — View/download HTML report.
- `GET /api/v1/designs/{design_id}/report/pdf` — Download PDF report.
- `POST /api/v1/designs/{design_id}/explain` — Generate grounded evidence explanation.
- `POST /api/v1/designs/{design_id}/approve` — Human reviewer approval/rejection/archive.
- `GET /api/v1/designs/{design_id}/history` — Revision snapshots & field-level diffs.
- `POST /api/v1/evaluation/run` & `GET /api/v1/evaluation/latest` — Benchmark suite.
