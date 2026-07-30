# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Repository layout

This repo contains **two independent, unrelated implementations** of the same idea. Check which one a task refers to before editing — they don't share code, dependencies, or a database.

- **`Aathu_Project/pharmaguard-ai-main/`** — the real, actively developed app: "PharmaGuard AI". React + TanStack Start frontend, FastAPI backend with an 11-stage AI pipeline, Supabase (Postgres + Auth). This is almost certainly what "the app" refers to unless the user says otherwise.
- **`aathu_prj/`** — an older single-file prototype (FastAPI `main.py` serving a static `index.html`, MongoDB, simulated Grad-CAM). Has its own `venv/` and `requirements.txt`. Kept for reference; `run_project.bat` at the repo root launches this one specifically (it checks for/starts MongoDB, then runs `uvicorn main:app` from inside `aathu_prj/`).
- `implementation_plan.md`, `walkthrough.md` at the repo root document a past upgrade pass on `aathu_prj` — historical notes, not current instructions.

Everything below the "PharmaGuard AI" heading refers to `Aathu_Project/pharmaguard-ai-main/`, the primary project.

---

## PharmaGuard AI (`Aathu_Project/pharmaguard-ai-main/`)

React + TanStack Start frontend talks to a Python FastAPI backend over REST; Supabase provides Postgres + Auth. The backend runs an AI pipeline (YOLOv8 → MobileNetV2 → PaddleOCR → QR → packaging/texture → risk → explainable AI → PDF report).

This project is connected to **Lovable** — avoid force-pushing, rebasing, or amending/squashing already-pushed commits on the synced branch (see `AGENTS.md`); it rewrites history on Lovable's side.

### Commands

Frontend (run from `Aathu_Project/pharmaguard-ai-main/`):
```bash
npm install
npm run dev        # vite dev server on http://localhost:5173
npm run build
npm run lint
npm run format      # prettier --write .
```

Backend (run from `Aathu_Project/pharmaguard-ai-main/backend/`):
```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                 # fill in DATABASE_URL + SUPABASE_JWT_SECRET
python scripts/preflight.py          # validates DB/JWT/storage/weights config, prints fixes
uvicorn main:app --reload --port 8000
```

Backend tests:
```bash
pytest                                # from backend/, runs backend/tests/
pytest tests/test_health.py -v        # single file
```

Always open the frontend at **`http://localhost:5173`** — not `127.0.0.1` or a LAN IP — browsers only grant camera access on `http://localhost` or `https://`.

### Architecture

**Backend pipeline (`backend/app/services/pipeline.py`)** — `run_pipeline()` calls each AI stage in a fixed sequence (detection → classification → ocr → barcode → packaging → texture → logo → risk → explain), writing `result["pipeline_stage"]` before each step. Any stage exception aborts the whole request — the pipeline **never continues with incomplete data or fabricates a result**. The failing stage name is returned to the client as `pipeline_stage` in the error JSON so the frontend can show exactly which step failed.

**AI modules (`backend/app/ai/*.py`)** — one file per capability (`medicine_detector`, `medicine_classifier`, `ocr_engine`, `barcode_detector`, `packaging_verifier`, `texture_analyzer`, `logo_verifier`, `risk_engine`, `explainable_ai`, `report_generator`). Each exposes a single function (e.g. `detect(image_bgr)`) with a documented dict return shape — this is the integration point for swapping in trained model weights. Missing weights degrade a stage to a structured `weights_missing` error rather than crashing or faking output. Don't change the pipeline glue or route code just to plug in a model — change the module body.

**Auth** — Supabase issues the JWT; the frontend attaches it via `authHeader()` in `src/lib/api.ts` on every request. The backend verifies it in `app/core/security.py` and resolves user/role via `app/api/deps.py` (`get_current_user`, `require_roles(*roles)` / `require_admin`). Roles live in a separate `user_roles` table (not on the user), matching Supabase's `has_role()` security-definer function used by RLS policies (`supabase/migrations/`). When adding a role-gated route, use `Depends(require_roles(...))`, don't reimplement role checks inline.

**Database** — `backend/app/db/models.py` SQLAlchemy models mirror the Supabase Postgres schema exactly (table names and columns must match the `supabase/migrations/*.sql` files). The backend connects with the service role via `DATABASE_URL`, so Postgres RLS doesn't gate it — access control is enforced entirely in FastAPI dependencies, not the DB layer, for backend requests. The frontend, when it queries Supabase directly (not through the backend), *is* subject to RLS.

**Config (`backend/app/core/config.py`)** — all settings are env-driven via `pydantic-settings` (`Settings`), loaded from `backend/.env`. Never hardcode a secret, URL, or path that belongs in `.env.example`. `scripts/preflight.py` is the source of truth for what a valid config looks like.

**Frontend routing** — TanStack Start file-based routes under `src/routes/`; authenticated pages live under `src/routes/_authenticated/` (gated by `route.tsx`). `src/routeTree.gen.ts` is generated — don't hand-edit it, it's regenerated by the TanStack router plugin on dev/build.

**Frontend API client (`src/lib/api.ts`)** — `apiFetch<T>()` is the only path that should call the backend; it attaches the Supabase auth header, distinguishes network failures (`ApiError.status === 0`, backend unreachable) from real HTTP errors, and surfaces `pipeline_stage` from failed pipeline responses. `isBackendUnreachable()` gates **Demo Mode** (`src/lib/demo-pipeline.ts`): a client-side simulation of the pipeline that only activates when the backend can't be reached, always stamps results `{ demo: true }`, and is never persisted to `verification_history`. Don't let demo-mode code paths write real data or silently substitute for a real backend response.

**Vite config caveat** — `vite.config.ts` wraps `@lovable.dev/vite-tanstack-config`, which already bundles `tanstackStart`, `viteReact`, `tailwindcss`, `tsConfigPaths`, `nitro`, and env injection. Do not add these plugins again in `vite.config.ts` — duplicate plugins break the build (see the comment at the top of that file).

### Environment variables

Every URL/secret/endpoint is env-driven, never hardcoded:
- Frontend: `.env` (from `.env.example`) — `VITE_API_BASE_URL`, Supabase keys.
- Backend: `backend/.env` (from `backend/.env.example`) — `DATABASE_URL`, `SUPABASE_URL`, `SUPABASE_JWT_SECRET`, `STORAGE_DIR`, `ALLOWED_ORIGINS`, `YOLO_WEIGHTS`, `CLASSIFIER_WEIGHTS`.

Missing config must fail loud and specific, not silently: the frontend Supabase client throws a named "Missing Supabase environment variable(s): …" error; the backend health poll shows "AI backend offline" instead of crashing when unreachable; `preflight.py` and startup logging validate DB/JWT/storage/weights and print the fix for each failure.

Further reading: `docs/LOCAL_SETUP.md`, `docs/DEPLOYMENT.md` (Docker/Fly/Render/Railway/VPS), `docs/TROUBLESHOOTING.md`.
