# Local Setup Guide (Windows — Phase 1)

## Prerequisites
- Windows 10/11
- Python 3.11+ (tested on Python 3.14.7)
- Node.js 20+ and npm (tested on Node v24.19.0 / npm 11.7.0)

## 1. Environment Configuration (`.env`)
Place your `.env` file in `d:\AI\Project\Voltforge\backend\.env` (or `d:\AI\Project\Voltforge\.env`).
Do **not** commit `.env` to Git (`.gitignore` already excludes `.env` and `.env.*` while keeping `.env.example`).
Required variables (see `.env.example`):
```ini
GEMINI_API_KEY=<your_existing_key>
GEMINI_MODEL=gemini-3.5-flash-lite
DATABASE_URL=sqlite:///./voltforge.db
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
```
If `GEMINI_API_KEY` is not yet present, VoltForge runs in deterministic non-AI fallback mode so all engineering engines, catalog, rules, layout, verification, and PDF/HTML reports still work locally.

## 2. Backend Setup
```powershell
cd d:\AI\Project\Voltforge\backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

## 3. Frontend Setup
```powershell
cd d:\AI\Project\Voltforge\frontend
npm install
npm run dev
```

## 4. Quick Launcher
Run `start_voltforge.bat` in `d:\AI\Project\Voltforge\` to open both backend (`http://127.0.0.1:8000`) and frontend (`http://localhost:5173`) in separate terminals.
