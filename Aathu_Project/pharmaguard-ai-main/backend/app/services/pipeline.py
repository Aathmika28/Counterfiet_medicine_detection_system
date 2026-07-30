"""Verification pipeline orchestrator.

Each stage lives in its own module under app.ai. Any stage failure aborts the
pipeline with a clear reason — we never continue with incomplete data.
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import cv2  # type: ignore
import numpy as np
from sqlalchemy.orm import Session

from app.ai import (
    medicine_detector,
    medicine_classifier,
    ocr_engine,
    vlm_extractor,
    barcode_detector,
    packaging_verifier,
    texture_analyzer,
    logo_verifier,
    batch_verifier,
    risk_engine,
    explainable_ai,
)

log = logging.getLogger(__name__)


def _read_image(path: Path) -> np.ndarray:
    img = cv2.imread(str(path))
    if img is None:
        raise ValueError("Uploaded file could not be decoded as an image.")
    return img


def run_pipeline(image_path: Path, db: Session) -> dict[str, Any]:
    result: dict[str, Any] = {"pipeline_stage": "loading"}
    image = _read_image(image_path)

    result["pipeline_stage"] = "detection"
    result["detection_result"] = medicine_detector.detect(image)

    result["pipeline_stage"] = "classification"
    result["classification_result"] = medicine_classifier.classify(image)

    result["pipeline_stage"] = "ocr"
    vlm = vlm_extractor.extract(image)
    result["vlm_result"] = vlm
    result["ocr_text"] = ocr_engine.recognize(image) or vlm.get("ocr_text", "")

    result["pipeline_stage"] = "barcode"
    result["qr_result"] = barcode_detector.decode(image, db=db)

    result["pipeline_stage"] = "packaging"
    result["packaging_result"] = packaging_verifier.compare(image, db=db)

    result["pipeline_stage"] = "texture"
    result["texture_result"] = texture_analyzer.analyze(image)

    result["pipeline_stage"] = "logo"
    result["logo_result"] = logo_verifier.verify(image, db=db)

    result["pipeline_stage"] = "database"
    result["batch_result"] = batch_verifier.verify(vlm, db=db)

    result["pipeline_stage"] = "risk"
    risk = risk_engine.assess(result)
    result["risk_score"] = risk["score"]
    result["decision"] = risk["decision"]

    result["pipeline_stage"] = "explain"
    result["explanation"] = explainable_ai.explain(result)

    result["pipeline_stage"] = "done"
    return result
