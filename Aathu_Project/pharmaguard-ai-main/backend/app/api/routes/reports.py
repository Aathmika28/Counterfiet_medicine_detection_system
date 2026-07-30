from __future__ import annotations

import uuid
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.db.models import Report
from app.schemas import UserCtx

router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("/{verification_id}")
def download_report(
    verification_id: uuid.UUID,
    user: UserCtx = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = (
        db.query(Report)
        .filter(Report.verification_id == verification_id, Report.user_id == user.user_id)
        .first()
    )
    if not row:
        raise HTTPException(status_code=404, detail="Report not found")
    p = Path(row.pdf_path)
    if not p.exists():
        raise HTTPException(status_code=410, detail="Report file missing on disk")
    return FileResponse(p, media_type="application/pdf", filename=f"pharmaguard-{verification_id}.pdf")
