import secrets
from datetime import UTC, date, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError

from app.config import settings
from app.models import User
from app.rate_limit import limit_auth
from app.schemas import SignUp, Token, UserOut
from app.security import DB, CurrentUser, create_token, hash_password, verify_password
from app.services.demo import load_demo
from app.services.ledger import refresh

router = APIRouter(tags=["login"])
limited = [Depends(limit_auth)]


@router.post("/auth/signup", response_model=UserOut, status_code=201, dependencies=limited)
def sign_up(body: SignUp, db: DB):
    if settings.public_demo:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Sign ups are off. Try the demo instead.")
    user = User(email=body.email.lower(), password_hash=hash_password(body.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "That email already has an account") from None
    return user


@router.post("/auth/login", response_model=Token, dependencies=limited)
def log_in(form: Annotated[OAuth2PasswordRequestForm, Depends()], db: DB):
    user = db.scalar(select(User).where(User.email == form.username.lower()))
    if not verify_password(form.password, user.password_hash if user else None):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Wrong email or password")
    return Token(access_token=create_token(user.id))


@router.post("/auth/demo", response_model=Token, status_code=201, dependencies=limited)
def try_demo(db: DB):
    """A private throwaway user with made up statements."""
    yesterday = datetime.now(UTC) - timedelta(days=1)
    db.execute(delete(User).where(User.is_demo, User.created_at < yesterday))
    user = User(
        email=f"demo-{secrets.token_hex(12)}@demo.invalid",
        password_hash=hash_password(secrets.token_urlsafe(32)),
        is_demo=True,
    )
    db.add(user)
    db.flush()
    load_demo(db, user, date.today())
    refresh(db, user.id)
    db.commit()
    return Token(access_token=create_token(user.id))


@router.get("/me", response_model=UserOut)
def who_am_i(user: CurrentUser):
    return user


@router.delete("/me", status_code=204)
def delete_my_account(user: CurrentUser, db: DB) -> None:
    """Deletes the user and, through the foreign keys, everything they own."""
    db.execute(delete(User).where(User.id == user.id))
    db.commit()
