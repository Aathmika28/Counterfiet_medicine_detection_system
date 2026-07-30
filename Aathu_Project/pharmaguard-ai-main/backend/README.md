# PharmaGuard AI — Backend (FastAPI)

Python REST backend for the PharmaGuard AI counterfeit-medicine verification pipeline.
Runs as an independent service; the React frontend calls it over REST.

## Stack

- FastAPI + Uvicorn
- SQLAlchemy 2 + psycopg (PostgreSQL / Supabase)
- PyJWT (validates Supabase user tokens)
- OpenCV, PaddleOCR, Ultralytics YOLOv8, PyTorch/TorchVision (MobileNetV2)
- ReportLab (PDF), Plotly (evaluation charts)

Every AI capability lives in its own module under `app/ai/`. Each module is a
clear integration point — swap in your trained weights without touching the
frontend or the pipeline glue code.

## Folder layout

```
backend/
├── main.py                     # `uvicorn main:app --reload`
├── requirements.txt
├── .env.example
├── Dockerfile
├── app/
│   ├── core/
│   │   ├── config.py           # settings via pydantic-settings
│   │   ├── security.py         # Supabase JWT verification
│   │   └── logging.py
│   ├── db/
│   │   ├── session.py          # SQLAlchemy engine + session
│   │   └── models.py           # ORM models (mirror of Supabase schema)
│   ├── schemas/                # Pydantic request/response models
│   ├── api/
│   │   ├── deps.py             # auth + role dependencies
│   │   └── routes/
│   │       ├── health.py
│   │       ├── verify.py       # POST /api/verify  (main pipeline)
│   │       ├── history.py
│   │       ├── medicines.py
│   │       ├── manufacturers.py
│   │       ├── reports.py
│   │       └── evaluation.py   # admin evaluation dashboard data
│   ├── services/
│   │   └── pipeline.py         # orchestrates every AI stage
│   └── ai/
│       ├── medicine_detector.py    # YOLOv8 integration point
│       ├── medicine_classifier.py  # MobileNetV2 integration point
│       ├── ocr_engine.py           # PaddleOCR integration point
│       ├── vlm_extractor.py        # Ollama vision-LLM: reads name/batch/dates + visual red flags
│       ├── barcode_detector.py     # OpenCV / pyzbar
│       ├── packaging_verifier.py   # embedding cosine similarity
│       ├── texture_analyzer.py     # OpenCV texture features
│       ├── logo_verifier.py
│       ├── batch_verifier.py       # cross-checks vlm_extractor's fields against batches/medicines
│       ├── risk_engine.py
│       ├── explainable_ai.py
│       └── report_generator.py     # ReportLab PDF
└── tests/
```

## Quick start

```bash
cd backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                 # fill in DATABASE_URL and SUPABASE_JWT_SECRET
uvicorn main:app --reload --port 8000
```

Frontend then talks to `http://localhost:8000` (set `VITE_API_BASE_URL`).

## Environment variables

| Name | Purpose |
| ---- | ------- |
| `DATABASE_URL` | PostgreSQL DSN (Supabase connection string, `postgresql+psycopg://…`) |
| `SUPABASE_URL` | Supabase project URL |
| `SUPABASE_JWT_SECRET` | Supabase JWT signing secret — used to verify frontend tokens |
| `STORAGE_DIR` | Local folder for uploaded images and generated PDFs (default `./storage`) |
| `ALLOWED_ORIGINS` | Comma-separated CORS origins (default `http://localhost:5173,http://localhost:8080`) |
| `YOLO_WEIGHTS` | Optional path to `.pt` file for medicine detector |
| `CLASSIFIER_WEIGHTS` | Optional path to `.pth` for classifier |
| `OLLAMA_HOST` | Local Ollama server, default `http://localhost:11434` |
| `OLLAMA_VISION_MODEL` | Vision-capable model to run (`ollama pull <name>` first), default `llama3.2-vision` |

## Bringing your own models

Each `app/ai/*.py` module exposes one function (e.g. `detect(image_bgr)` or
`recognize(image_bgr)`). Replace the stub body with your inference code; return
the documented dict shape. No other file needs to change.

## Running the pipeline manually

```bash
curl -X POST http://localhost:8000/api/verify \
  -H "Authorization: Bearer <user_jwt>" \
  -F "image=@tests/fixtures/sample.jpg"
```

## Docker

```bash
docker compose up --build           # uses backend/docker-compose.yml
# or
docker build -t pharmaguard-api .
docker run --env-file .env -p 8000:8000 pharmaguard-api
```

## Hosted deployments

See `../docs/DEPLOYMENT.md` for Fly.io, Render, Railway, and VPS recipes.

## API reference

| Method | Path | Auth | Description |
| ------ | ---- | ---- | ----------- |
| GET | `/healthz` | none | Liveness probe. Returns `{status, uptime_seconds, version}`. |
| GET | `/api/status` | none | Real subsystem readiness (detector, classifier, OCR, QR, DB, storage). Never fabricates. |
| POST | `/api/verify` | Bearer | Runs the 11-stage pipeline on an uploaded `image`. Multipart form. |
| GET | `/api/history` | Bearer | Current user's verification history. |
| GET | `/api/medicines` | Bearer | Medicine catalog CRUD (role-gated). |
| GET | `/api/manufacturers` | Bearer | Manufacturer directory (role-gated). |
| GET | `/api/reports/{id}` | Bearer | Download a generated PDF report. |
| GET | `/api/evaluation` | Admin | Latest evaluation metrics for the admin dashboard. |

Errors are structured JSON:
```json
{ "error": "internal_error", "status": 500, "detail": "…", "pipeline_stage": "ocr" }
```
The frontend uses `pipeline_stage` to mark exactly which step failed in the UI.

