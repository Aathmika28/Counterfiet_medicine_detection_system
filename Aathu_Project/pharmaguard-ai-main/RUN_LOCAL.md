# PharmaGuard — Run Locally (Quickstart)

This project is configured for **local development**: the React frontend
talks to the FastAPI backend at `http://localhost:8000`. The Lovable cloud
preview cannot reach `localhost` on your machine — that's expected.

## 1. Backend (FastAPI)

```bash
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # edit DATABASE_URL + SUPABASE_JWT_SECRET
uvicorn main:app --reload --port 8000
```

Sanity check:
```bash
curl http://localhost:8000/healthz
```

The backend fails fast with a clear message if the database is unreachable
or if `SUPABASE_JWT_SECRET` is missing. Model weights are optional — see
`backend/models/README.md`; missing weights degrade stages gracefully
without fabricating results.

## 2. Frontend (React + Vite)

```bash
cp .env.example .env             # keep VITE_API_BASE_URL=http://localhost:8000
npm install
npm run dev
```

Open **http://localhost:5173** — NOT `127.0.0.1`, NOT a LAN IP. Browsers
only grant camera access on `https://` or `http://localhost`.

## 3. Camera

- Click **Use camera** on the Verify page.
- Allow permission when prompted.
- If more than one camera is available, pick one from the dropdown or use
  the flip button to swap front / rear.
- If permission was denied, click the camera icon in your browser's URL
  bar, allow access, and reload.

## 4. Pipeline verified end-to-end

Upload → Detection → Classification → OCR → QR → Packaging → Texture →
Database → Risk → Explanation → PDF. Each stage shows live progress and
stops at the first failure with a clear reason.

## 5. CORS

`backend/.env` ships with `ALLOWED_ORIGINS=http://localhost:5173,http://localhost:8080`.
If you run Vite on a different port, add it there and restart uvicorn.

## Troubleshooting
See `docs/TROUBLESHOOTING.md`.
