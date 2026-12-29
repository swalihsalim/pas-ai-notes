import json

import pytest

import config
from app import app
from fakes import GOOD, changed
from models import Generation, Note, db

FORM = {"title": "Stacks", "subject": "Data Structures", "style": "Detailed",
        "level": "Beginner", "text": "A stack is last in, first out. " * 10}


@pytest.fixture
def send(client, login):
    """Log in as owner. Then send(field=value) submits the form with changes."""
    login()
    return lambda **changes: client.post("/notes/new", data={**FORM, **changes},
                                         content_type="multipart/form-data")


def rows(table):
    with app.app_context():
        return db.session.scalars(db.select(table)).all()


def test_pages_need_login(client, fake_ai):
    sent = fake_ai()
    assert client.get("/notes/new").location == "/login"
    assert client.post("/notes/new", data=FORM).location == "/login"
    assert client.get("/notes/1").location == "/login"
    assert sent == []


def test_text_becomes_a_saved_note(client, send, fake_ai):
    sent = fake_ai(json.dumps(GOOD))
    page = client.get(send().location)
    assert b"AI-generated. Check against your textbook." in page.data
    assert b"Stacks" in client.get("/notes").data
    assert FORM["text"].strip() in sent[0]["messages"][1]["content"]

    note, record = rows(Note)[0], rows(Generation)[0]
    assert note.content == GOOD and note.user_id == 1
    assert (record.status, record.note_id, record.input_tokens, record.output_tokens,
            record.service, record.model) == ("ok", note.id, 10, 20, "ai.test", "test-model")


def test_other_users_cannot_open_my_note(client, send, login, fake_ai):
    fake_ai(json.dumps(GOOD))
    address = send().location
    client.post("/logout")
    login("demo")
    assert client.get(address).status_code == 404
    assert b"Stacks" not in client.get("/notes").data


def test_failed_note_is_not_saved_but_is_recorded(send, fake_ai):
    fake_ai("bad", "bad")
    reply = send(text="Keep my text. " * 20)
    assert reply.status_code == 503 and b"did not return a complete note" in reply.data
    assert b"Keep my text." in reply.data  # nothing to type again
    assert rows(Note) == []
    assert (rows(Generation)[0].status, rows(Generation)[0].note_id) == ("invalid_reply", None)


@pytest.mark.parametrize("changes, message", [
    ({"title": "  "}, b"Enter a title"), ({"title": "x" * 201}, b"Enter a title"),
    ({"subject": ""}, b"Enter a subject"), ({"style": "Funny"}, b"Choose a note style"),
    ({"level": "Expert"}, b"Choose a note style"), ({"text": "short"}, b"Paste at least"),
    ({"text": "x" * (config.MAX_INPUT_CHARS + 1)}, b"60,001 characters"),
])
def test_bad_forms_never_reach_the_ai(send, fake_ai, changes, message):
    sent = fake_ai()
    reply = send(**changes)
    assert reply.status_code == 400 and message in reply.data
    assert sent == [] and rows(Generation) == []


def test_longest_text_is_not_cut(send, fake_ai):
    sent = fake_ai(json.dumps(GOOD))
    text = "മ" * config.MAX_INPUT_CHARS  # letters that take 3 bytes each
    assert send(text=text).status_code == 302
    assert text in sent[0]["messages"][1]["content"]


def test_huge_request_is_refused(send, fake_ai):
    sent = fake_ai()
    assert send(text="x" * 1_000_000).status_code == 413 and sent == []


def test_line_ends_are_counted_once(send, fake_ai):
    fake_ai(json.dumps(GOOD))
    assert send(text="a\r\n" * (config.MAX_INPUT_CHARS // 2)).status_code == 302


def test_ai_output_is_shown_as_text(client, send, fake_ai):
    fake_ai(changed(summary="<script>alert(1)</script>"))
    page = client.get(send().location).data
    assert b"<script>alert" not in page and b"&lt;script&gt;alert" in page


def test_form_names_the_ai_service(client, login):
    login()
    assert b"ai.test" in client.get("/notes/new").data


@pytest.fixture
def saved(client, login):
    """Put three notes in the database: two for owner, one for demo. Log in as owner."""
    with app.app_context():
        for user_id, title, subject in ((1, "Stacks 100%", "Data Structures"),
                                        (1, "Joins", "Databases"), (2, "Secret", "Databases")):
            db.session.add(Note(user_id=user_id, title=title, subject=subject, style="Detailed",
                                level="Beginner", source_type="text", content=GOOD))
            db.session.flush()
        db.session.add(Generation(user_id=1, note_id=1, service="s", model="m", status="ok"))
        db.session.commit()
    login()


@pytest.mark.parametrize("search, found", [
    ("", {"Stacks", "Joins"}), ("stack", {"Stacks"}), ("DATABASES", {"Joins"}),
    ("data", {"Stacks", "Joins"}), ("%", {"Stacks"}), ("_", set()), ("secret", set()),
    ("  joins ", {"Joins"}), ("' OR 1=1 --", set()), ("\x00", {"Stacks", "Joins"})])
def test_search_titles_and_subjects(client, saved, search, found):
    page = client.get("/notes", query_string={"q": search}).text
    assert {name for name in ("Stacks", "Joins", "Secret") if f">{name}" in page} == found
    assert ("No notes match" in page) == (not found)


def test_rename(client, saved):
    page = client.post("/notes/1/rename", data={"title": " Queues "}, follow_redirects=True)
    assert b"Note renamed." in page.data and rows(Note)[0].title == "Queues"


@pytest.mark.parametrize("title", ["", "   ", "x" * 201])
def test_bad_new_title_changes_nothing(client, saved, title):
    page = client.post("/notes/1/rename", data={"title": title}, follow_redirects=True)
    assert b"Enter a title" in page.data and rows(Note)[0].title == "Stacks 100%"


def test_delete_removes_the_note_but_keeps_its_usage_record(client, saved):
    page = client.post("/notes/1/delete", follow_redirects=True)
    assert b"Deleted" in page.data
    assert client.get("/notes/1").status_code == 404
    assert [note.id for note in rows(Note)] == [2, 3]
    assert rows(Generation)[0].note_id is None


def test_cannot_change_another_users_note(client, saved):
    assert client.post("/notes/3/rename", data={"title": "Mine"}).status_code == 404
    assert client.post("/notes/3/delete").status_code == 404
    assert rows(Note)[2].title == "Secret"


def test_changes_need_login_and_a_form(client, saved, monkeypatch):
    assert client.get("/notes/1/delete").status_code in (404, 405)  # a link can't delete
    monkeypatch.setitem(app.config, "WTF_CSRF_ENABLED", True)
    assert client.post("/notes/1/delete").status_code == 400
    monkeypatch.setitem(app.config, "WTF_CSRF_ENABLED", False)
    client.post("/logout")
    assert client.post("/notes/1/delete").location == "/login"
    assert client.post("/notes/1/rename", data={"title": "x"}).location == "/login"
    assert len(rows(Note)) == 3
