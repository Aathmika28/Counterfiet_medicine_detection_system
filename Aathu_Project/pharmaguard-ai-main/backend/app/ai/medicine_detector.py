"""Medicine detection — YOLOv8 integration point.

Replace `detect` with your trained model. Expected return shape:
{ "boxes": [[x, y, w, h, confidence, label], ...], "count": int }

The stub returns a single full-frame box so downstream stages can run.
"""
from __future__ import annotations

from typing import Any
import numpy as np

from app.core.config import settings


_model = None


def _load_model():
    global _model
    if _model is not None or not settings.yolo_weights:
        return _model
    try:
        from ultralytics import YOLO  # type: ignore

        _model = YOLO(settings.yolo_weights)
    except Exception:  # noqa: BLE001
        _model = None
    return _model


def detect(image_bgr: np.ndarray) -> dict[str, Any]:
    h, w = image_bgr.shape[:2]
    model = _load_model()
    if model is None:
        # Fallback: single full-frame region so the pipeline can continue.
        return {
            "boxes": [[0, 0, w, h, 0.0, "unknown"]],
            "count": 1,
            "note": "Detector model not loaded — using full frame.",
        }
    results = model(image_bgr, verbose=False)
    boxes = []
    for r in results:
        for b in r.boxes:
            x1, y1, x2, y2 = b.xyxy[0].tolist()
            boxes.append([x1, y1, x2 - x1, y2 - y1, float(b.conf[0]), model.names[int(b.cls[0])]])
    return {"boxes": boxes, "count": len(boxes)}
