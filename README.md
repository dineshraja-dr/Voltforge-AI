# VoltForge — AI-Assisted Low-Voltage Motor-Starter Panel Engineering Platform

> **Core Philosophy:** AI Interprets · Engineering Engines Calculate · Verified Rules Evaluate · Evidence Explains · Engineers Approve

VoltForge converts natural-language engineering briefs into structured, provenance-tracked specifications, deterministic electrical calculations, catalog-constrained component selections, compatibility audits, IEC/UL standards checks, preliminary panel layouts (SVG + React Flow), verification gates, and downloadable engineering reports (JSON, HTML, PDF).

## Supported Scope (Phase 1)
- Low-voltage (≤ 1000 V AC) three-phase AC induction motor starter panels
- Direct-On-Line (DOL) motor starting
- IEC (61439 / 60947) and UL (UL 508A / NEC 430 context) tracks (strictly separated)
- Out-of-scope configurations (Star-Delta, Soft Starters, VFDs, Single-Phase, Medium Voltage) are explicitly flagged rather than silently approximated.

## Localhost Quick Start (Phase 1)
1. Ensure your `.env` file (with `GEMINI_API_KEY` and `GEMINI_MODEL`) is placed in `backend/.env` (or project root `.env`). Never commit `.env` to Git.
2. Double-click `start_voltforge.bat` — OR run manually:
   - **Backend:**
     ```powershell
     cd d:\AI\Project\Voltforge\backend
     .\.venv\Scripts\Activate.ps1
     uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
     ```
   - **Frontend:**
     ```powershell
     cd d:\AI\Project\Voltforge\frontend
     npm run dev
     ```
3. Open **http://localhost:5173** (API Swagger Docs at **http://127.0.0.1:8000/docs**).

## Documentation Index
- [Architecture](docs/ARCHITECTURE.md)
- [Engineering Specification](docs/ENGINEERING_SPECIFICATION.md)
- [Standards Scope](docs/STANDARDS_SCOPE.md)
- [Calculation Methods](docs/CALCULATION_METHODS.md)
- [Catalog Data Policy](docs/CATALOG_DATA_POLICY.md)
- [Rule Lifecycle](docs/RULE_LIFECYCLE.md)
- [Verification Plan](docs/VERIFICATION_PLAN.md)
- [Evaluation Plan](docs/EVALUATION_PLAN.md)
- [API Documentation](docs/API_DOCUMENTATION.md)
- [Local Setup](docs/LOCAL_SETUP.md)
- [Local Testing](docs/LOCAL_TESTING.md)
- [Deployment Guide (Phase 2)](docs/DEPLOYMENT_GUIDE.md)
- [Safety and Limitations](docs/SAFETY_AND_LIMITATIONS.md)
