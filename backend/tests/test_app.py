import os
from datetime import date

os.environ["DATABASE_URL"] = "sqlite:///./test_rbi.db"
os.environ["ENABLE_JOBS"] = "false"
os.environ["JWT_SECRET"] = "test-secret-" + "x" * 40
if os.path.exists("test_rbi.db"):
    os.remove("test_rbi.db")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import ai  # noqa: E402
from app.db import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Note, User  # noqa: E402
from app.security import hash_password  # noqa: E402
from app.srs import next_interval  # noqa: E402

PDF = b"%PDF-1.4 fake"


def topic(title, series=None, edition=None, relation=None, kp=None):
    mcq = lambda i: {"kind": "mcq", "style": "fact", "stem": f"{title} Q{i}?",  # noqa: E731
                     "options": ["a", "b", "c", "d", "e"], "answer_index": 1, "explanation": "b"}
    return {"title": title, "one_liner": f"{title} in one line", "summary": "s", "key_points": kp or ["k1"],
            "category": "Banking & RBI", "series": series, "edition": edition,
            "relation": relation or {"type": "new", "match_id": None, "changes": []},
            "questions": [mcq(1), mcq(2), mcq(3), mcq(4),
                          {"kind": "descriptive", "stem": "Explain", "explanation": "points"},
                          {"kind": "mcq", "stem": "broken", "options": ["x"], "answer_index": 3}]}


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        db = SessionLocal()
        db.add(User(username="owner", password_hash=hash_password("Owner12345"), role="admin"))
        db.commit()
        db.close()
        yield c


def login(c, u, p):
    r = c.post("/auth/login", json={"username": u, "password": p})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["access_token"]}


def test_srs_intervals():
    assert [next_interval(s, True, date(2027, 1, 1), None) for s in (1, 2, 3, 4, 5, 9)] == [1, 3, 7, 15, 30, 30]
    assert next_interval(0, False, date(2027, 1, 1), None) == 1
    assert next_interval(5, True, date(2027, 1, 1), date(2027, 3, 2)) == 20  # 60 days left
    assert next_interval(5, True, date(2027, 1, 1), date(2027, 1, 16)) == 5  # 15 days left


def test_signup_rules(client):
    assert client.post("/auth/signup", json={"username": "ravi", "password": "short", "accept_terms": True}).status_code == 400
    assert client.post("/auth/signup", json={"username": "ravi", "password": "Ravi12345x", "accept_terms": False}).status_code == 400
    r = client.post("/auth/signup", json={"username": "ravi", "password": "Ravi12345x", "accept_terms": True})
    assert r.status_code == 200
    assert client.post("/auth/signup", json={"username": "RAVI", "password": "Ravi12345x", "accept_terms": True}).status_code == 409


def test_lockout(client):
    client.post("/auth/signup", json={"username": "sita", "password": "Sita12345x", "accept_terms": True})
    for _ in range(5):
        assert client.post("/auth/login", json={"username": "sita", "password": "wrong"}).status_code == 401
    assert client.post("/auth/login", json={"username": "sita", "password": "Sita12345x"}).status_code == 429


