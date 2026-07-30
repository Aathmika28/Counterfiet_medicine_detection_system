"""Logo verification — integration point for template matching or embedding.

Stub always returns unknown; replace with your comparator.
"""
from __future__ import annotations

from typing import Any
import numpy as np
from sqlalchemy.orm import Session


def verify(image_bgr: np.ndarray, db: Session) -> dict[str, Any]:  # noqa: ARG001
    return {"matched": None, "note": "Logo verifier not integrated."}
