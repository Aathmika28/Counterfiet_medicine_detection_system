"""Human-readable explanations built from real pipeline outputs.

Only reports what actually happened. No fabricated reasoning.
"""
from __future__ import annotations

from typing import Any


def explain(result: dict[str, Any]) -> dict[str, Any]:
    reasons: list[str] = []

    qr = result.get("qr_result") or {}
    if qr.get("codes"):
        reasons.append(
            f"QR/barcode decoded ({len(qr['codes'])}). Match in database: {'yes' if qr.get('matched') else 'no'}."
        )
    else:
        reasons.append("No QR/barcode was decoded from the image.")

    pkg = result.get("packaging_result") or {}
    if pkg.get("available"):
        reasons.append(
            f"Packaging similarity vs reference: cosine {pkg.get('cosine_similarity', 0):.3f}."
        )
    else:
        reasons.append("No reference packaging image available for comparison.")

    tx = result.get("texture_result") or {}
    if "sharpness_laplacian_var" in tx:
        reasons.append(
            f"Image sharpness (Laplacian variance): {tx['sharpness_laplacian_var']:.1f}"
            + (" — image is blurry." if tx.get("blurry") else ".")
        )

    cls = result.get("classification_result") or {}
    if cls.get("label"):
        reasons.append(
            f"Classifier: {cls['label']} (confidence {float(cls.get('confidence') or 0.0):.2f})."
        )

    if not reasons:
        return {"summary": "Explanation unavailable.", "reasons": []}

    summary = f"Decision: {result.get('decision', 'inconclusive')} (risk {result.get('risk_score', 0):.2f})."
    return {"summary": summary, "reasons": reasons}
