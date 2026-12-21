"""Scheduled jobs: morning news at 05:42 IST and hourly revision pushes 06:48-23:48 IST.
Runs inside the API process, so run exactly ONE backend instance (or move these to a cron worker)."""
import logging
import random

import httpx
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from . import ai
from .config import settings
from .db import SessionLocal
from .ingest import apply_topics, existing_for_matching
from .models import Note, Question, Review, Source, User
from .srs import today_local

log = logging.getLogger("jobs")
EXPO_PUSH = "https://exp.host/--/api/v2/push/send"


def morning_news_job() -> None:
    db = SessionLocal()
    try:
        admin = db.query(User).filter_by(role="admin").order_by(User.id).first()
        if not admin:
            return
        src = Source(owner_id=admin.id, kind="news", title=f"Morning news {today_local().isoformat()}",
                     visibility="global")
        db.add(src)
        db.commit()
        try:
            topics = ai.morning_news(existing_for_matching(db, admin))
            apply_topics(db, admin, src, topics)
            src.status = "done"
        except Exception as e:  # noqa: BLE001
            db.rollback()
            src = db.get(Source, src.id)
            src.status, src.error = "failed", str(e)[:500]
        db.commit()
        if src.status == "done" and src.topics_added:
            _push_all(db, "Morning news is in", f"{src.topics_added} new exam topics are ready. Take today's test!")
    finally:
        db.close()


def _send(messages: list[dict]) -> None:
    for i in range(0, len(messages), 100):  # Expo accepts up to 100 per request
        try:
            httpx.post(EXPO_PUSH, json=messages[i:i + 100], timeout=15)
        except httpx.HTTPError as e:
            log.warning("push failed: %s", e)


def _push_all(db, title: str, body: str) -> None:
    users = db.query(User).filter(User.push_token.isnot(None), User.is_locked.is_(False)).all()
    _send([{"to": u.push_token, "title": title, "body": body} for u in users])


def hourly_question_job() -> None:
    """Even hours: one due question. Odd hours: three quick facts to recall."""
    from datetime import datetime
    hour = datetime.now(settings.tz).hour
    db = SessionLocal()
    try:
        msgs = []
        for u in db.query(User).filter(User.push_token.isnot(None), User.is_locked.is_(False)):
            if hour % 2 == 0:
                rev = (db.query(Review).join(Question).join(Note)
                       .filter(Review.user_id == u.id, Review.due <= today_local(), Question.active.is_(True),
                               Note.superseded_by_id.is_(None)).order_by(Review.due).first())
                if not rev:
                    continue
                q = db.get(Question, rev.question_id)
                opts = " | ".join(f"{'ABCDE'[i]}) {o}" for i, o in enumerate(q.options))
                msgs.append({"to": u.push_token, "title": "Revision question",
                             "body": f"{q.stem}\n{opts}\n\nAnswer: {'ABCDE'[q.answer_index]}",
                             "data": {"note_id": q.note_id}})
            else:
                notes = (db.query(Note).filter(Note.superseded_by_id.is_(None),
                                               (Note.visibility == "global") | (Note.owner_id == u.id))
                         .order_by(Note.created_at.desc()).limit(60).all())
                pick = random.sample(notes, min(3, len(notes)))
                if pick:
                    msgs.append({"to": u.push_token, "title": "Recall these 3 facts aloud",
                                 "body": "\n".join(f"• {n.one_liner}" for n in pick)})
        _send(msgs)
    finally:
        db.close()


scheduler: BackgroundScheduler | None = None


def start() -> None:
    global scheduler
    if not settings.enable_jobs or scheduler:
        return
    scheduler = BackgroundScheduler(timezone=settings.tz)
    scheduler.add_job(morning_news_job, CronTrigger(hour=5, minute=42), id="news", max_instances=1)
    scheduler.add_job(hourly_question_job, CronTrigger(hour="6-23", minute=48), id="hourly", max_instances=1)
    scheduler.start()
