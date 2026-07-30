from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.db.models import VerificationHistory
from app.schemas import UserCtx

router = APIRouter(prefix="/history", tags=["history"])


@router.get("")
def list_history(
    user: UserCtx = Depends(get_current_user), db: Session = Depends(get_db)
):
    rows = (
        db.query(VerificationHistory)
        .filter(VerificationHistory.user_id == user.user_id)
        .order_by(desc(VerificationHistory.id))
        .limit(100)
        .all()
    )
    return [
        {
            "id": str(r.id),
            "decision": r.decision,
            "risk_score": float(r.risk_score or 0.0),
            "ocr_text": r.ocr_text,
        }
        for r in rows
    ]
