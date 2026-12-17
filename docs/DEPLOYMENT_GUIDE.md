# Phase 2 Public Deployment Guide (Execute Only After Phase 1 Verification)

> **Important:** Complete and verify all Phase 1 localhost tests before deploying publicly. Never commit `.env` or put `GEMINI_API_KEY` in frontend code.

## Recommended Free / Low-Cost Architecture (Verified Hosting Constraints)
1. **Frontend (`frontend/`) → Vercel (Hobby Plan — $0/month for personal/non-commercial use)**
   - Automatic HTTPS, 100 GB bandwidth/month, 1M CDN requests/month, native GitHub auto-deploy.
   - *Limitation:* Hobby tier is strictly non-commercial; commercial/company deployments require Vercel Pro ($20/month). Alternative: Cloudflare Pages or Netlify.
2. **Backend (`backend/`) → Render (Free Web Service — $0/month)**
   - Supports Python/FastAPI (`uvicorn app.main:app --host 0.0.0.0 --port $PORT`), private environment variables, GitHub auto-deploy, 750 free instance hours/month, 512 MB RAM.
   - *Limitations:* Spins down after 15 minutes of inactivity (30–60s cold start on next request); local disk is ephemeral (SQLite files are wiped on redeploy/restart!).
3. **Database → Neon Serverless PostgreSQL (Free Tier — $0/month)**
   - Persistent PostgreSQL (up to 1 GB storage per project, 100 compute-unit hours/month, does not expire after 30 days unlike Render's 30-day free PostgreSQL).
   - *Limitation:* Scales to zero after 5 minutes idle (sub-second cold wake).

## Step-by-Step Deployment Checklist (Phase 2)
1. **Verify `.gitignore` & Clean Git Repo**:
   - Confirm `.env` is ignored (`git status` must NOT list `.env` or `*.db`).
   - Confirm `.env.example` has placeholders only.
2. **Push to Private/Public GitHub Repository**:
   - Push `backend/`, `frontend/`, `docs/`, `.gitignore`, `.env.example`, `README.md`.
3. **Create Hosted PostgreSQL on Neon**:
   - Create a Neon project and copy the PostgreSQL `DATABASE_URL` (`postgresql+psycopg://...` or `postgresql://...`; install `psycopg[binary]` in `requirements.txt` when switching from SQLite to PostgreSQL).
4. **Deploy Backend on Render**:
   - Root Directory: `backend`
   - Build Command: `pip install -r requirements.txt`
   - Start Command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - Private Environment Variables (enter in Render Dashboard -> Environment, NEVER in GitHub):
     - `GEMINI_API_KEY` = your private Gemini key
     - `GEMINI_MODEL` = `gemini-3.5-flash-lite` (or another currently available Gemini model)
     - `DATABASE_URL` = Neon PostgreSQL connection string
     - `CORS_ORIGINS` = `https://your-vercel-app.vercel.app`
5. **Deploy Frontend on Vercel**:
   - Root Directory: `frontend`
   - Framework Preset: `Vite`
   - Build Command: `npm run build` | Output Directory: `dist`
   - Environment Variable: `VITE_API_BASE_URL` = `https://your-render-backend.onrender.com`
6. **Post-Deploy Verification**:
   - Visit `https://your-render-backend.onrender.com/api/v1/health` (confirm `gemini_configured: true` without exposing key).
   - Open your Vercel URL, test New Design → Parse Brief → Calculate → Select → Rules → Layout → Verify → PDF Report.
