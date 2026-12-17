# VoltForge Architecture

## System Layers
1. **Frontend (`frontend/`)**: React 18 + TypeScript + Vite + Tailwind CSS dashboard with a model-backed schematic editor for component selection, placement, rotation, and layout undo/redo, running on `http://localhost:5173` (API at `http://127.0.0.1:8000`).
2. **REST API (`backend/app/api/`)**: FastAPI routers (`designs.py`, `libraries.py`) with Pydantic request/response validation.
3. **AI Layer (`backend/app/ai/`)**: Uses official `google-genai` SDK (`GeminiClient`) for brief parsing, clarification questions, and evidence explanations, with deterministic fallback when `GEMINI_API_KEY` is absent or unreachable. A minimal Gemini connection check is user-triggered; its process-local result is exposed without exposing the API key.
4. **Engineering Engines (`backend/app/engines/`)**:
   - `calculations.py`: Independent deterministic electrical formulas.
   - `catalog.py`: Versioned component catalog (`CATALOG_VERSION`).
   - `selection.py`: Criteria-based candidate filtering + rejection reasons.
   - `compatibility.py`: Cross-component electrical/mechanical pairing checks.
   - `standards.py`: Separated IEC & UL standards metadata.
   - `rule_engine.py`: Versioned deterministic rules outputting strict statuses (`PASS`, `FAIL`, `UNKNOWN`, `NOT_VERIFIED`, `NOT_IMPLEMENTED`, `OUT_OF_SCOPE`, `REVIEW_REQUIRED`, `PENDING_PHYSICAL_VERIFICATION`).
   - `layout.py`: DIN-rail placement, clearance checks, and preliminary physical-panel SVG.
   - `electrical_model.py` and `schematic_renderer.py`: typed terminal/net/page model, deterministic graph validation, hypothetical DOL SVG pages generated from the model, and placement updates that preserve terminal references and reroute orthogonal conductors. The same generic symbol primitives are used for IEC/UL track labels; wire creation/editing, component library workflows, and standards-specific symbol profiles are not yet implemented. The API retains legacy React Flow connectivity arrays.
   - `verification.py`: 10 verification gates separating software checks from physical tests and human approval.
   - `reporting.py`: JSON, HTML, and ReportLab PDF exports.
   - `evaluation.py`: Automated 9-case benchmark suite.
5. **Persistence (`backend/app/database.py`, `models/db_models.py`, `alembic/`)**: SQLAlchemy 2.0 + Alembic migrations defaulting to local SQLite (`voltforge.db`) and ready for PostgreSQL in Phase 2.
