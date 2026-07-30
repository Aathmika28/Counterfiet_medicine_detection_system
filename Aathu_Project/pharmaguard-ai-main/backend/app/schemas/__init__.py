from __future__ import annotations

import uuid
from typing import Optional
from datetime import datetime
from pydantic import BaseModel


class UserCtx(BaseModel):
    user_id: uuid.UUID
    email: Optional[str] = None
    role: str = "authenticated"


class VerifyResponse(BaseModel):
    verification_id: uuid.UUID
    decision: str
    risk_score: float
    ocr_text: Optional[str] = None
    qr_result: Optional[dict] = None
    detection_result: Optional[dict] = None
    classification_result: Optional[dict] = None
    packaging_result: Optional[dict] = None
    texture_result: Optional[dict] = None
    vlm_result: Optional[dict] = None
    batch_result: Optional[dict] = None
    explanation: Optional[dict] = None
    pdf_url: Optional[str] = None


class HistoryItem(BaseModel):
    id: uuid.UUID
    decision: str
    risk_score: Optional[float]
    ocr_text: Optional[str]
    created_at: datetime


class EvaluationItem(BaseModel):
    module: str
    metric: str
    value: float
