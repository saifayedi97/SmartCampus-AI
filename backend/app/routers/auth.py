from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.errors import AppError
from app.core.security import (
    create_access_token,
    get_current_user,
    hash_password,
    token_claims,
    user_from_login_link,
    verify_password,
)
from app.models.users import User

router = APIRouter(prefix="/auth", tags=["Auth"])


class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=150)
    phone: str = ""


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    id: int
    email: str
    full_name: str
    phone: str
    role: str
    institution_code: str | None


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


def user_out(u: User) -> UserOut:
    return UserOut(id=u.id, email=u.email, full_name=u.full_name, phone=u.phone, role=u.role, institution_code=u.institution_code)


@router.post("/register", response_model=TokenOut, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterIn, db: Session = Depends(get_db)) -> TokenOut:
    if db.scalar(select(User).where(User.email == payload.email.lower())):
        raise AppError(409, "EMAIL_EXISTS", "Un compte existe déjà avec cet e-mail.")
    user = User(
        email=payload.email.lower(), full_name=payload.full_name, phone=payload.phone,
        password_hash=hash_password(payload.password), role="CANDIDATE",
    )
    db.add(user)
    db.commit()
    return TokenOut(access_token=create_access_token(user), user=user_out(user))


@router.post("/login", response_model=TokenOut)
def login(payload: LoginIn, db: Session = Depends(get_db)) -> TokenOut:
    user = db.scalar(select(User).where(User.email == payload.email.lower()))
    if not user or not user.is_active or not verify_password(payload.password, user.password_hash):
        raise AppError(401, "INVALID_CREDENTIALS", "E-mail ou mot de passe incorrect.")
    return TokenOut(access_token=create_access_token(user), user=user_out(user))


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)) -> UserOut:
    return user_out(user)


class LinkIn(BaseModel):
    token: str


@router.post("/link", response_model=TokenOut)
def login_with_link(payload: LinkIn, db: Session = Depends(get_db)) -> TokenOut:
    """Exchange a login link (chat button / confirmation e-mail) for a session."""
    user = user_from_login_link(payload.token, db)
    return TokenOut(access_token=create_access_token(user, via="link"), user=user_out(user))


class PasswordIn(BaseModel):
    current_password: str | None = None
    new_password: str = Field(min_length=8, max_length=128)


@router.post("/password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(
    payload: PasswordIn, user: User = Depends(get_current_user), claims: dict = Depends(token_claims), db: Session = Depends(get_db)
) -> None:
    # Signed in from a login link: the candidate never saw the temporary password and may choose one directly.
    if claims.get("via") != "link" and not (payload.current_password and verify_password(payload.current_password, user.password_hash)):
        raise AppError(400, "INVALID_PASSWORD", "Mot de passe actuel incorrect.")
    user.password_hash = hash_password(payload.new_password)
    db.commit()
