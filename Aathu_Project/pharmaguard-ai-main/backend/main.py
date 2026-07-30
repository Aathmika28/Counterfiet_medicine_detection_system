"""PharmaGuard AI backend entry point.

Local dev:   uvicorn main:app --reload --port 8000
Docker:      docker compose up --build
Fly.io:      fly deploy
Render:      uses Procfile
"""
from __future__ import annotations

import logging
import traceback

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.config import settings
from app.core.logging import configure_logging
from app.api.routes import (
    health,
    verify,
    history,
    medicines,
    manufacturers,
    reports,
    evaluation,
)

log = logging.getLogger("pharmaguard")


def create_app() -> FastAPI:
    configure_logging()
    # Non-fatal preflight: log config problems on boot but never crash — the
    # server still starts and `/api/status` reports which subsystems are down.
    try:
        from scripts.preflight import run as _preflight

        _preflight()
    except Exception as e:  # noqa: BLE001
        log.warning("Preflight skipped: %s", e)

    app = FastAPI(
        title="PharmaGuard AI API",
        version="0.1.0",
        description="Counterfeit medicine verification backend.",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins_list or ["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["*"],
    )

    # ---- Structured error responses ----------------------------------------
    # The frontend keys off `error`, `stage`, and `detail` to render a
    # user-friendly message. Real HTTP status codes are preserved so that
    # monitoring (uptime, logs) still sees failures as failures.
    @app.exception_handler(StarletteHTTPException)
    async def http_exc_handler(_: Request, exc: StarletteHTTPException):
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": "http_error",
                "status": exc.status_code,
                "detail": str(exc.detail),
                "pipeline_stage": getattr(exc, "pipeline_stage", None),
            },
        )

    @app.exception_handler(RequestValidationError)
    async def validation_handler(_: Request, exc: RequestValidationError):
        return JSONResponse(
            status_code=422,
            content={"error": "validation_error", "status": 422, "detail": exc.errors()},
        )

    @app.exception_handler(Exception)
    async def unhandled_handler(request: Request, exc: Exception):
        log.exception("Unhandled error on %s %s", request.method, request.url.path)
        return JSONResponse(
            status_code=500,
            content={
                "error": "internal_error",
                "status": 500,
                "detail": str(exc) or exc.__class__.__name__,
                "pipeline_stage": getattr(exc, "pipeline_stage", None),
                "trace": traceback.format_exc().splitlines()[-6:],
            },
        )

    app.include_router(health.router)
    app.include_router(verify.router, prefix="/api")
    app.include_router(history.router, prefix="/api")
    app.include_router(medicines.router, prefix="/api")
    app.include_router(manufacturers.router, prefix="/api")
    app.include_router(reports.router, prefix="/api")
    app.include_router(evaluation.router, prefix="/api")
    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
