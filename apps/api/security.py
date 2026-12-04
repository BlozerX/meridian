from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import jwt
from argon2 import PasswordHasher
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from apps.api.config import settings
from apps.api.models import Session, User

passwords = PasswordHasher()
bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class Principal:
    id: str
    role: str
    region: str | None
    department: str

    def can_department(self, department: str) -> bool:
        return self.role in {"executive", "admin"} or department in {"public", self.department}


def issue_token(user: User) -> str:
    if len(settings().jwt_secret) < 32:
        raise RuntimeError("JWT_SECRET must contain at least 32 characters")
    return jwt.encode(
        {"sub": user.id, "exp": datetime.now(timezone.utc) + timedelta(hours=2), "aud": "meridian"},
        settings().jwt_secret,
        algorithm="HS256",
    )


def current_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)) -> Principal:
    try:
        if credentials is None:
            raise ValueError("missing token")
        token = jwt.decode(
            credentials.credentials, settings().jwt_secret, algorithms=["HS256"], audience="meridian"
        )
        with Session() as session:
            user = session.get(User, token["sub"])
            if user is None:
                raise ValueError("unknown user")
            return Principal(user.id, user.role, user.region, user.department)
    except (jwt.PyJWTError, ValueError, KeyError):
        raise HTTPException(401, "Authentication required") from None


def administrator(user: Principal = Depends(current_user)) -> Principal:
    if user.role != "admin":
        raise HTTPException(403, "Administrator access required")
    return user
