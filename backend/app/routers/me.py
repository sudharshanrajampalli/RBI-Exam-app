from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Note, NoteRead, Question, Review, User
from ..security import active_user, current_user, verify_password
from ..srs import today_local
from .auth import user_out

router = APIRouter(tags=["me"])

ALLOWED_EXAMS = {"RBI Grade A", "RBI Grade B", "SEBI Grade A", "NABARD Grade A", "IRDAI AM", "PFRDA Grade A"}


class MeIn(BaseModel):
    exam_date: date | None = None
    exams: list[str] | None = None


class DeleteIn(BaseModel):
    password: str


class PushIn(BaseModel):
    token: str


@router.get("/me")
def me(user: User = Depends(current_user)):
    return user_out(user)


@router.patch("/me")
def update_me(body: MeIn, user: User = Depends(active_user), db: Session = Depends(get_db)):
    if body.exam_date is not None:
        user.exam_date = body.exam_date
    if body.exams is not None:
        user.exams = [e for e in body.exams if e in ALLOWED_EXAMS] or ["RBI Grade B"]
    db.commit()
    return user_out(user)


@router.post("/me/push-token")
def push_token(body: PushIn, user: User = Depends(active_user), db: Session = Depends(get_db)):
    if not body.token.startswith("ExponentPushToken["):
        raise HTTPException(400, "Bad push token.")
    user.push_token = body.token
    db.commit()
    return {"ok": True}


@router.get("/me/progress")
def progress(user: User = Depends(active_user), db: Session = Depends(get_db)):
    rows = (db.query(Note.category, func.sum(Review.seen), func.sum(Review.correct))
            .join(Question, Question.id == Review.question_id).join(Note, Note.id == Question.note_id)
            .filter(Review.user_id == user.id).group_by(Note.category).all())
    areas = [{"category": c, "answered": int(s or 0), "accuracy": round(100 * (k or 0) / s) if s else 0}
             for c, s, k in rows]
    areas.sort(key=lambda a: a["accuracy"])
    due = db.query(Review).filter(Review.user_id == user.id, Review.due <= today_local()).count()
    mastered = db.query(Review).filter_by(user_id=user.id, mastered=True).count()
    reads = db.query(NoteRead).filter_by(user_id=user.id).count()
    days_left = (user.exam_date - today_local()).days if user.exam_date else None
    return {"areas": areas, "weakest": [a["category"] for a in areas[:3]], "due_today": due,
            "mastered": mastered, "notes_read": reads, "days_left": days_left}


def _delete(db: Session, user: User) -> None:
    if user.role == "admin" and db.query(User).filter_by(role="admin").count() == 1:
        raise HTTPException(400, "You are the only admin. Make someone else admin before deleting.")
    db.delete(user)  # cascades: notes, reviews, attempts, points, tokens
    db.commit()


@router.delete("/me")
def delete_me(body: DeleteIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if not verify_password(body.password, user.password_hash):
        raise HTTPException(400, "Password is wrong.")
    _delete(db, user)
    return {"ok": True}


# Google Play needs a web page where people can delete their account without the app.
@router.get("/account/delete", response_class=HTMLResponse, include_in_schema=False)
def delete_page():
    return """<!doctype html><meta name=viewport content="width=device-width,initial-scale=1">
<title>Delete your account</title>
<body style="font-family:system-ui;max-width:420px;margin:40px auto;padding:0 16px;background:#0b2b2b;color:#f4ecd8">
<h2>Delete your RBI Revise account</h2>
<p>This permanently deletes your account, notes, test history, points and revision data.</p>
<form id=f><p><input name=u placeholder=Username required style="width:100%;padding:10px"></p>
<p><input name=p type=password placeholder=Password required style="width:100%;padding:10px"></p>
<button style="padding:10px 16px;background:#d4a62a;border:0">Delete my account</button></form><p id=m></p>
<script>
f.onsubmit=async e=>{e.preventDefault();m.textContent='Working...';
 const r=await fetch('/auth/login',{method:'POST',headers:{'Content-Type':'application/json'},
  body:JSON.stringify({username:f.u.value,password:f.p.value})});
 if(!r.ok){m.textContent='Wrong username or password.';return}
 const t=await r.json();
 const d=await fetch('/me',{method:'DELETE',headers:{'Content-Type':'application/json',Authorization:'Bearer '+t.access_token},
  body:JSON.stringify({password:f.p.value})});
 m.textContent=d.ok?'Your account and data have been deleted.':'Could not delete. Contact support.';}
</script>"""
