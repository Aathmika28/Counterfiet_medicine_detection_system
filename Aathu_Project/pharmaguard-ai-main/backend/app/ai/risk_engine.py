"""Risk aggregation — combines each stage into a single decision.

Deliberately conservative: any strong negative signal moves the outcome
toward `suspicious` / `counterfeit`. Never invents numbers.
"""
from __future__ import annotations

from typing import Any


def assess(result: dict[str, Any]) -> dict[str, Any]:
    score = 0.0
    weights_used = 0

    qr = result.get("qr_result") or {}
    if qr:
        if qr.get("codes"):
            weights_used += 1
            score += 0.0 if qr.get("matched") else 0.6

    pkg = result.get("packaging_result") or {}
    if pkg.get("available"):
        weights_used += 1
        cs = float(pkg.get("cosine_similarity") or 0.0)
        score += max(0.0, 1.0 - cs)

    tx = result.get("texture_result") or {}
    if "sharpness_laplacian_var" in tx:
        weights_used += 1
        if tx.get("blurry"):
            score += 0.2

    cls = result.get("classification_result") or {}
    if cls.get("label") and cls["label"] != "unknown":
        weights_used += 1
        score += (1.0 - float(cls.get("confidence") or 0.0)) * 0.3

    vlm = result.get("vlm_result") or {}
    if vlm.get("available"):
        weights_used += 1
        if vlm.get("is_medicine_package") is False:
            score += 1.0
        score += min(len(vlm.get("red_flags") or []), 3) * 0.15

    batch = result.get("batch_result") or {}
    if batch.get("checked"):
        weights_used += 1
        if not batch.get("found"):
            score += 0.8
        else:
            if batch.get("name_match") is False:
                score += 0.5
            if batch.get("expiry_consistent") is False:
                score += 0.3

    if weights_used == 0:
        return {"score": 0.0, "decision": "inconclusive"}

    norm = score / max(weights_used, 1)
    if norm >= 0.6:
        decision = "counterfeit"
    elif norm >= 0.3:
        decision = "suspicious"
    elif norm >= 0.0 and weights_used >= 2:
        decision = "genuine"
    else:
        decision = "inconclusive"
    return {"score": round(norm, 3), "decision": decision}
