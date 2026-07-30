# PharmaGuard AI

Counterfeit-medicine verification platform. React + TanStack Start frontend
talks to a Python FastAPI backend that runs the AI pipeline
(YOLOv8 → MobileNetV2 → PaddleOCR → QR → packaging/texture → risk →
explainable AI → PDF report). Supabase provides auth + Postgres.

The project is fully portable: `git clone` (or download ZIP) → configure
`.env` → `npm install` + `pip install -r requirements.txt` → run. No hidden
Lovable-only runtime services are required.

---

## Quick start (local)

Prereqs: **Node.js 20+**, **Python 3.11+**, and (optionally) **Docker**.

### 1. Frontend

```bash
git clone <your-repo> pharmaguard && cd pharmaguard
cp .env.example .env            # fill in Supabase + VITE_API_BASE_URL
npm install
npm run dev                     # http://localhost:5173
```

### 2. Backend (in a second terminal)

```bash
cd backend
python -m venv .venv
source .venv/bin/activate       # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env            # fill in DATABASE_URL + SUPABASE_JWT_SECRET
python scripts/preflight.py     # optional — validate config, prints fixes
uvicorn main:app --reload --port 8000
```

Open **http://localhost:5173** (NOT `127.0.0.1`, NOT a LAN IP — browsers only
grant camera access on `http://localhost` or `https://`). The header shows a
green "AI backend online" badge when the FastAPI process is reachable.

Full step-by-step: [`docs/LOCAL_SETUP.md`](docs/LOCAL_SETUP.md).
Deployment (Docker / Fly / Render / Railway / VPS): [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md).
Common problems: [`docs/TROUBLESHOOTING.md`](docs/TROUBLESHOOTING.md).

---

## Architecture

```
┌────────────────────┐        ┌────────────────────┐        ┌──────────────┐
│  React + TanStack  │  REST  │  FastAPI backend   │        │  Supabase    │
│  Start (frontend)  │◀──────▶│  (AI pipeline)     │◀──────▶│  Postgres +  │
│  Vite dev @ :5173  │  JWT   │  uvicorn @ :8000   │        │  Auth        │
└─────────┬──────────┘        └──────────┬─────────┘        └──────────────┘
          │                              │
          └── Supabase JS (auth + RLS) ──┘
```

- **Frontend** — React 19, TanStack Start v1, Tailwind v4, shadcn/ui. Talks
  to the backend via `VITE_API_BASE_URL`. Auth is Supabase; JWTs are
  forwarded on every request.
- **Backend** — FastAPI + SQLAlchemy 2. Every AI stage is a swappable module
  under `backend/app/ai/`. Missing model weights produce a structured
  `weights_missing` error — the pipeline never fabricates results.
- **Database** — Supabase Postgres with RLS. Roles live in a separate
  `user_roles` table and are checked via the `has_role()` security-definer
  function.

## Environment variables

Every URL, secret, and endpoint is env-driven. See [`.env.example`](.env.example)
(frontend) and [`backend/.env.example`](backend/.env.example) (backend).

Missing variables never crash the app silently:

- Frontend: `src/integrations/supabase/client.ts` throws a clear
  "Missing Supabase environment variable(s): …" error naming exactly what to
  set. The backend health poll surfaces "AI backend offline" instead of
  crashing when `VITE_API_BASE_URL` is unreachable.
- Backend: `python scripts/preflight.py` validates DB, JWT secret, storage
  dir, and model weights, and prints a fix for every failure. Startup logs
  the same summary. Missing weights degrade to a `weights_missing` stage
  error, not a crash.

## Deployment files included

| File                          | Purpose                                     |
| ----------------------------- | ------------------------------------------- |
| `backend/Dockerfile`          | Reproducible backend image                  |
| `backend/docker-compose.yml`  | One-command local backend + optional Postgres |
| `backend/Procfile`            | Render / Railway / Heroku-style hosts       |
| `backend/fly.toml`            | Fly.io deploy config                        |
| `backend/requirements.txt`    | Pinned Python deps                          |
| `package.json` / `bun.lock`   | Pinned JS deps                              |

## Repository layout

```
.
├── src/                       # React + TanStack Start frontend
├── backend/                   # FastAPI + AI pipeline
│   ├── app/                   # routes, services, ai modules, db
│   ├── models/                # drop trained weights here (see README)
│   ├── scripts/preflight.py   # config validator
│   └── Dockerfile, fly.toml, docker-compose.yml, Procfile
├── docs/                      # LOCAL_SETUP, DEPLOYMENT, TROUBLESHOOTING
├── supabase/                  # migrations + config
└── .env.example               # frontend env template
```

## License

Copy your license text here.
