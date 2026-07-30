## Architecture recommendation

After weighing all four options against your criteria, the recommended architecture is a **hybrid**:

1. **Primary (production): Hosted FastAPI backend** — Dockerized, deployable to Render / Fly.io / Railway / any VPS. This is the only option that gives you real AI results reachable from the Lovable cloud preview, from published `*.lovable.app` links, from mobile browsers, and from other machines.
2. **Development: Local `uvicorn` + `npm run dev`** on your laptop for AI model iteration, debugging with breakpoints, and offline work.
3. **Fallback: Demo Mode** — activates automatically only when the backend health probe fails. Clearly labeled, never written to `verification_history`, never presented as a real prediction.

**Not recommended as primary**: pure local (breaks cloud preview + sharing), tunnel (ngrok/Cloudflare TryCloudflare URLs rotate, rate-limited, adds a hop, weak for a medical-domain app — fine as a temporary demo aid, not production).

Why hybrid wins on your criteria: production-ready ✓, local dev unchanged ✓, AI-model compatible (Docker image ships PyTorch/OpenCV/PaddleOCR wheels) ✓, HTTPS + CORS lockdown ✓, horizontally scalable ✓, moderate deploy complexity (one Dockerfile covers all hosts) ✓, low cost (Fly/Render free tiers cover dev, ~$5–20/mo prod) ✓, always demonstrable via Demo Mode ✓.

## What I will build in this pass

### 1. Backend deploy assets (`backend/`)
- `Dockerfile` — python:3.11-slim, system deps for OpenCV/PaddleOCR/zbar, non-root user, uvicorn workers, healthcheck.
- `docker-compose.yml` — backend + optional local Postgres, mounted `./models` volume for weight files.
- `Procfile` — for Render/Railway one-click.
- `fly.toml` — for Fly.io deploy.
- `.dockerignore`.
- `requirements.txt` audit — pin versions, add missing `python-multipart`, `reportlab`, `pyzbar`, `paddleocr`, `ultralytics`, `opencv-python-headless`.
- `README.md` — three deploy recipes (Render, Fly, VPS) + local dev + model-weights placement (`backend/models/{yolov8_medicines.pt,mobilenet_classifier.pth}` with paths documented).
- CORS: read allowed origins from `CORS_ORIGINS` env (comma-separated), default to `*` in dev, locked in prod.
- Structured error handler returning `{error, fallback, stage, detail}` with real HTTP status codes (not the 200-with-fallback trick — that hides real failures from monitoring).

### 2. Frontend backend-connectivity layer
- `src/lib/api.ts`: keep `VITE_API_BASE_URL`, add `VITE_ENABLE_DEMO_MODE` (default `true`). On `ApiError(status=0)`, fall back to demo pipeline instead of throwing.
- `src/lib/demo-pipeline.ts`: canned staged responses with realistic timing, marked `demo: true` in every payload; UI shows a persistent yellow "Demo Mode — results are illustrative, not real AI predictions" banner; history writes are skipped when `demo: true`.
- `useBackendStatus`: expand to expose `{status, latencyMs, lastChecked}`; poll `/healthz` every 15 s; on transition offline→online, auto-invalidate demo mode and toast "Live AI backend reconnected".

### 3. Camera improvements (`src/routes/_authenticated/verify.tsx`)
- Enumerate devices via `navigator.mediaDevices.enumerateDevices()`.
- Flip button (front/rear) using `facingMode` toggle + `deviceId` on desktop with multiple cams.
- Release tracks on unmount and on route change (already partially done — audit).
- Higher-quality capture: request `{ width: {ideal: 1920}, height: {ideal: 1080} }`; capture at native resolution to a JPEG blob at 0.92 quality.
- Permission-state pre-check with Safari fallback.
- Support matrix note in the UI: HTTPS or `http://localhost` required.

### 4. Status panel
- New `src/components/system-status.tsx` shown in dashboard header dropdown: Backend, Model loaded, OCR ready, QR ready, DB, Storage, API latency. All values pulled from `/healthz` + `/api/status` (new backend endpoint returning real booleans — no fabrication; if a subsystem isn't wired yet it reports `unknown`).

### 5. `.env.example` (root + backend)
- Root: `VITE_API_BASE_URL`, `VITE_ENABLE_DEMO_MODE`, Supabase vars.
- Backend: `DATABASE_URL`, `SUPABASE_JWT_SECRET`, `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `CORS_ORIGINS`, `MODEL_DIR`, `LOG_LEVEL`.

### 6. Docs
- `docs/DEPLOYMENT.md` — Render + Fly + Docker VPS step-by-step with exact `VITE_API_BASE_URL` wiring.
- `docs/LOCAL_SETUP.md` — VS Code walkthrough.
- `docs/TROUBLESHOOTING.md` — CORS, camera permission, `localhost` from cloud preview, model weights missing.
- `backend/README.md` — API reference table (path, method, auth, request, response).

### Out of scope for this pass (call out to user, don't silently skip)
- Training real YOLOv8 / MobileNetV2 / PaddleOCR weights — the pipeline **runs** with the trained weights you drop into `backend/models/`; if weights are absent, each stage returns a structured `weights_missing` error rather than fake numbers. I will not fabricate model outputs.
- Plotly evaluation dashboard populated from real metrics — the panel will render, but shows "Evaluation results are currently unavailable" until you run `backend/scripts/evaluate.py` (script scaffold included, requires labeled dataset you provide).
- Payment/rate-limiting infra beyond FastAPI-limiter middleware stub.

## After you approve

I'll implement in this order so each step is verifiable:
1. Backend Docker + requirements + CORS + `/api/status` + structured errors.
2. Frontend api.ts + demo-pipeline + status panel.
3. Camera flip + higher-res capture + cleanup.
4. `.env.example` files + docs.

Then I'll build and report which checklist items are green vs still need your input (model weights, hosting provider choice, DNS).
