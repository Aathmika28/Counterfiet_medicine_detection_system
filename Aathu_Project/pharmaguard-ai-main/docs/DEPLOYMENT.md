# PharmaGuard AI — Deployment Guide

The frontend runs on Lovable Cloud / any static host. The Python FastAPI
backend must run somewhere reachable from the browsers that will use the app.

> **Why not `http://localhost:8000` from the Lovable preview?**
> When the app is served from `*.lovableproject.com`, "localhost" means the
> user's own machine, so browsers can't reach a FastAPI process on your PC.
> Pick one of the options below for anything beyond pure local development.

## Option A — Docker Compose on a VPS (recommended for teams)

Any provider works: DigitalOcean, Hetzner, Linode, AWS Lightsail.

```bash
git clone <your-repo>
cd backend
cp .env.example .env         # fill in DATABASE_URL, SUPABASE_JWT_SECRET, ALLOWED_ORIGINS
docker compose up --build -d
```

Add TLS by putting Caddy or Traefik in front (both auto-issue Let's Encrypt).
Point DNS `api.yourdomain.com` → server IP.

Then in the frontend `.env`:
```
VITE_API_BASE_URL=https://api.yourdomain.com
```

## Option B — Fly.io (free-tier friendly, global anycast)

```bash
cd backend
fly launch --no-deploy       # uses fly.toml already in repo
fly secrets set DATABASE_URL=… SUPABASE_JWT_SECRET=… ALLOWED_ORIGINS=…
fly deploy
```

Frontend `.env`:
```
VITE_API_BASE_URL=https://pharmaguard-backend.fly.dev
```

## Option C — Render

1. New → Web Service → connect repo → root dir `backend/`.
2. Runtime: Docker. Render auto-detects the `Dockerfile`.
3. Add env vars from `backend/.env.example`. `PORT` is provided by Render.
4. Deploy.

Frontend `.env`:
```
VITE_API_BASE_URL=https://pharmaguard-backend.onrender.com
```

## Option D — Railway

Same shape as Render: new project → deploy from repo → `backend/` service →
add env vars → deploy.

## After deploying — verify

```bash
curl https://your-backend-host/healthz
curl https://your-backend-host/api/status
```

Both should return JSON. If `/api/status` reports `detector_model_loaded: false`,
mount your trained weights (see `backend/models/README.md`) and redeploy.

## CORS

Set `ALLOWED_ORIGINS` on the backend to the exact HTTPS URL of every frontend
you want to serve, comma-separated. Example:

```
ALLOWED_ORIGINS=https://your-app.lovable.app,https://app.yourdomain.com,http://localhost:5173
```

Missing an origin here = browser blocks the request with a CORS error.
