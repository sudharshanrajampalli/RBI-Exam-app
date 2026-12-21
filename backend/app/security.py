import hashlib
import re
import secrets
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .config import settings
from .db import get_db
from .models import RefreshToken, User

_ph = PasswordHasher()
USERNAME_RE = re.compile(r"^[a-zA-Z0-9_.]{3,32}$")
MAX_FAILED = 5
LOCK_MINUTES = 15


def hash_password(pw: str) -> str:
    return _ph.hash(pw)


def verify_password(pw: str, hashed: str) -> bool:
    try:
        return _ph.verify(hashed, pw)
    except (VerificationError, InvalidHashError):
        return False


def check_password_policy(pw: str, username: str) -> None:
    if len(pw) < 8 or len(pw) > 128:
        raise HTTPException(400, "Password must be 8 to 128 characters.")
    if pw.lower() == username.lower() or not (re.search(r"[A-Za-z]", pw) and re.search(r"\d", pw)):
        raise HTTPException(400, "Use letters and numbers, and don't reuse your username.")


def temp_password() -> str:
    return secrets.token_urlsafe(9)


# ---------- tokens ----------
def make_access_token(user: User) -> str:
    exp = datetime.now(timezone.utc) + settings.access_ttl
    return jwt.encode({"sub": str(user.id), "v": user.token_version, "exp": exp, "typ": "access"},
                      settings.jwt_secret, algorithm="HS256")


def _sha(s: str) -> str:
    return hashlib.sha256(s.encode()).hexdigest()


def make_refresh_token(db: Session, user: User) -> str:
    raw = secrets.token_urlsafe(48)
    db.add(RefreshToken(user_id=user.id, token_hash=_sha(raw),
                        expires_at=datetime.now(timezone.utc) + settings.refresh_ttl))
    return raw


def use_refresh_token(db: Session, raw: str) -> User:
    """Rotate: the old refresh token is revoked whenever it is used."""
    rt = db.query(RefreshToken).filter_by(token_hash=_sha(raw)).first()
    exp = rt.expires_at if rt else None
    if exp is not None and exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if not rt or rt.revoked or exp < datetime.now(timezone.utc):
        raise HTTPException(401, "Session expired. Please log in again.")
    rt.revoked = True
    user = db.get(User, rt.user_id)
    if not user or user.is_locked:
        raise HTTPException(403, "Account is locked.")
    return user


def revoke_all(db: Session, user: User) -> None:
    db.query(RefreshToken).filter_by(user_id=user.id, revoked=False).update({"revoked": True})
    user.token_version += 1


# ---------- current user ----------
_bearer = HTTPBearer(auto_error=False)


def current_user(creds: HTTPAuthorizationCredentials | None = Depends(_bearer), db: Session = Depends(get_db)) -> User:
    if not creds:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not logged in.")
    try:
        data = jwt.decode(creds.credentials, settings.jwt_secret, algorithms=["HS256"])
    except jwt.PyJWTError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Session expired.")
    if data.get("typ") != "access":
        raise HTTPException(401, "Wrong token type.")
    user = db.get(User, int(data["sub"]))
    if not user or user.token_version != data.get("v"):
        raise HTTPException(401, "Session expired.")
    if user.is_locked:
        raise HTTPException(403, "Your account has been paused by the admin.")
    user.last_active = datetime.now(timezone.utc)
    db.commit()
    return user


def active_user(user: User = Depends(current_user)) -> User:
    """Blocks everything except password change until a temporary password is replaced."""
    if user.must_change_password:
        raise HTTPException(403, "Please set a new password first.")
    return user


def admin_user(user: User = Depends(active_user)) -> User:
    if user.role != "admin":
        raise HTTPException(403, "Admins only.")
    return user


# ---------- simple rate limiter (single instance; use Redis if you run several) ----------
_hits: dict[str, deque] = defaultdict(deque)


def rate_limit(key: str, limit: int, per_seconds: int) -> None:
    q = _hits[key]
    t = time.monotonic()
    while q and q[0] < t - per_seconds:
        q.popleft()
    if len(q) >= limit:
        raise HTTPException(429, "Too many attempts. Please wait a few minutes.")
    q.append(t)


def client_ip(request: Request) -> str:
    # uvicorn --proxy-headers fills request.client from your host's trusted proxy;
    # reading X-Forwarded-For directly would let anyone fake their IP.
    return request.client.host if request.client else "?"


def register_failed_login(user: User) -> None:
    user.failed_logins += 1
    if user.failed_logins >= MAX_FAILED:
        user.locked_until = datetime.now(timezone.utc) + timedelta(minutes=LOCK_MINUTES)
        user.failed_logins = 0


def is_temporarily_locked(user: User) -> bool:
    lu = user.locked_until
    if lu is None:
        return False
    if lu.tzinfo is None:
        lu = lu.replace(tzinfo=timezone.utc)
    return lu > datetime.now(timezone.utc)
