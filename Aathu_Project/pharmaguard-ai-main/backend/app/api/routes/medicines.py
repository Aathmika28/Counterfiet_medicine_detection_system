from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.db.models import Medicine
from app.schemas import UserCtx

router = APIRouter(prefix="/medicines", tags=["medicines"])


@router.get("")
def list_medicines(
    _user: UserCtx = Depends(get_current_user), db: Session = Depends(get_db)
):
    rows = db.query(Medicine).limit(200).all()
    return [
        {
            "id": str(r.id),
            "name": r.name,
            "generic_name": r.generic_name,
            "strength": r.strength,
            "form": r.form,
            "barcode": r.barcode,
        }
        for r in rows
    ]
