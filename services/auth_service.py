import os
from datetime import datetime, timedelta, timezone

import jwt
from dotenv import load_dotenv
from pwdlib import PasswordHash
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from database.session import PROJECT_ROOT
from models.user import User
from schemas.auth import LoginRequest, TokenResponse


load_dotenv(PROJECT_ROOT / ".env")
password_hasher = PasswordHash.recommended()


def login_user(request: LoginRequest, db: Session) -> TokenResponse | None:
    identifier = request.email_or_phone.strip()
    user = db.scalar(
        select(User).where(
            or_(
                func.lower(User.email) == identifier.lower(),
                User.phone == identifier,
            )
        )
    )

    if (
        user is None
        or not user.is_active
        or not user.is_verified
        or not user.password_hash
        or not password_hasher.verify(request.password, user.password_hash)
    ):
        return None

    secret_key = os.getenv("JWT_SECRET_KEY")
    if not secret_key:
        raise RuntimeError("JWT_SECRET_KEY must be set in the backend .env file.")

    algorithm = os.getenv("JWT_ALGORITHM", "HS256")
    expires_minutes = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30"))
    now = datetime.now(timezone.utc)
    token = jwt.encode(
        {
            "sub": str(user.id),
            "iat": now,
            "exp": now + timedelta(minutes=expires_minutes),
            "is_admin": user.is_admin,
        },
        secret_key,
        algorithm=algorithm,
    )

    return TokenResponse(access_token=token, expires_in=expires_minutes * 60)


def validate_access_token(token: str, db: Session) -> User | None:
    secret_key = os.getenv("JWT_SECRET_KEY")
    if not secret_key:
        raise RuntimeError("JWT_SECRET_KEY must be set in the backend .env file.")

    algorithm = os.getenv("JWT_ALGORITHM", "HS256")
    try:
        payload = jwt.decode(token, secret_key, algorithms=[algorithm])
        user_id = int(payload["sub"])
    except (jwt.InvalidTokenError, KeyError, TypeError, ValueError):
        return None

    user = db.get(User, user_id)
    if user is None or not user.is_active or not user.is_verified:
        return None

    return user