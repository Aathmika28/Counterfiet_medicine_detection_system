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

    vlm = result.get("vlm_result") or {}
    if vlm.get("available"):
        if vlm.get("is_medicine_package") is False:
            reasons.append("Vision model: the image does not appear to show medicine packaging.")
        else:
            name = vlm.get("medicine_name") or "not readable"
            batch = vlm.get("batch_number") or "not readable"
            reasons.append(f"Vision model read: medicine '{name}', batch '{batch}'.")
        for flag in vlm.get("red_flags") or []:
            reasons.append(f"Visual concern: {flag}.")
    else:
        reasons.append(f"Vision model unavailable: {vlm.get('note', 'not configured')}.")

    batch_result = result.get("batch_result") or {}
    if batch_result.get("checked"):
        if not batch_result.get("found"):
            reasons.append(batch_result.get("note", "Batch number not found in the registry."))
        else:
            reasons.append(
                f"Batch '{batch_result.get('batch_number')}' matches registered medicine "
                f"'{batch_result.get('registered_medicine')}' (name similarity "
                f"{batch_result.get('name_similarity', 0):.2f})."
            )
            for note in batch_result.get("notes") or []:
                reasons.append(note)

    if not reasons:
        return {"summary": "Explanation unavailable.", "reasons": []}

    summary = f"Decision: {result.get('decision', 'inconclusive')} (risk {result.get('risk_score', 0):.2f})."
    return {"summary": summary, "reasons": reasons}
