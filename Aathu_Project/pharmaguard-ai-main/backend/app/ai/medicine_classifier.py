"""Medicine classification — MobileNetV2 integration point.

Return shape: { "label": str, "confidence": float, "topk": [(label, prob), ...] }
"""
from __future__ import annotations

from typing import Any
import numpy as np

from app.core.config import settings


_model = None


def _load_model():
    global _model
    if _model is not None or not settings.classifier_weights:
        return _model
    try:
        import torch  # type: ignore
        from torchvision.models import mobilenet_v2  # type: ignore

        state = torch.load(settings.classifier_weights, map_location="cpu")
        m = mobilenet_v2(weights=None)
        m.load_state_dict(state, strict=False)
        m.eval()
        _model = m
    except Exception:
        _model = None
    return _model


def classify(image_bgr: np.ndarray) -> dict[str, Any]:
    model = _load_model()
    if model is None:
        return {
            "label": "unknown",
            "confidence": 0.0,
            "topk": [],
            "note": "Classifier model not loaded.",
        }
    # A real implementation would preprocess + softmax + map to labels.
    return {"label": "unknown", "confidence": 0.0, "topk": []}
