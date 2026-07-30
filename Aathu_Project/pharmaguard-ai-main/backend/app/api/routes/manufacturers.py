from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.db.models import Manufacturer
from app.schemas import UserCtx

router = APIRouter(prefix="/manufacturers", tags=["manufacturers"])


@router.get("")
def list_manufacturers(
    _user: UserCtx = Depends(get_current_user), db: Session = Depends(get_db)
):
    rows = db.query(Manufacturer).limit(500).all()
    return [{"id": str(r.id), "name": r.name, "country": r.country} for r in rows]
