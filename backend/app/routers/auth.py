from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import User
from ..security import (USERNAME_RE, check_password_policy, client_ip, current_user, hash_password,
                        is_temporarily_locked, make_access_token, make_refresh_token, rate_limit,
                        register_failed_login, revoke_all, use_refresh_token, verify_password)

router = APIRouter(prefix="/auth", tags=["auth"])


class SignupIn(BaseModel):
    username: str = Field(min_length=3, max_length=32)
    password: str
    email: EmailStr | None = None
    accept_terms: bool


class LoginIn(BaseModel):
    username: str
    password: str


class RefreshIn(BaseModel):
    refresh_token: str


class ChangePasswordIn(BaseModel):
    current_password: str
    new_password: str


def tokens(db: Session, user: User) -> dict:
    out = {"access_token": make_access_token(user), "refresh_token": make_refresh_token(db, user),
           "must_change_password": user.must_change_password}
    db.commit()
    return out


def user_out(u: User) -> dict:
    return {"id": u.id, "username": u.username, "email": u.email, "role": u.role,
            "exam_date": u.exam_date.isoformat() if u.exam_date else None, "exams": u.exams,
            "must_change_password": u.must_change_password, "hidden_from_board": u.hidden_from_board}


@router.post("/signup")
def signup(body: SignupIn, request: Request, db: Session = Depends(get_db)):
    rate_limit(f"signup:{client_ip(request)}", 5, 3600)
    if not body.accept_terms:
        raise HTTPException(400, "Please accept the Terms and Privacy Policy.")
    if not USERNAME_RE.match(body.username):
        raise HTTPException(400, "Username: 3-32 letters, numbers, dot or underscore.")
    check_password_policy(body.password, body.username)
    if db.query(User).filter(User.username.ilike(body.username)).first():
        raise HTTPException(409, "That username is taken.")
    if body.email and db.query(User).filter(User.email.ilike(body.email)).first():
        raise HTTPException(409, "That email is already registered.")
    user = User(username=body.username, email=body.email, password_hash=hash_password(body.password))
    db.add(user)
    db.flush()
    return tokens(db, user)


@router.post("/login")
def login(body: LoginIn, request: Request, db: Session = Depends(get_db)):
    rate_limit(f"login:{client_ip(request)}", 20, 600)
    rate_limit(f"login-user:{body.username.lower()}", 10, 600)
    user = db.query(User).filter(User.username.ilike(body.username)).first()
    generic = HTTPException(401, "Wrong username or password.")
    if not user:
        verify_password(body.password, "$argon2id$v=19$m=65536,t=3,p=4$c29tZXNhbHQ$ZmFrZQ")  # even timing
        raise generic
    if is_temporarily_locked(user):
        raise HTTPException(429, "Too many wrong attempts. Try again in 15 minutes.")
    if not verify_password(body.password, user.password_hash):
        register_failed_login(user)
        db.commit()
        raise generic
    if user.is_locked:
        raise HTTPException(403, "Your account has been paused by the admin.")
    user.failed_logins = 0
    return tokens(db, user)


@router.post("/refresh")
def refresh(body: RefreshIn, db: Session = Depends(get_db)):
    user = use_refresh_token(db, body.refresh_token)
    return tokens(db, user)


@router.post("/logout")
def logout(body: RefreshIn, db: Session = Depends(get_db)):
    try:
        use_refresh_token(db, body.refresh_token)
        db.commit()
    except HTTPException:
        pass
    return {"ok": True}


@router.post("/change-password")
def change_password(body: ChangePasswordIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if not verify_password(body.current_password, user.password_hash):
        raise HTTPException(400, "Current password is wrong.")
    check_password_policy(body.new_password, user.username)
    user.password_hash = hash_password(body.new_password)
    user.must_change_password = False
    revoke_all(db, user)  # log out every other device
    return tokens(db, user)
