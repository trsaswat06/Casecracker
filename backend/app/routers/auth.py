from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Cookie, Depends, HTTPException, Response, status
from sqlalchemy import delete, func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..config import get_settings
from ..db import get_db
from ..models import LoginFailure, User
from ..schemas import Login, Register
from ..security import create_token, current_user, hash_password, user_from_token, verify_password

router = APIRouter(prefix="/auth", tags=["Authentication"])
COOKIE = "refresh_token"
COOKIE_PATH = "/api/auth"


def user_out(user: User) -> dict:
    return {"id": user.id, "name": user.name, "email": user.email, "role": user.role,
            "xp": user.xp, "level": user.level}


def start_session(user: User, response: Response) -> dict:
    settings = get_settings()
    response.set_cookie(COOKIE, create_token(user, "refresh"), max_age=settings.refresh_token_days * 86400,
                        path=COOKIE_PATH, httponly=True, secure=settings.is_production, samesite="lax")
    return {"access_token": create_token(user, "access"), "token_type": "bearer", "user": user_out(user)}


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(body: Register, response: Response, db: Session = Depends(get_db)):
    """Create a student account and log in. Administrators cannot be created here."""
    user = User(name=body.name, email=body.email, password_hash=hash_password(body.password), role="STUDENT")
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists.") from None
    db.refresh(user)
    return start_session(user, response)


@router.post("/login")
def login(body: Login, response: Response, db: Session = Depends(get_db)):
    settings = get_settings()
    email = body.email.strip().lower()
    # One attempt at a time per email, so parallel guesses cannot slip past the limit.
    db.execute(text("SELECT pg_advisory_xact_lock(hashtext(:email))"), {"email": email})
    since = datetime.now(timezone.utc) - timedelta(minutes=settings.login_window_minutes)
    db.execute(delete(LoginFailure).where(LoginFailure.at < since))
    failures = db.scalar(select(func.count()).select_from(LoginFailure).where(LoginFailure.email == email))
    if failures >= settings.login_max_failures:
        db.commit()
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS,
                            f"Too many failed attempts. Try again in {settings.login_window_minutes} minutes.")
    user = db.scalar(select(User).where(User.email == email))
    if not verify_password(body.password, user.password_hash if user else None) or not user.is_active:
        db.add(LoginFailure(email=email))
        db.commit()
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "The email or password is wrong.")
    db.execute(delete(LoginFailure).where(LoginFailure.email == email))
    db.commit()
    return start_session(user, response)


@router.post("/refresh")
def refresh(response: Response, refresh_token: str | None = Cookie(None), db: Session = Depends(get_db)):
    return start_session(user_from_token(db, refresh_token, "refresh"), response)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(response: Response, user: User = Depends(current_user), db: Session = Depends(get_db)):
    user.token_version = User.token_version + 1
    db.commit()
    response.delete_cookie(COOKIE, path=COOKIE_PATH)


@router.get("/me")
def me(user: User = Depends(current_user)):
    return user_out(user)
