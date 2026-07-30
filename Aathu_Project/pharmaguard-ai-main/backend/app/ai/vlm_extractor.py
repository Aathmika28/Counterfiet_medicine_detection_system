"""Vision-language extraction via a local Ollama model.

Ollama serves vision-capable LLMs (llama3.2-vision, qwen2.5vl, llava,
minicpm-v, moondream) — not classic CNN classifiers like MobileNetV2. This
module uses one of those models to read the packaging photo and pull out the
same fields a pharmacist would look for, plus anything that looks visually
off (blurry print, misspellings, inconsistent fonts, missing hologram).

The model's output is NEVER treated as the final genuine/counterfeit verdict
— that stays with `batch_verifier` + `risk_engine`, which check extracted
fields against the registered medicine/batch database. This stage only reads
the image; it doesn't judge it.

Ollama must be running locally with the configured model pulled, e.g.:
    ollama pull llama3.2-vision
"""
from __future__ import annotations

import base64
import json
import logging
from typing import Any

import cv2  # type: ignore
import httpx
import numpy as np

from app.core.config import settings

log = logging.getLogger(__name__)

_SYSTEM_PROMPT = (
    "You are reading a photograph of medicine packaging (box, blister strip, "
    "or label) for a counterfeit-detection tool. Extract exactly what is "
    "printed — never guess or invent a value you cannot read. Respond with "
    "ONLY a JSON object matching this shape, no prose:\n"
    "{\n"
    '  "is_medicine_package": true|false,\n'
    '  "medicine_name": string|null,\n'
    '  "manufacturer": string|null,\n'
    '  "batch_number": string|null,\n'
    '  "mfg_date": string|null,   // as printed, any format\n'
    '  "expiry_date": string|null,\n'
    '  "mrp": string|null,\n'
    '  "ocr_text": string,        // every line of visible text, newline separated\n'
    '  "red_flags": [string]      // visual quality/consistency issues you notice, e.g.\n'
    "                              // \"blurry batch number\", \"misspelled manufacturer name\",\n"
    "                              // \"inconsistent font between name and batch\", \"no visible hologram\"\n"
    "}\n"
    "If a field is not visible or not present, use null (or [] for red_flags). "
    "If the image does not show medicine packaging at all, set "
    '"is_medicine_package": false and leave the other fields null.'
)


def _encode_jpeg(image_bgr: np.ndarray) -> str:
    ok, buf = cv2.imencode(".jpg", image_bgr, [cv2.IMWRITE_JPEG_QUALITY, 90])
    if not ok:
        raise ValueError("Could not encode image for the vision model.")
    return base64.b64encode(buf.tobytes()).decode("ascii")


def _unavailable(note: str) -> dict[str, Any]:
    return {"available": False, "note": note}


def extract(image_bgr: np.ndarray) -> dict[str, Any]:
    """Call the local Ollama vision model. Never raises — degrades to
    `{"available": False, ...}` so the pipeline can continue, matching every
    other AI stage in this project."""
    try:
        image_b64 = _encode_jpeg(image_bgr)
    except Exception as e:  # noqa: BLE001
        return _unavailable(f"Image encoding failed: {e}")

    payload = {
        "model": settings.ollama_vision_model,
        "messages": [
            {"role": "system", "content": _SYSTEM_PROMPT},
            {
                "role": "user",
                "content": "Extract the fields from this medicine packaging photo.",
                "images": [image_b64],
            },
        ],
        "format": "json",
        "stream": False,
        "options": {"temperature": 0.1},
    }

    try:
        resp = httpx.post(
            f"{settings.ollama_host}/api/chat",
            json=payload,
            timeout=settings.ollama_timeout_seconds,
        )
        resp.raise_for_status()
    except httpx.ConnectError:
        return _unavailable(
            f"Ollama unreachable at {settings.ollama_host}. Is `ollama serve` running?"
        )
    except Exception as e:  # noqa: BLE001
        return _unavailable(f"Ollama request failed: {e}")

    try:
        content = resp.json()["message"]["content"]
        fields = json.loads(content)
    except Exception as e:  # noqa: BLE001
        log.warning("Ollama returned non-JSON content: %s", e)
        return _unavailable(f"Model response was not valid JSON: {e}")

    return {
        "available": True,
        "model": settings.ollama_vision_model,
        "is_medicine_package": fields.get("is_medicine_package"),
        "medicine_name": fields.get("medicine_name"),
        "manufacturer": fields.get("manufacturer"),
        "batch_number": fields.get("batch_number"),
        "mfg_date": fields.get("mfg_date"),
        "expiry_date": fields.get("expiry_date"),
        "mrp": fields.get("mrp"),
        "ocr_text": fields.get("ocr_text") or "",
        "red_flags": fields.get("red_flags") or [],
    }
