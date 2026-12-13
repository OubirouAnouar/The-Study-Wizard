from datetime import UTC, datetime, timedelta
from functools import lru_cache
from uuid import UUID

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pwdlib import PasswordHash
from sqlalchemy.orm import Session

from .config import Settings
from .database import database_engine
from ..models.entities import User
from ..schemas.auth import AccessToken, Role

passwords = PasswordHash.recommended()
bearer = HTTPBearer(auto_error=False, scheme_name="BearerJWT")
ISSUER = "the-study-wizard"


@lru_cache
def auth_settings() -> Settings:
    return Settings()


def signing_key(settings: Settings) -> str:
    key = settings.jwt_secret.get_secret_value() if settings.jwt_secret else ""
    if len(key.encode("utf-8")) < 32:
        raise HTTPException(503, "La signature des jetons est indisponible.")
    return key


def issue_token(user: User, settings: Settings) -> AccessToken:
    now = datetime.now(UTC)
    lifetime = timedelta(minutes=settings.jwt_ttl_minutes)
    claims = {"iss": ISSUER, "sub": str(user.user_id), "iat": now, "exp": now + lifetime}
    return AccessToken(access_token=jwt.encode(claims, signing_key(settings), algorithm="HS256"),
                       expires_in=int(lifetime.total_seconds()), role=user.role)


def db_session(engine=Depends(database_engine)):
    with Session(engine, expire_on_commit=False) as session:
        yield session
        session.commit()


def unauthorized():
    return HTTPException(401, "Identifiants ou jeton invalides.", headers={"WWW-Authenticate": "Bearer"})


def current_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
                 settings: Settings = Depends(auth_settings),
                 session: Session = Depends(db_session, scope="function")) -> User:
    if credentials is None:
        raise unauthorized()
    try:
        claims = jwt.decode(credentials.credentials, signing_key(settings), algorithms=["HS256"],
                            issuer=ISSUER, options={"require": ["exp", "iat", "sub", "iss"]})
        user_id = UUID(claims["sub"])
    except (jwt.InvalidTokenError, ValueError, TypeError, OverflowError):
        raise unauthorized() from None
    user = session.get(User, user_id)
    if user is None:
        raise unauthorized()
    return user


def require_role(role: Role):
    def authorize(user: User = Depends(current_user)) -> User:
        if user.role != role:
            raise HTTPException(403, "Rôle insuffisant.")
        return user
    return authorize
