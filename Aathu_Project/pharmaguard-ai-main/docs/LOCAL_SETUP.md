# PharmaGuard AI — Local Setup

## Prerequisites

- Node.js 20+ and `npm` (or `bun`)
- Python 3.11+
- (Optional) Docker Desktop if you want to run the backend via `docker compose`

## 1. Frontend

```bash
git clone <your-repo>
cd <repo>
cp .env.example .env
# Edit .env — Supabase vars are pre-filled if you're using Lovable Cloud.
# Keep VITE_API_BASE_URL=http://localhost:8000 for local dev.
npm install
npm run dev
```

Open http://localhost:5173 (Vite prints the exact port).

> **Camera note:** browsers only allow camera access over `https://` OR
> `http://localhost`. Use `http://localhost:5173` — NOT `127.0.0.1`, NOT
> your LAN IP, or the browser will silently block `getUserMedia`.

## 2. Backend

### Option A — venv (fastest for AI model iteration)

```bash
cd backend
python -m venv .venv
source .venv/bin/activate         # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
# Edit backend/.env — set DATABASE_URL + SUPABASE_JWT_SECRET at minimum.
uvicorn main:app --reload --port 8000
```

Verify:
```bash
curl http://localhost:8000/healthz
```

### Option B — Docker Compose

```bash
cd backend
cp .env.example .env
docker compose up --build
```

## 3. Model weights (optional but required for real inference)

Place your trained files in `backend/models/`:

```
backend/models/
├── yolov8_medicines.pt          # YOLOv8 detector
└── mobilenet_classifier.pth     # MobileNetV2 classifier
```

Update `YOLO_WEIGHTS` and `CLASSIFIER_WEIGHTS` in `backend/.env` to match.

Without weights, each corresponding pipeline stage returns a structured
`weights_missing` error — the frontend never fabricates fake predictions.

## 4. Verify everything works

```bash
# Frontend → open http://localhost:5173
# Sign in → Verify → header shows "AI backend online"
# Upload a test image → 11-stage pipeline runs end-to-end
```

Common issues → see `docs/TROUBLESHOOTING.md`.
