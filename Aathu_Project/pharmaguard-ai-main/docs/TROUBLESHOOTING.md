# PharmaGuard AI — Troubleshooting

## "AI backend offline" banner in the Lovable cloud preview

This is expected. `VITE_API_BASE_URL=http://localhost:8000` only works when
the browser and the FastAPI process are on the same machine. To use the app
from the Lovable preview, either:

1. Run the frontend locally too (`npm run dev` at `http://localhost:5173`), or
2. Deploy the backend somewhere public and set
   `VITE_API_BASE_URL=https://your-hosted-url` (see `docs/DEPLOYMENT.md`).

While the backend is unreachable, **Demo Mode** activates: the pipeline still
runs and shows a clearly-labeled illustrative response, but no AI inference
is executed and no history record is created.

## Camera says "Permission denied" even after clicking Allow

The browser remembers a previous "Deny" per-origin. Fix:

- **Chrome / Edge:** click the camera icon on the left of the address bar →
  choose Allow → reload the page.
- **Firefox:** click the shield / camera icon → clear the block.
- **Safari:** Safari menu → Settings for This Website → set Camera to Allow.

Also verify the URL: `http://localhost` and `https://` origins are allowed,
`http://<lan-ip>` is not.

## CORS error in browser console

The backend rejected the origin. Set `ALLOWED_ORIGINS` in `backend/.env`
(comma-separated) to include the exact frontend URL and restart the backend.

## `/api/status` shows detector_model_loaded: false

You haven't provided trained weights yet. See `backend/models/README.md`
and set `YOLO_WEIGHTS` / `CLASSIFIER_WEIGHTS` in `backend/.env`. The
pipeline reports `weights_missing` at that stage instead of guessing.

## `psycopg` errors on `pip install`

Install PostgreSQL client libs first:
- Ubuntu/Debian: `sudo apt install libpq-dev`
- macOS: `brew install libpq`
- Windows: use the wheel — `pip install psycopg[binary]`.

## PaddleOCR install fails on Apple Silicon

Comment `paddleocr` / `paddlepaddle` out of `requirements.txt` for local
dev on M1/M2 Macs; use CPU wheels on x86 Linux for now, or run the backend
in Docker (the image ships x86 wheels).

## "Unauthorized" from backend

The FastAPI middleware couldn't verify the JWT. Check
`SUPABASE_JWT_SECRET` in `backend/.env` matches the value in your
Supabase project → Settings → API → JWT Secret.
