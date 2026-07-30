"""Registry cross-check — grounds the VLM's extracted fields in the
`medicines`/`batches` tables instead of trusting the model's reading as-is.

This is the stage that actually gets to say "counterfeit": a batch number
that doesn't exist in the registry, or one that exists but disagrees with the
registered medicine/expiry, is a concrete, explainable signal — unlike a raw
LLM opinion.
"""
from __future__ import annotations

from datetime import date, datetime
from difflib import SequenceMatcher
from typing import Any

from sqlalchemy.orm import Session

from app.db.models import Batch, Medicine

_DATE_FORMATS = ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%m/%d/%Y", "%b %Y", "%B %Y", "%d %b %Y", "%d %B %Y")


def _parse_date(value: str | None) -> date | None:
    if not value:
        return None
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(value.strip(), fmt).date()
        except ValueError:
            continue
    return None


def _similar(a: str | None, b: str | None) -> float:
    if not a or not b:
        return 0.0
    return SequenceMatcher(None, a.strip().lower(), b.strip().lower()).ratio()


def verify(vlm_result: dict[str, Any], db: Session) -> dict[str, Any]:
    batch_number = (vlm_result or {}).get("batch_number")
    if not batch_number:
        return {"checked": False, "note": "No batch number was extracted from the image."}

    row = (
        db.query(Batch, Medicine)
        .join(Medicine, Batch.medicine_id == Medicine.id)
        .filter(Batch.batch_number.ilike(batch_number.strip()))
        .first()
    )
    if row is None:
        return {
            "checked": True,
            "found": False,
            "batch_number": batch_number,
            "note": f"Batch number '{batch_number}' was not found in the medicine registry.",
        }

    batch, medicine = row
    name_ratio = _similar(vlm_result.get("medicine_name"), medicine.name)
    name_match = name_ratio >= 0.6

    expiry_seen = _parse_date(vlm_result.get("expiry_date"))
    mfg_seen = _parse_date(vlm_result.get("mfg_date"))
    expiry_consistent = True
    expiry_notes: list[str] = []
    if expiry_seen and mfg_seen and expiry_seen <= mfg_seen:
        expiry_consistent = False
        expiry_notes.append("Printed expiry date is not after the manufacturing date.")
    if expiry_seen and expiry_seen < date.today():
        expiry_notes.append("This batch has expired.")
    if batch.expiry_date and expiry_seen and abs((batch.expiry_date.date() - expiry_seen).days) > 31:
        expiry_consistent = False
        expiry_notes.append("Printed expiry date does not match the registered batch record.")

    return {
        "checked": True,
        "found": True,
        "batch_number": batch_number,
        "registered_medicine": medicine.name,
        "registered_medicine_id": str(medicine.id),
        "registered_batch_id": str(batch.id),
        "name_match": name_match,
        "name_similarity": round(name_ratio, 2),
        "expiry_consistent": expiry_consistent,
        "notes": expiry_notes,
    }
