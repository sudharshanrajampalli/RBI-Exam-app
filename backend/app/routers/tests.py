import random
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import or_
from sqlalchemy.orm import Session

from .. import ai
from ..db import get_db
from ..models import Attempt, Note, PointEvent, Question, Review, User
from ..security import active_user, rate_limit
from ..srs import apply_answer, score, today_local, verdict

router = APIRouter(prefix="/tests", tags=["tests"])

KINDS = {  # questions, seconds
    "daily": (20, None),
    "weekly": (40, 40 * 25 * 60 // 80),
    "monthly": (80, 25 * 60),  # real Phase 1 GA pattern: 80 questions in 25 minutes
}


class StartIn(BaseModel):
    kind: str


class SubmitIn(BaseModel):
    answers: dict[str, int | None] = Field(default_factory=dict)


class GradeIn(BaseModel):
    answer: str = Field(min_length=20, max_length=4000)


def _active_mcqs(db: Session, user: User):
    return (db.query(Question).join(Note).filter(
        Question.kind == "mcq", Question.active.is_(True), Note.superseded_by_id.is_(None),
        or_(Note.visibility == "global", Note.owner_id == user.id)))


def pick_questions(db: Session, user: User, kind: str) -> list[int]:
    n, _ = KINDS[kind]
    today = today_local()
    base = _active_mcqs(db, user)
    due = (base.join(Review, Review.question_id == Question.id)
           .filter(Review.user_id == user.id, Review.due <= today)
           .order_by(Review.due, Review.streak).limit(n).all())
    chosen = [q.id for q in due]
    seen_ids = {r.question_id for r in db.query(Review.question_id).filter_by(user_id=user.id)}
    if kind == "daily":
        pool = base.order_by(Note.created_at.desc()).limit(400).all()
    else:
        days = 7 if kind == "weekly" else 31
        since = datetime.now(timezone.utc) - timedelta(days=days)
        pool = base.filter(Note.created_at >= since).all() + base.order_by(Question.id).all()
    fresh = [q.id for q in pool if q.id not in seen_ids and q.id not in chosen]
    old = [q.id for q in pool if q.id in seen_ids and q.id not in chosen]
    random.shuffle(old)
    for qid in fresh + old:
        if len(chosen) >= n:
            break
        if qid not in chosen:
            chosen.append(qid)
    random.shuffle(chosen)
    return chosen


@router.post("/start")
def start(body: StartIn, user: User = Depends(active_user), db: Session = Depends(get_db)):
    if body.kind not in KINDS:
        raise HTTPException(400, "Unknown test type.")
    qids = pick_questions(db, user, body.kind)
    if not qids:
        raise HTTPException(404, "No questions yet. Add a PDF or wait for the morning news.")
    att = Attempt(user_id=user.id, kind=body.kind, question_ids=qids, time_limit_sec=KINDS[body.kind][1])
    db.add(att)
    db.commit()
    qs = {q.id: q for q in db.query(Question).filter(Question.id.in_(qids))}
    return {"attempt_id": att.id, "time_limit_sec": att.time_limit_sec,
            "questions": [{"id": i, "stem": qs[i].stem, "options": qs[i].options, "style": qs[i].style,
                           "note_title": qs[i].note.title} for i in qids]}  # no answers sent


@router.post("/{attempt_id}/submit")
def submit(attempt_id: int, body: SubmitIn, user: User = Depends(active_user), db: Session = Depends(get_db)):
    att = db.get(Attempt, attempt_id)
    if not att or att.user_id != user.id:
        raise HTTPException(404, "Test not found.")
    if att.finished_at:
        raise HTTPException(409, "Already submitted.")
    started = att.started_at if att.started_at.tzinfo else att.started_at.replace(tzinfo=timezone.utc)
    late = att.time_limit_sec and (datetime.now(timezone.utc) - started).total_seconds() > att.time_limit_sec + 30
    today, results, correct, wrong, earned = today_local(), [], 0, 0, 0
    qs = {q.id: q for q in db.query(Question).filter(Question.id.in_(att.question_ids))}
    for qid in att.question_ids:
        q = qs.get(qid)
        if not q:
            continue
        chosen = body.answers.get(str(qid))
        if late:
            chosen = None  # answers after the timer don't count
        rev = db.query(Review).filter_by(user_id=user.id, question_id=qid).first()
        if not rev:
            rev = Review(user_id=user.id, question_id=qid, due=today, interval=0, streak=0, seen=0, correct=0,
                         mastered=False)
            db.add(rev)
        if chosen is None:
            rev.due = today + timedelta(days=1)  # skipped: see it again tomorrow
            ok = None
        else:
            ok = chosen == q.answer_index
            correct += ok
            wrong += not ok
            if apply_answer(rev, ok, today, user.exam_date):
                db.add(PointEvent(user_id=user.id, points=5, reason="mastered"))
                earned += 5
        results.append({"id": qid, "stem": q.stem, "options": q.options, "chosen": chosen,
                        "answer_index": q.answer_index, "correct": ok, "explanation": q.explanation,
                        "note_id": q.note_id, "category": q.note.category})
    if correct:
        db.add(PointEvent(user_id=user.id, points=2 * correct, reason="correct"))
        earned += 2 * correct
    att.answers, att.correct, att.wrong = body.answers, correct, wrong
    att.score, att.finished_at = score(correct, wrong), datetime.now(timezone.utc)
    db.commit()
    total = len(att.question_ids)
    pct = 100 * correct / total if total else 0
    return {"score": att.score, "total": total, "correct": correct, "wrong": wrong,
            "skipped": total - correct - wrong, "points": earned, "verdict": verdict(pct),
            "late": bool(late), "results": results}


@router.get("/history")
def history(user: User = Depends(active_user), db: Session = Depends(get_db)):
    rows = (db.query(Attempt).filter(Attempt.user_id == user.id, Attempt.finished_at.isnot(None))
            .order_by(Attempt.finished_at.desc()).limit(60).all())
    return [{"id": a.id, "kind": a.kind, "score": a.score, "correct": a.correct, "wrong": a.wrong,
             "total": len(a.question_ids), "date": a.finished_at.isoformat()} for a in rows]


@router.post("/descriptive/{question_id}")
def grade(question_id: int, body: GradeIn, user: User = Depends(active_user), db: Session = Depends(get_db)):
    rate_limit(f"grade:{user.id}", 20, 86400)
    q = db.get(Question, question_id)
    if not q or q.kind != "descriptive" or not (q.note.visibility == "global" or q.note.owner_id == user.id):
        raise HTTPException(404, "Question not found.")
    try:
        return ai.grade_descriptive(q.stem, q.explanation, body.answer)
    except ai.AIUnavailable as e:
        raise HTTPException(503, str(e))