def test_upload_link_and_privacy(client, monkeypatch):
    owner = login(client, "owner", "Owner12345")
    ravi = login(client, "ravi", "Ravi12345x")
    monkeypatch.setattr(ai, "topics_from_pdf", lambda pdf, ex: [topic("FSR June", "FSR", "June 2026")])
    r = client.post("/sources/pdf", headers=owner, files={"file": ("a.pdf", PDF)}, data={"share": "true"})
    assert r.status_code == 200
    notes = client.get("/notes", headers=ravi).json()
    assert [n["title"] for n in notes] == ["FSR June"]
    old_id = notes[0]["id"]
    db = SessionLocal()
    assert len([q for q in db.get(Note, old_id).questions]) == 5  # malformed MCQ dropped
    db.close()

    # private upload by a member claiming a newer edition must NOT replace the shared note
    monkeypatch.setattr(ai, "topics_from_pdf", lambda pdf, ex: [topic(
        "FSR Dec (ravi)", "FSR", "Dec 2026", {"type": "newer_edition", "match_id": old_id, "changes": ["x"]})])
    client.post("/sources/pdf", headers=ravi, files={"file": ("b.pdf", PDF)}, data={"share": "true"})
    titles = {n["title"] for n in client.get("/notes", headers=owner).json()}
    assert "FSR June" in titles and "FSR Dec (ravi)" not in titles  # owner can't see ravi's private note
    assert {"FSR June", "FSR Dec (ravi)"} <= {n["title"] for n in client.get("/notes", headers=ravi).json()}

    # admin newer edition replaces the old one and links it
    monkeypatch.setattr(ai, "topics_from_pdf", lambda pdf, ex: [topic(
        "FSR Dec", "FSR", "Dec 2026", {"type": "newer_edition", "match_id": old_id, "changes": ["GNPA 2.3% -> 2.1%"]})])
    client.post("/sources/pdf", headers=owner, files={"file": ("c.pdf", PDF)}, data={"share": "true"})
    titles = [n["title"] for n in client.get("/notes", headers=owner).json()]
    assert "FSR June" not in titles and "FSR Dec" in titles
    new_id = next(n["id"] for n in client.get("/notes", headers=owner).json() if n["title"] == "FSR Dec")
    story = client.get(f"/notes/{new_id}", headers=owner).json()["story"]
    assert story["earlier"][0]["changes"] == ["GNPA 2.3% -> 2.1%"]


def test_not_pdf_rejected(client):
    owner = login(client, "owner", "Owner12345")
    assert client.post("/sources/pdf", headers=owner, files={"file": ("x.pdf", b"hello")}).status_code == 400


def test_test_flow_and_leaderboard(client):
    ravi = login(client, "ravi", "Ravi12345x")
    r = client.post("/tests/start", headers=ravi, json={"kind": "daily"}).json()
    assert all("answer_index" not in q for q in r["questions"])  # answers never leak
    qs = r["questions"]
    answers = {str(q["id"]): 1 for q in qs}  # all right
    wrong_id = str(qs[0]["id"])
    answers[wrong_id] = 0
    res = client.post(f"/tests/{r['attempt_id']}/submit", headers=ravi, json={"answers": answers}).json()
    assert res["correct"] == len(qs) - 1 and res["wrong"] == 1
    assert res["score"] == len(qs) - 1 - 0.25
    assert client.post(f"/tests/{r['attempt_id']}/submit", headers=ravi, json={"answers": {}}).status_code == 409
    lb = client.get("/leaderboard?period=today", headers=ravi).json()
    assert lb["me"]["points"] == 2 * (len(qs) - 1)


def test_admin_controls(client):
    owner = login(client, "owner", "Owner12345")
    ravi = login(client, "ravi", "Ravi12345x")
    assert client.get("/admin/users", headers=ravi).status_code == 403
    users = client.get("/admin/users", headers=owner).json()
    assert all("password" not in str(k) for u in users for k in u)
    rid = next(u["id"] for u in users if u["username"] == "ravi")
    tmp = client.post(f"/admin/users/{rid}/reset-password", headers=owner).json()["temporary_password"]
    assert client.get("/notes", headers=ravi).status_code == 401  # old sessions revoked
    t = client.post("/auth/login", json={"username": "ravi", "password": tmp}).json()
    h = {"Authorization": "Bearer " + t["access_token"]}
    assert t["must_change_password"] and client.get("/notes", headers=h).status_code == 403
    t2 = client.post("/auth/change-password", headers=h, json={"current_password": tmp, "new_password": "NewPass123"}).json()
    assert client.get("/notes", headers={"Authorization": "Bearer " + t2["access_token"]}).status_code == 200
    client.post(f"/admin/users/{rid}/lock", headers=owner)
    assert client.post("/auth/login", json={"username": "ravi", "password": "NewPass123"}).status_code == 403


def test_delete_account(client):
    from app.security import _hits
    _hits.clear()
    client.post("/auth/signup", json={"username": "gone", "password": "Gone12345x", "accept_terms": True})
    h = login(client, "gone", "Gone12345x")
    assert client.request("DELETE", "/me", headers=h, json={"password": "Gone12345x"}).status_code == 200
    assert client.post("/auth/login", json={"username": "gone", "password": "Gone12345x"}).status_code == 401
    assert client.get("/account/delete").status_code == 200
