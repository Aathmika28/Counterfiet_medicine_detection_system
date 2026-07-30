"""OCR — PaddleOCR integration point.

Returns concatenated text. Real implementation should also return per-line
coordinates for the explainability panel.
"""
from __future__ import annotations

import numpy as np

_ocr = None


def _load():
    global _ocr
    if _ocr is not None:
        return _ocr
    try:
        from paddleocr import PaddleOCR  # type: ignore

        _ocr = PaddleOCR(use_angle_cls=True, lang="en", show_log=False)
    except Exception:
        _ocr = None
    return _ocr


def recognize(image_bgr: np.ndarray) -> str:
    engine = _load()
    if engine is None:
        return ""  # OCR unavailable — pipeline continues with empty text.
    try:
        raw = engine.ocr(image_bgr, cls=True)
        lines: list[str] = []
        for page in raw or []:
            for line in page or []:
                text = line[1][0] if line and line[1] else ""
                if text:
                    lines.append(text)
        return "\n".join(lines)
    except Exception:
        return ""
