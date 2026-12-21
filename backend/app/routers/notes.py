from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import or_
from sqlalchemy.orm import Session

from .. import ai
from ..config import settings
from ..db import SessionLocal, get_db
from ..ingest import apply_topics, existing_for_matching, story, visible_notes
from ..models import Note, NoteRead, PointEvent, Source, User
from ..security import active_user

router = APIRouter(tags=["notes"])


def note_brief(n: Note, read_ids: set[int]) -> dict:
    return {"id": n.id, "title": n.title, "one_liner": n.one_liner, "category": n.category,
            "syllabus": n.syllabus, "exams": n.exams, "date": n.created_at.date().isoformat(),
            "shared": n.visibility == "global", "read": n.id in read_ids, "series": n.series,
            "edition": n.edition}


@router.get("/notes")
def list_notes(q: str = "", category: str = "", page: int = 0, user: User = Depends(active_user),
               db: Session = Depends(get_db)):
    query = visible_notes(db, user)
    if q:
        like = f"%{q[:80]}%"
        query = query.filter(or_(Note.title.ilike(like), Note.summary.ilike(like), Note.one_liner.ilike(like)))
    if category:
        query = query.filter(Note.category == category)
    notes = query.order_by(Note.created_at.desc()).offset(max(page, 0) * 30).limit(30).all()
    read_ids = {r.note_id for r in db.query(NoteRead).filter_by(user_id=user.id)}
    return [note_brief(n, read_ids) for n in notes]


def _get_visible(db: Session, user: User, note_id: int) -> Note:
    n = db.get(Note, note_id)
    if not n or not (n.visibility == "global" or n.owner_id == user.id):
        raise HTTPException(404, "Note not found.")
    return n


@router.get("/notes/{note_id}")
def get_note(note_id: int, user: User = Depends(active_user), db: Session = Depends(get_db)):
    n = _get_visible(db, user, note_id)
    read = db.query(NoteRead).filter_by(user_id=user.id, note_id=n.id).first() is not None
    return {**note_brief(n, {n.id} if read else set()), "summary": n.summary, "key_points": n.key_points,
            "why_important": n.why_important, "how_asked": n.how_asked, "concepts": n.concepts,
            "static_gk": n.static_gk, "source_links": n.source_links,
            "replaced_by": n.superseded_by_id, "story": story(db, n, user),
            "practice": [{"id": q.id, "stem": q.stem, "explanation": q.explanation}
                         for q in n.questions if q.kind == "descriptive" and q.active]}


@router.post("/notes/{note_id}/read")
def mark_read(note_id: int, user: User = Depends(active_user), db: Session = Depends(get_db)):
    n = _get_visible(db, user, note_id)
    if n.superseded_by_id:  # old editions don't earn points
        return {"points": 0}
    if db.query(NoteRead).filter_by(user_id=user.id, note_id=n.id).first():
        return {"points": 0}
    db.add(NoteRead(user_id=user.id, note_id=n.id))
    db.add(PointEvent(user_id=user.id, points=1, reason="read"))
    db.commit()
    return {"points": 1, "message": "Asset acquired: +1 point"}


# ---------- uploads ----------
def _process_pdf(source_id: int, pdf: bytes, owner_id: int) -> None:
    db = SessionLocal()
    try:
        source, owner = db.get(Source, source_id), db.get(User, owner_id)
        topics = ai.topics_from_pdf(pdf, existing_for_matching(db, owner))
        apply_topics(db, owner, source, topics)
        source.status = "done"
        db.commit()
    except Exception as e:  # noqa: BLE001 - show the user a readable failure
        db.rollback()
        source = db.get(Source, source_id)
        source.status, source.error = "failed", str(e)[:500]
        db.commit()
    finally:
        db.close()


@router.post("/sources/pdf")
async def upload_pdf(background: BackgroundTasks, file: UploadFile = File(...), share: bool = Form(False),
                     user: User = Depends(active_user), db: Session = Depends(get_db)):
    if user.role != "admin":
        since = datetime.now(timezone.utc) - timedelta(days=1)
        n = db.query(Source).filter(Source.owner_id == user.id, Source.created_at >= since).count()
        if n >= settings.daily_ai_upload_limit:
            raise HTTPException(429, f"Daily limit of {settings.daily_ai_upload_limit} PDFs reached.")
        share = False  # only the admin can publish notes to everyone
    data = await file.read(settings.max_upload_mb * 1024 * 1024 + 1)
    if len(data) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(413, f"PDF is larger than {settings.max_upload_mb} MB. Split it into parts.")
    if not data.startswith(b"%PDF-"):
        raise HTTPException(400, "That file is not a PDF.")
    src = Source(owner_id=user.id, kind="pdf", title=(file.filename or "Upload.pdf")[:255],
                 visibility="global" if share else "private")
    db.add(src)
    db.commit()
    background.add_task(_process_pdf, src.id, data, user.id)
    return {"id": src.id, "status": src.status}


@router.get("/sources")
def my_sources(user: User = Depends(active_user), db: Session = Depends(get_db)):
    rows = db.query(Source).filter_by(owner_id=user.id).order_by(Source.created_at.desc()).limit(50).all()
    return [{"id": s.id, "title": s.title, "kind": s.kind, "status": s.status, "error": s.error,
             "topics_added": s.topics_added, "shared": s.visibility == "global",
             "date": s.created_at.isoformat()} for s in rows]
