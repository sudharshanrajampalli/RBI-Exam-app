"""Spaced revision that never stops before the exam.

Right answers come back after 1, 3, 7, 15 days, then every 30 days until the exam.
A wrong answer comes back the next day. When an exam date is set, the gap is
capped at a third of the days left (60 days left -> max 20; 15 days left -> max 5).
"""
from datetime import date, datetime, timedelta

from .config import settings

LADDER = [1, 3, 7, 15]
LONG_GAP = 30
MASTERY_STREAK = 5
NEGATIVE_MARK = 0.25


def today_local() -> date:
    return datetime.now(settings.tz).date()


def next_interval(streak: int, correct: bool, today: date, exam_date: date | None) -> int:
    if not correct:
        interval = 1
    else:
        interval = LADDER[streak - 1] if 1 <= streak <= len(LADDER) else LONG_GAP
    if exam_date:
        days_left = (exam_date - today).days
        if days_left > 0:
            interval = min(interval, max(1, days_left // 3))
    return interval


def apply_answer(review, correct: bool, today: date, exam_date: date | None) -> bool:
    """Update a Review in place. Returns True if this answer just mastered the question."""
    review.seen += 1
    just_mastered = False
    if correct:
        review.correct += 1
        review.streak += 1
        if review.streak >= MASTERY_STREAK and not review.mastered:
            review.mastered = True
            just_mastered = True
    else:
        review.streak = 0
    review.interval = next_interval(review.streak, correct, today, exam_date)
    review.due = today + timedelta(days=review.interval)
    return just_mastered


def score(correct: int, wrong: int) -> float:
    return round(correct - NEGATIVE_MARK * wrong, 2)


def verdict(pct: float) -> str:
    if pct >= 90:
        return "AAA rating confirmed. Zero default risk in these answers."
    if pct >= 75:
        return "Bull run! Your knowledge index just closed at a record high."
    if pct >= 60:
        return "Steady compounding. Keep reinvesting in your weak areas."
    if pct >= 40:
        return "A market correction, not a crash. Revise the red ones and bounce back."
    return "Recession today, recovery tomorrow. Your mistakes are your highest-yield assets."
