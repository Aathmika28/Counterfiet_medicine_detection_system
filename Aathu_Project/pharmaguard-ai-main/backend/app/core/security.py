"""Verify Supabase-issued JWTs on incoming requests.

The React frontend attaches `Authorization: Bearer <access_token>` on every
call. Supabase signs those tokens with HS256 using the project's JWT secret;
we validate here, extract `sub` (the user id), and expose it to route handlers.
"""
from __future__ import annotations

import jwt
from fastapi import HTTPException, status

from app.core.config import settings


class AuthError(HTTPException):
    def __init__(self, detail: str = "Unauthorized") -> None:
        super().__init__(status_code=status.HTTP_401_UNAUTHORIZED, detail=detail)


def verify_supabase_token(token: str) -> dict:
    if not settings.supabase_jwt_secret:
        raise AuthError("SUPABASE_JWT_SECRET is not configured on the backend.")
    try:
        payload = jwt.decode(
            token,
            settings.supabase_jwt_secret,
            algorithms=["HS256"],
            audience="authenticated",
            options={"require": ["exp", "sub"]},
        )
    except jwt.ExpiredSignatureError as e:
        raise AuthError("Token expired") from e
    except jwt.InvalidTokenError as e:
        raise AuthError(f"Invalid token: {e}") from e
    return payload
