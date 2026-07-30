"""Self-check for the Ollama-VLM + batch-registry counterfeit signals.

Uses a fake DB session (no Postgres needed) so it runs anywhere `pytest`
runs, and never calls the real Ollama server.
"""
from __future__ import annotations

import uuid
from datetime import datetime

from app.ai import batch_verifier, risk_engine, explainable_ai


class _FakeQuery:
    def __init__(self, row):
        self._row = row

    def join(self, *a, **k):
        return self

    def filter(self, *a, **k):
        return self

    def first(self):
        return self._row


class _FakeDB:
    def __init__(self, row=None):
        self._row = row

    def query(self, *a, **k):
        return _FakeQuery(self._row)


class _FakeMedicine:
    def __init__(self, name):
        self.id = uuid.uuid4()
        self.name = name


class _FakeBatch:
    def __init__(self, batch_id, expiry_date):
        self.id = batch_id
        self.expiry_date = expiry_date


def test_batch_verifier_no_batch_number_extracted():
    result = batch_verifier.verify({}, db=_FakeDB())
    assert result["checked"] is False


def test_batch_verifier_batch_not_found_is_counterfeit_signal():
    db = _FakeDB(row=None)
    result = batch_verifier.verify({"batch_number": "FAKE123"}, db=db)
    assert result == {
        "checked": True,
        "found": False,
        "batch_number": "FAKE123",
        "note": "Batch number 'FAKE123' was not found in the medicine registry.",
    }


def test_batch_verifier_found_and_consistent():
    medicine = _FakeMedicine("Paracetamol 500mg")
    batch = _FakeBatch(uuid.uuid4(), datetime(2027, 1, 1))
    db = _FakeDB(row=(batch, medicine))
    result = batch_verifier.verify(
        {
            "batch_number": "B123",
            "medicine_name": "Paracetamol 500 mg",
            "mfg_date": "2025-01-01",
            "expiry_date": "2027-01-01",
        },
        db=db,
    )
    assert result["checked"] is True
    assert result["found"] is True
    assert result["name_match"] is True
    assert result["expiry_consistent"] is True


def test_batch_verifier_flags_expiry_before_mfg():
    medicine = _FakeMedicine("Paracetamol 500mg")
    batch = _FakeBatch(uuid.uuid4(), datetime(2027, 1, 1))
    db = _FakeDB(row=(batch, medicine))
    result = batch_verifier.verify(
        {
            "batch_number": "B123",
            "medicine_name": "Paracetamol 500mg",
            "mfg_date": "2027-01-01",
            "expiry_date": "2026-01-01",  # expiry before mfg — impossible
        },
        db=db,
    )
    assert result["expiry_consistent"] is False


def test_risk_engine_counts_missing_batch_as_strong_signal():
    result = {"batch_result": {"checked": True, "found": False}}
    out = risk_engine.assess(result)
    assert out["decision"] in {"counterfeit", "suspicious"}
    assert out["score"] > 0


def test_risk_engine_vlm_red_flags_and_non_package_both_raise_score():
    baseline = risk_engine.assess({"vlm_result": {"available": True, "red_flags": []}})
    flagged = risk_engine.assess(
        {"vlm_result": {"available": True, "red_flags": ["blurry text", "no hologram"]}}
    )
    not_package = risk_engine.assess(
        {"vlm_result": {"available": True, "is_medicine_package": False, "red_flags": []}}
    )
    assert flagged["score"] > baseline["score"]
    assert not_package["score"] > baseline["score"]


def test_explainable_ai_reports_vlm_unavailable_reason():
    exp = explainable_ai.explain({"vlm_result": {"available": False, "note": "Ollama unreachable"}})
    assert any("Ollama unreachable" in r for r in exp["reasons"])


def test_explainable_ai_reports_batch_not_found_reason():
    exp = explainable_ai.explain(
        {"batch_result": {"checked": True, "found": False, "note": "Batch number 'X' was not found in the medicine registry."}}
    )
    assert any("not found in the medicine registry" in r for r in exp["reasons"])
