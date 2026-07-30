"""QR / barcode detection with pyzbar; DB lookup against qr_records."""
from __future__ import annotations

from typing import Any
import numpy as np
from sqlalchemy.orm import Session

from app.db.models import QRRecord


def decode(image_bgr: np.ndarray, db: Session) -> dict[str, Any]:
    codes: list[str] = []
    try:
        from pyzbar.pyzbar import decode as zbar_decode  # type: ignore

        for r in zbar_decode(image_bgr):
            try:
                codes.append(r.data.decode("utf-8", errors="ignore"))
            except Exception:
                continue
    except Exception:
        return {"codes": [], "matched": False, "note": "pyzbar unavailable"}

    if not codes:
        return {"codes": [], "matched": False}

    matches = (
        db.query(QRRecord.code, QRRecord.active)
        .filter(QRRecord.code.in_(codes))
        .all()
    )
    matched_codes = {code for code, active in matches if active}
    return {
        "codes": codes,
        "matched": bool(matched_codes),
        "matched_codes": list(matched_codes),
    }
