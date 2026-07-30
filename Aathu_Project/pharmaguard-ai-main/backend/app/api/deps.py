"""FastAPI dependencies: DB session, current user, role gating."""
from __future__ import annotations

import uuid
from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import verify_supabase_token
from app.db.session import get_db
from app.db.models import UserRole
from app.schemas import UserCtx


def get_current_user(authorization: str | None = Header(default=None)) -> UserCtx:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing bearer token")
    token = authorization.split(" ", 1)[1].strip()
    payload = verify_supabase_token(token)
    return UserCtx(
        user_id=uuid.UUID(payload["sub"]),
        email=payload.get("email"),
        role=payload.get("role", "authenticated"),
    )


def get_user_roles(user: UserCtx, db: Session) -> list[str]:
    rows = db.query(UserRole.role).filter(UserRole.user_id == user.user_id).all()
    return [r[0] for r in rows]


def require_roles(*roles: str):
    def _dep(user: UserCtx = Depends(get_current_user), db: Session = Depends(get_db)) -> UserCtx:
        actual = get_user_roles(user, db)
        if not any(r in actual for r in roles):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires role: {' or '.join(roles)}",
            )
        return user
    return _dep


require_admin = require_roles("admin")
