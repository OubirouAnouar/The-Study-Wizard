from functools import lru_cache
import secrets

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..core.config import Settings
from ..core.security import auth_settings, current_user, db_session, issue_token, passwords, unauthorized
from ..models.entities import User
from ..schemas.auth import AccessToken, Login, Profile, Registration

router = APIRouter(prefix="/api/v1/auth", tags=["Authentification"])


@lru_cache
def dummy_hash() -> str:
    return passwords.hash(secrets.token_urlsafe(32))


@router.post("/register", response_model=Profile, status_code=201)
def register(data: Registration, session: Session = Depends(db_session, scope="function")):
    user = User(name=data.name, email=data.email.lower(), role="STUDENT",
                password_hash=passwords.hash(data.password.get_secret_value()))
    session.add(user)
    try:
        session.flush()
    except IntegrityError as exc:
        if exc.orig.diag.constraint_name == "uq_users_email":
            raise HTTPException(409, "Cette adresse email est déjà utilisée.") from None
        raise
    return user


@router.post("/login", response_model=AccessToken)
def login(data: Login, response: Response, settings: Settings = Depends(auth_settings),
          session: Session = Depends(db_session, scope="function")):
    user = session.scalar(select(User).where(User.email == data.email.lower()))
    digest = user.password_hash if user else dummy_hash()
    valid = passwords.verify(data.password.get_secret_value(), digest)
    if not valid or user is None:
        raise unauthorized()
    response.headers["Cache-Control"] = "no-store"
    return issue_token(user, settings)


@router.get("/me", response_model=Profile)
def profile(user: User = Depends(current_user)):
    return user
