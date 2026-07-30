from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import desc

from app.api.deps import require_admin
from app.db.session import get_db
from app.db.models import EvaluationResult

router = APIRouter(prefix="/evaluation", tags=["evaluation"])


@router.get("", dependencies=[Depends(require_admin)])
def list_evaluations(db: Session = Depends(get_db)):
    rows = (
        db.query(EvaluationResult)
        .order_by(desc(EvaluationResult.id))
        .limit(500)
        .all()
    )
    return [{"module": r.module, "metric": r.metric, "value": float(r.value)} for r in rows]
