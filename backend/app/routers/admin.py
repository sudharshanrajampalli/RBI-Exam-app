"""Owner controls. The admin can manage every account but can never read anyone's password:
passwords are stored only as Argon2 hashes. A reset gives a one-time temporary password."""
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Attempt, Note, NoteRead, PointEvent, Review, Source, User
from ..security import USERNAME_RE, admin_user, hash_password, revoke_all, temp_password
from .me import _delete

router = APIRouter(prefix="/admin", tags=["admin"])


class RenameIn(BaseModel):
    username: str = Field(min_length=3, max_length=32)


def _target(db: Session, uid: int, admin: User) -> User:
    u = db.get(User, uid)
    if not u:
        raise HTTPException(404, "User not found.")
    return u


@router.get("/users")
def users(admin: User = Depends(admin_user), db: Session = Depends(get_db)):
    pts = dict(db.query(PointEvent.user_id, func.sum(PointEvent.points)).group_by(PointEvent.user_id).all())
    tests = dict(db.query(Attempt.user_id, func.count()).filter(Attempt.finished_at.isnot(None))
                 .group_by(Attempt.user_id).all())
    reads = dict(db.query(NoteRead.user_id, func.count()).group_by(NoteRead.user_id).all())
    out = []
    for u in db.query(User).order_by(User.created_at).all():
        out.append({"id": u.id, "username": u.username, "email": u.email, "role": u.role,
                    "locked": u.is_locked, "hidden": u.hidden_from_board,
                    "joined": u.created_at.date().isoformat(),
                    "last_active": u.last_active.isoformat() if u.last_active else None,
                    "points": int(pts.get(u.id, 0)), "tests": int(tests.get(u.id, 0)),
                    "notes_read": int(reads.get(u.id, 0))})
    return out


@router.post("/users/{uid}/{action}")
def act(uid: int, action: str, admin: User = Depends(admin_user), db: Session = Depends(get_db)):
    u = _target(db, uid, admin)
    if u.id == admin.id and action in ("lock", "demote"):
        raise HTTPException(400, "You can't do that to your own account.")
    if action == "lock":
        u.is_locked = True
        revoke_all(db, u)
    elif action == "unlock":
        u.is_locked, u.failed_logins, u.locked_until = False, 0, None
    elif action == "hide":
        u.hidden_from_board = True
    elif action == "unhide":
        u.hidden_from_board = False
    elif action == "reset-progress":
        for model in (Review, Attempt, PointEvent, NoteRead):
            db.query(model).filter_by(user_id=u.id).delete()
    elif action == "reset-password":
        tmp = temp_password()
        u.password_hash, u.must_change_password = hash_password(tmp), True
        revoke_all(db, u)
        db.commit()
        # Shown once to the admin to pass on privately; the user must change it at next login.
        return {"ok": True, "temporary_password": tmp}
    elif action == "make-admin":
        u.role = "admin"
    elif action == "demote":
        u.role = "user"
    else:
        raise HTTPException(400, "Unknown action.")
    db.commit()
    return {"ok": True}


@router.patch("/users/{uid}")
def rename(uid: int, body: RenameIn, admin: User = Depends(admin_user), db: Session = Depends(get_db)):
    u = _target(db, uid, admin)
    if not USERNAME_RE.match(body.username):
        raise HTTPException(400, "Bad username.")
    if db.query(User).filter(User.username.ilike(body.username), User.id != u.id).first():
        raise HTTPException(409, "That username is taken.")
    u.username = body.username
    db.commit()
    return {"ok": True}


@router.delete("/users/{uid}")
def delete_user(uid: int, admin: User = Depends(admin_user), db: Session = Depends(get_db)):
    u = _target(db, uid, admin)
    _delete(db, u)
    return {"ok": True}


@router.get("/users/{uid}/progress")
def user_progress(uid: int, admin: User = Depends(admin_user), db: Session = Depends(get_db)):
    from .me import progress  # same calculation the member sees
    return progress(user=_target(db, uid, admin), db=db)


@router.post("/notes/{note_id}/share")
def share_note(note_id: int, admin: User = Depends(admin_user), db: Session = Depends(get_db)):
    """Publish one of the admin's private notes to everyone. Only publish content you have rights to share."""
    n = db.get(Note, note_id)
    if not n or n.owner_id != admin.id:
        raise HTTPException(404, "Note not found.")
    n.visibility = "global"
    db.commit()
    return {"ok": True}


@router.post("/news/run")
def run_news(background: BackgroundTasks, admin: User = Depends(admin_user)):
    from ..jobs import morning_news_job
    background.add_task(morning_news_job)
    return {"ok": True, "message": "Collecting today's news. Check Notes in a few minutes."}
