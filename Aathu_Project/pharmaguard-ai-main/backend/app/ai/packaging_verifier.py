"""Packaging similarity vs registered reference images.

Real implementation: extract embeddings (MobileNet/CLIP), compute cosine
similarity against `reference_images` for the candidate medicine.

Stub: histogram similarity against the first reference image only, if any.
"""
from __future__ import annotations

from typing import Any
from pathlib import Path
import cv2  # type: ignore
import numpy as np
from sqlalchemy.orm import Session

from app.db.models import ReferenceImage


def _hist(img: np.ndarray) -> np.ndarray:
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    h = cv2.calcHist([hsv], [0, 1], None, [32, 32], [0, 180, 0, 256])
    cv2.normalize(h, h)
    return h.flatten()


def compare(image_bgr: np.ndarray, db: Session) -> dict[str, Any]:
    ref = db.query(ReferenceImage).first()
    if ref is None:
        return {"available": False, "note": "No reference images registered."}
    ref_path = Path(ref.storage_path)
    if not ref_path.exists():
        return {"available": False, "note": "Reference file missing on disk."}
    ref_img = cv2.imread(str(ref_path))
    if ref_img is None:
        return {"available": False, "note": "Reference file unreadable."}

    a, b = _hist(image_bgr), _hist(ref_img)
    denom = (np.linalg.norm(a) * np.linalg.norm(b)) or 1.0
    cosine = float(np.dot(a, b) / denom)
    euclid = float(np.linalg.norm(a - b))
    return {
        "available": True,
        "cosine_similarity": cosine,
        "euclidean_distance": euclid,
        "reference_id": str(ref.id),
    }
