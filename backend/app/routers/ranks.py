from datetime import datetime, time, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..config import settings
from ..db import get_db
from ..models import Attempt, NoteRead, PointEvent, Review, User
from ..security import active_user

router = APIRouter(tags=["ranks"])


def period_start(period: str) -> datetime | None:
    now = datetime.now(settings.tz)
    day0 = datetime.combine(now.date(), time.min, tzinfo=settings.tz)
    return {"today": day0, "week": day0 - timedelta(days=now.weekday()),
            "month": day0.replace(day=1), "all": None}.get(period, "bad")


@router.get("/leaderboard")
def leaderboard(period: str = "week", user: User = Depends(active_user), db: Session = Depends(get_db)):
    start = period_start(period)
    if start == "bad":
        raise HTTPException(400, "period must be today, week, month or all")

    def since(q, col):
        return q.filter(col >= start.astimezone(timezone.utc)) if start else q

    pts = dict(since(db.query(PointEvent.user_id, func.sum(PointEvent.points)), PointEvent.at)
               .group_by(PointEvent.user_id).all())
    reads = dict(since(db.query(NoteRead.user_id, func.count()), NoteRead.at).group_by(NoteRead.user_id).all())
    att = {u: (c or 0, w or 0) for u, c, w in since(
        db.query(Attempt.user_id, func.sum(Attempt.correct), func.sum(Attempt.wrong))
        .filter(Attempt.finished_at.isnot(None)), Attempt.finished_at).group_by(Attempt.user_id).all()}
    mastered = dict(db.query(Review.user_id, func.count()).filter(Review.mastered.is_(True))
                    .group_by(Review.user_id).all())
    users = db.query(User).filter(User.hidden_from_board.is_(False), User.is_locked.is_(False)).all()
    rows = []
    for u in users:
        c, w = att.get(u.id, (0, 0))
        rows.append({"username": u.username, "me": u.id == user.id, "points": int(pts.get(u.id, 0)),
                     "answered": int(c + w), "accuracy": round(100 * c / (c + w)) if c + w else 0,
                     "notes_read": int(reads.get(u.id, 0)), "mastered": int(mastered.get(u.id, 0))})
    rows.sort(key=lambda r: (-r["points"], -r["accuracy"], r["username"].lower()))
    for i, r in enumerate(rows, 1):
        r["rank"] = i
    return {"period": period, "rows": rows[:100], "me": next((r for r in rows if r["me"]), None)}


@router.get("/me/activity")
def activity(user: User = Depends(active_user), db: Session = Depends(get_db)):
    """Daily points for the last 14 days (for the candlestick 'knowledge index')."""
    start = datetime.combine(datetime.now(settings.tz).date() - timedelta(days=13), time.min, tzinfo=settings.tz)
    days = {(start + timedelta(days=i)).date().isoformat(): 0 for i in range(14)}
    for p in db.query(PointEvent).filter(PointEvent.user_id == user.id,
                                         PointEvent.at >= start.astimezone(timezone.utc)):
        at = p.at if p.at.tzinfo else p.at.replace(tzinfo=timezone.utc)
        k = at.astimezone(settings.tz).date().isoformat()
        if k in days:
            days[k] += p.points
    return [{"date": d, "points": v} for d, v in days.items()]
