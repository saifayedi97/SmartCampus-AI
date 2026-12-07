"""Authentication helpers: password hashing, JWT and role-based dependencies."""

import hashlib
import hmac
import secrets
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

import jwt
from fastapi import Depends, Header, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.errors import AppError
from app.models.users import User

ROLES = ("CANDIDATE", "RESPONSIBLE", "INTERVIEWER", "DIRECTION", "ADMIN")
STAFF_ROLES = ("RESPONSIBLE", "INTERVIEWER", "DIRECTION", "ADMIN")
_PBKDF2_ITERATIONS = 200_000

bearer = HTTPBearer(auto_error=False)


def hash_password(raw: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", raw.encode(), salt.encode(), _PBKDF2_ITERATIONS).hex()
    return f"pbkdf2${_PBKDF2_ITERATIONS}${salt}${digest}"


def verify_password(raw: str, stored: str) -> bool:
    if stored.startswith("pbkdf2$"):
        _, iterations, salt, digest = stored.split("$", 3)
        candidate = hashlib.pbkdf2_hmac("sha256", raw.encode(), salt.encode(), int(iterations)).hex()
        return hmac.compare_digest(candidate, digest)
    # Legacy unsalted sha256 hashes from the first seed.
    return hmac.compare_digest(hashlib.sha256(raw.encode()).hexdigest(), stored)


def create_access_token(user: User, via: str | None = None) -> str:
    payload = {
        "sub": str(user.id),
        "role": user.role,
        "exp": datetime.now(UTC) + timedelta(minutes=settings.access_token_expire_minutes),
    }
    if via:
        payload["via"] = via  # "link": signed in from a login link (may set a password without the old one)
    return jwt.encode(payload, settings.secret_key, algorithm="HS256")


LOGIN_LINK_DAYS = 7


def create_login_link(user: User) -> str:
    """URL that signs the candidate in on any device (chat button and confirmation e-mail)."""
    token = jwt.encode(
        {"sub": str(user.id), "purpose": "login_link", "exp": datetime.now(UTC) + timedelta(days=LOGIN_LINK_DAYS)},
        settings.secret_key, algorithm="HS256",
    )
    return f"{settings.public_url.rstrip('/')}/#/espace?cle={token}"


def user_from_login_link(token: str, db: Session) -> User:
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=["HS256"])
    except jwt.PyJWTError as exc:
        raise AppError(status.HTTP_401_UNAUTHORIZED, "INVALID_LINK", "Lien de connexion expiré ou invalide : connectez-vous avec votre e-mail.") from exc
    if payload.get("purpose") != "login_link":
        raise AppError(status.HTTP_401_UNAUTHORIZED, "INVALID_LINK", "Lien de connexion invalide.")
    user = db.get(User, int(payload["sub"]))
    if not user or not user.is_active or user.role != "CANDIDATE":
        raise AppError(status.HTTP_401_UNAUTHORIZED, "INVALID_LINK", "Lien de connexion invalide.")
    return user


def token_claims(creds: HTTPAuthorizationCredentials | None = Depends(bearer)) -> dict:
    if creds is None:
        return {}
    try:
        return jwt.decode(creds.credentials, settings.secret_key, algorithms=["HS256"])
    except jwt.PyJWTError:
        return {}


def _user_from_token(token: str, db: Session) -> User:
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=["HS256"])
    except jwt.PyJWTError as exc:
        raise AppError(status.HTTP_401_UNAUTHORIZED, "INVALID_TOKEN", "Session expirée ou invalide.") from exc
    if payload.get("purpose"):  # a login link is not an API session token
        raise AppError(status.HTTP_401_UNAUTHORIZED, "INVALID_TOKEN", "Session expirée ou invalide.")
    user = db.get(User, int(payload["sub"]))
    if not user or not user.is_active:
        raise AppError(status.HTTP_401_UNAUTHORIZED, "INVALID_TOKEN", "Utilisateur inactif ou introuvable.")
    return user


def get_current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> User:
    if creds is None:
        raise AppError(status.HTTP_401_UNAUTHORIZED, "NOT_AUTHENTICATED", "Authentification requise.")
    return _user_from_token(creds.credentials, db)


def get_optional_user(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> User | None:
    if creds is None:
        return None
    try:
        return _user_from_token(creds.credentials, db)
    except AppError:
        return None


def require_roles(*roles: str) -> Callable[..., User]:
    def dependency(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles and user.role != "ADMIN":
            raise AppError(status.HTTP_403_FORBIDDEN, "FORBIDDEN", "Rôle insuffisant pour cette action.")
        return user

    return dependency


require_staff = require_roles(*STAFF_ROLES)
require_admin = require_roles("ADMIN")


def visitor_token_header(x_session_token: str | None = Header(default=None)) -> str | None:
    return x_session_token
