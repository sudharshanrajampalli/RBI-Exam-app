"""Turns AI topics into notes, handling repeats, newer editions and follow-ups."""
from sqlalchemy import or_
from sqlalchemy.orm import Session

from .models import Note, NoteLink, Question, Review, Source, User
from .srs import today_local

CATEGORIES = {"Banking & RBI", "Regulators & Markets", "Economy & Budget", "Government Schemes",
              "Reports & Indices", "International", "National & Polity", "Science & Tech", "Sports & Misc"}


def visible_notes(db: Session, user: User):
    """Notes a user may see: shared (global) ones plus their own private ones. Replaced editions hidden."""
    return db.query(Note).filter(
        or_(Note.visibility == "global", Note.owner_id == user.id),
        Note.superseded_by_id.is_(None),
    )


def existing_for_matching(db: Session, user: User, limit: int = 400) -> list[dict]:
    notes = visible_notes(db, user).order_by(Note.created_at.desc()).limit(limit).all()
    return [{"id": n.id, "title": n.title, "series": n.series, "edition": n.edition} for n in notes]


def _clean_questions(raw: list) -> list[Question]:
    out = []
    for q in raw or []:
        stem = str(q.get("stem", "")).strip()
        if not stem:
            continue
        if q.get("kind") == "descriptive":
            out.append(Question(kind="descriptive", style="concept", stem=stem,
                                explanation=str(q.get("explanation", ""))))
            continue
        opts = [str(o) for o in (q.get("options") or [])][:5]
        ai = q.get("answer_index")
        if len(opts) < 4 or not isinstance(ai, int) or not (0 <= ai < len(opts)):
            continue  # drop malformed MCQs rather than store a wrong answer key
        out.append(Question(kind="mcq", style=str(q.get("style", "fact"))[:20], stem=stem, options=opts,
                            answer_index=ai, explanation=str(q.get("explanation", ""))))
    return out


def _new_note(t: dict, owner: User, source: Source) -> Note:
    cat = t.get("category") if t.get("category") in CATEGORIES else "Banking & RBI"
    return Note(
        source_id=source.id, owner_id=owner.id, visibility=source.visibility,
        title=str(t.get("title", "Untitled"))[:255], one_liner=t.get("one_liner", ""),
        summary=t.get("summary", ""), key_points=list(t.get("key_points") or []),
        why_important=t.get("why_important", ""), how_asked=t.get("how_asked", ""),
        concepts=t.get("concepts", ""), static_gk=list(t.get("static_gk") or []), category=cat,
        syllabus=str(t.get("syllabus", ""))[:120], exams=list(t.get("exams") or []),
        source_links=[u for u in (t.get("source_links") or []) if str(u).startswith("http")],
        series=(t.get("series") or None), edition=(t.get("edition") or None),
        questions=_clean_questions(t.get("questions")),
    )


def apply_topics(db: Session, owner: User, source: Source, topics: list[dict]) -> int:
    added = 0
    for t in topics:
        rel = t.get("relation") or {}
        rtype = rel.get("type", "new")
        match = db.get(Note, rel["match_id"]) if isinstance(rel.get("match_id"), int) else None

        # Only touch a matched note the uploader can see; only change it if they own it or are admin.
        if match and not (match.visibility == "global" or match.owner_id == owner.id):
            match, rtype = None, "new"
        can_edit_match = bool(match) and (owner.role == "admin" or match.owner_id == owner.id)
        if match and rtype in ("same", "newer_edition") and not can_edit_match:
            rtype = "follow_up"  # a private upload never rewrites a shared note

        if rtype == "same" and match:
            seen = set(match.key_points or [])
            match.key_points = list(match.key_points or []) + [p for p in t.get("key_points", []) if p not in seen]
            # bring the topic back into today's revision for everyone who has studied it
            qids = [q.id for q in match.questions]
            if qids:
                db.query(Review).filter(Review.question_id.in_(qids)).update(
                    {"due": today_local()}, synchronize_session=False)
            continue

        note = _new_note(t, owner, source)
        db.add(note)
        db.flush()
        added += 1

        if match and rtype == "newer_edition":
            match.superseded_by_id = note.id
            for q in match.questions:
                q.active = False  # old edition never appears in tests again
            db.add(NoteLink(from_id=note.id, to_id=match.id, kind="edition",
                            changes=[str(c) for c in rel.get("changes") or []]))
        elif match and rtype == "follow_up":
            db.add(NoteLink(from_id=note.id, to_id=match.id, kind="follow_up"))
    source.topics_added += added
    return added


def story(db: Session, note: Note, user: User) -> dict:
    """Earlier and later linked notes, and 'what changed' for editions."""
    links_back = db.query(NoteLink).filter_by(from_id=note.id).all()
    links_fwd = db.query(NoteLink).filter_by(to_id=note.id).all()

    def brief(n: Note | None):
        if not n or not (n.visibility == "global" or n.owner_id == user.id):
            return None
        return {"id": n.id, "title": n.title, "edition": n.edition, "date": n.created_at.date().isoformat(),
                "replaced": n.superseded_by_id is not None}

    earlier = [dict(b, kind=l.kind, changes=l.changes) for l in links_back if (b := brief(db.get(Note, l.to_id)))]
    later = [dict(b, kind=l.kind) for l in links_fwd if (b := brief(db.get(Note, l.from_id)))]
    return {"earlier": earlier, "later": later}
