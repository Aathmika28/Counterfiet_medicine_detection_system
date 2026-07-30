from __future__ import annotations

import time
from pathlib import Path
from fastapi import APIRouter

from app.core.config import settings

router = APIRouter(tags=["health"])

_STARTED_AT = time.time()


@router.get("/")
def root():
    return {"service": "pharmaguard-ai", "status": "ok", "version": "0.1.0"}


@router.get("/healthz")
def healthz():
    """Liveness + basic readiness. Never touches heavy resources."""
    return {
        "status": "ok",
        "uptime_seconds": round(time.time() - _STARTED_AT, 1),
        "version": "0.1.0",
    }


@router.get("/api/status")
def system_status():
    """Real subsystem status. Reports `unknown` for anything not yet wired
    to a trained model, never fabricates green checks."""

    def _weight_present(path_str: str) -> bool:
        if not path_str:
            return False
        return Path(path_str).exists()

    yolo_ok = _weight_present(settings.yolo_weights)
    clf_ok = _weight_present(settings.classifier_weights)

    # OCR / QR readiness — check that the libraries import.
    try:
        import pyzbar.pyzbar  # noqa: F401
        qr_ok: bool | None = True
    except Exception:
        qr_ok = False
    try:
        import cv2  # noqa: F401
        cv_ok: bool | None = True
    except Exception:
        cv_ok = False
    try:
        import paddleocr  # noqa: F401
        ocr_ok: bool | None = True
    except Exception:
        ocr_ok = None  # library not installed yet — report unknown, not false

    # DB reachability — cheap SELECT 1.
    db_ok: bool | None
    try:
        from app.db.session import ping_db  # optional helper
        db_ok = ping_db()
    except Exception:
        db_ok = None

    return {
        "backend": True,
        "detector_model_loaded": yolo_ok,
        "classifier_model_loaded": clf_ok,
        "ocr_ready": ocr_ok,
        "qr_ready": qr_ok,
        "opencv_ready": cv_ok,
        "database": db_ok,
        "storage": settings.storage_dir.exists(),
        "uptime_seconds": round(time.time() - _STARTED_AT, 1),
    }
