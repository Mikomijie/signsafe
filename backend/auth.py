"""SignSafe login: sign up, log in, and check who is asking."""

from datetime import datetime, timedelta, timezone

import jwt
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pwdlib import PasswordHash
from pydantic import BaseModel, Field
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from config import JWT_SECRET
from database import User, get_session

if len(JWT_SECRET) < 32:
    raise RuntimeError("JWT_SECRET is missing or too short. Add it to backend/.env")

ALGORITHM = "HS256"
TOKEN_DAYS = 7

router = APIRouter(prefix="/api/auth", tags=["auth"])
password_hasher = PasswordHash.recommended()
bearer = HTTPBearer(auto_error=False)
# checked when an email doesn't exist, so both cases take the same time
DUMMY_HASH = password_hasher.hash("not-a-real-password")


# What the website sends and receives
class SignupData(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    email: str = Field(max_length=200, pattern=r"^\s*[^@\s]+@[^@\s]+\.[^@\s]+\s*$")
    password: str = Field(min_length=8, max_length=128)


class LoginData(BaseModel):
    email: str = Field(max_length=200)
    password: str = Field(max_length=128)


class PublicUser(BaseModel):
    id: int
    name: str
    email: str


class AuthResult(BaseModel):
    token: str
    user: PublicUser


def make_result(user: User) -> AuthResult:
    """Create the login token (the visitor's pass) for this user."""
    expires = datetime.now(timezone.utc) + timedelta(days=TOKEN_DAYS)
    token = jwt.encode({"sub": str(user.id), "exp": expires}, JWT_SECRET, algorithm=ALGORITHM)
    return AuthResult(token=token, user=PublicUser(id=user.id, name=user.name, email=user.email))


def require_login(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
    session: Session = Depends(get_session),
) -> User:
    """Put this on any route that only logged-in users may use."""
    error = HTTPException(401, "Please log in again.")
    if creds is None:
        raise error
    try:
        payload = jwt.decode(creds.credentials, JWT_SECRET, algorithms=[ALGORITHM])
        user_id = int(payload["sub"])
    except (jwt.InvalidTokenError, KeyError, ValueError):
        raise error
    user = session.get(User, user_id)
    if user is None:
        raise error
    return user


@router.post("/signup", response_model=AuthResult)
def signup(data: SignupData, session: Session = Depends(get_session)):
    email = data.email.strip().lower()
    user = User(name=data.name.strip(), email=email,
                password_hash=password_hasher.hash(data.password))
    session.add(user)
    try:
        session.commit()
    except IntegrityError:
        raise HTTPException(409, "That email already has an account. Log in instead.")
    session.refresh(user)
    return make_result(user)


@router.post("/login", response_model=AuthResult)
def login(data: LoginData, session: Session = Depends(get_session)):
    email = data.email.strip().lower()
    user = session.exec(select(User).where(User.email == email)).first()
    correct = password_hasher.verify(data.password, user.password_hash if user else DUMMY_HASH)
    if user is None or not correct:
        raise HTTPException(401, "Wrong email or password.")
    return make_result(user)


@router.get("/me", response_model=PublicUser)
def me(user: User = Depends(require_login)):
    return PublicUser(id=user.id, name=user.name, email=user.email)