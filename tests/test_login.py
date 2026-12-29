from datetime import timedelta

import pytest
from sqlalchemy.exc import IntegrityError

from app import app
from models import LoginAttempt, Note, User, db
from scripts.create_users import save_user


def test_public_and_private_pages(client):
    assert client.get("/").status_code == 200
    assert client.get("/style.css").status_code == 200
    assert client.get("/nothing").status_code == 404
    assert client.get("/notes").location == "/login"


def test_login_and_logout(client, login):
    assert login().location == "/notes"
    page = client.get("/notes")
    assert b"No notes yet" in page.data and page.headers["Cache-Control"] == "no-store"
    assert client.get("/login").location == "/notes"
    assert client.get("/logout").status_code in (404, 405)  # a link can't log you out
    client.post("/logout")
    assert client.get("/notes").location == "/login"


def test_username_ignores_case_and_spaces(login):
    assert login(" Owner ").status_code == 302


@pytest.mark.parametrize("username, password", [
    ("owner", "wrong"), ("nobody", "wrong"), ("", ""), ("x" * 500, "wrong"), ("a\x00b", "wrong")])
def test_failed_logins_look_the_same(client, login, username, password):
    reply = login(username, password)
    assert reply.status_code == 401 and b"Wrong username or password." in reply.data
    assert client.get("/notes").location == "/login"


def test_sixth_try_is_blocked_even_with_the_right_password(login):
    for _ in range(5):
        assert login(password="wrong").status_code == 401
    assert login().status_code == 429
    assert login("demo").status_code == 302  # the other account still works


def test_another_address_is_not_blocked(login):
    for _ in range(6):
        login(password="wrong")
    assert login(address="2.2.2.2").status_code == 302


def test_trying_many_usernames_is_blocked(login):
    for number in range(20):
        assert login(f"user{number}", "wrong").status_code == 401
    assert login("user20", "wrong").status_code == 429


def test_block_ends_after_15_minutes(login):
    for _ in range(6):
        login(password="wrong")
    with app.app_context():
        for attempt in db.session.scalars(db.select(LoginAttempt)):
            attempt.attempted_at -= timedelta(minutes=16)
        db.session.commit()
    assert login().status_code == 302


def test_good_login_resets_the_count(client, login):
    for _ in range(3):
        for _ in range(4):
            login(password="wrong")
        assert login().status_code == 302
        client.post("/logout")


def test_forms_need_a_csrf_token(client, login, monkeypatch):
    monkeypatch.setitem(app.config, "WTF_CSRF_ENABLED", True)
    reply = login()
    assert reply.status_code == 400 and b"form has expired" in reply.data
    assert client.post("/logout").status_code == 400


def test_username_is_shown_as_text_not_html(login):
    page = login("<script>alert(1)</script>", "wrong").data
    assert b"<script>alert" not in page and b"&lt;script&gt;" in page


def test_setup_script_hashes_and_updates(client, login):
    with app.app_context():
        save_user("owner", "a-new-password")
        users = {user.username: user for user in db.session.scalars(db.select(User))}
        assert (users["owner"].daily_limit, users["demo"].daily_limit) == (20, 5)
        assert "a-new-password" not in users["owner"].password_hash
    assert login().status_code == 401
    assert login(password="a-new-password").status_code == 302


def test_a_note_must_belong_to_a_real_user(client):
    with app.app_context():
        db.session.add(Note(user_id=999, title="T", subject="S", style="Detailed",
                            level="Beginner", source_type="text", content={}))
        with pytest.raises(IntegrityError):
            db.session.commit()
