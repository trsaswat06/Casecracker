"""Passwords, tokens and the role checks used by every protected endpoint."""

from datetime import datetime, timedelta, timezone

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .config import get_settings
from .db import get_db
from .models import User

ALGORITHM = "HS256"
hasher = PasswordHasher()
# Checked when the email is unknown, so that both failures take the same time.
_DUMMY_HASH = hasher.hash("no-such-account")
bearer = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    return hasher.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    try:
        hasher.verify(password_hash or _DUMMY_HASH, password)
    except (VerificationError, InvalidHashError):
        return False
    return password_hash is not None


def create_token(user: User, kind: str) -> str:
    settings = get_settings()
    lifetime = (timedelta(minutes=settings.access_token_minutes) if kind == "access"
                else timedelta(days=settings.refresh_token_days))
    now = datetime.now(timezone.utc)
    claims = {"sub": str(user.id), "kind": kind, "ver": user.token_version, "iat": now, "exp": now + lifetime}
    return jwt.encode(claims, settings.jwt_secret, algorithm=ALGORITHM)


def user_from_token(db: Session, token: str | None, kind: str) -> User:
    """Return the active user a token belongs to, or raise 401."""
    unauthorized = HTTPException(status.HTTP_401_UNAUTHORIZED, "Please log in again.",
                                 headers={"WWW-Authenticate": "Bearer"})
    if not token:
        raise unauthorized
    try:
        claims = jwt.decode(token, get_settings().jwt_secret, algorithms=[ALGORITHM],
                            options={"require": ["sub", "exp", "kind", "ver"]})
        user_id = int(claims["sub"])
    except (jwt.PyJWTError, ValueError):
        raise unauthorized from None
    user = db.get(User, user_id) if claims["kind"] == kind else None
    # token_version goes up on logout and deactivation, which ends every older token.
    if user is None or not user.is_active or user.token_version != claims["ver"]:
        raise unauthorized
    return user


def current_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
                 db: Session = Depends(get_db)) -> User:
    return user_from_token(db, credentials.credentials if credentials else None, "access")


def require_student(user: User = Depends(current_user)) -> User:
    if user.role != "STUDENT":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only students can do this.")
    return user


def require_admin(user: User = Depends(current_user)) -> User:
    if user.role != "ADMIN":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only administrators can do this.")
    return user
