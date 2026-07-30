"""Texture analysis — Laplacian variance + edge density."""
from __future__ import annotations

from typing import Any
import cv2  # type: ignore
import numpy as np


def analyze(image_bgr: np.ndarray) -> dict[str, Any]:
    gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
    lap_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    edges = cv2.Canny(gray, 100, 200)
    edge_density = float(edges.mean() / 255.0)
    return {
        "sharpness_laplacian_var": lap_var,
        "edge_density": edge_density,
        "blurry": lap_var < 40.0,
    }
