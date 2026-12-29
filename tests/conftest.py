"""Test settings. They are set before the app loads, so the real .env is never used."""
import os
from types import SimpleNamespace

os.environ.update(SECRET_KEY="test", DATABASE_URL="sqlite:///:memory:",
                  AI_BASE_URL="https://ai.test/v1", AI_MODEL="test-model",
                  AI_API_KEY="test-key", AI_THINKING="off")
os.environ.pop("VERCEL", None)

import pytest
from werkzeug.security import generate_password_hash

import ai
from app import app
from models import User, db

PASSWORD = "test-password"
# Real hashes are slow on purpose. One round keeps the tests quick.
QUICK_HASH = generate_password_hash(PASSWORD, method="pbkdf2:sha256:1")


@pytest.fixture
def client(monkeypatch):
    """A fake browser with an empty database and two accounts."""
    monkeypatch.setitem(app.config, "WTF_CSRF_ENABLED", False)  # has its own test
    with app.app_context():
        db.create_all()
        for name, limit in ("owner", 20), ("demo", 5):
            db.session.add(User(username=name, role=name, daily_limit=limit,
                                password_hash=QUICK_HASH))
        db.session.commit()
    yield app.test_client()
    with app.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture
def login(client):
    def do(username="owner", password=PASSWORD, address="1.1.1.1"):
        return client.post("/login", data={"username": username, "password": password},
                           environ_base={"REMOTE_ADDR": address})
    return do


@pytest.fixture
def fake_ai(monkeypatch):
    """Call fake_ai(reply, ...) to queue replies. Returns the list of requests sent."""
    def start(*replies):
        queue, sent = list(replies), []

        def create(**request):
            sent.append(request)
            reply = queue.pop(0)
            if isinstance(reply, Exception):
                raise reply
            text, finish = reply if isinstance(reply, tuple) else (reply, "stop")
            return SimpleNamespace(
                choices=[SimpleNamespace(message=SimpleNamespace(content=text), finish_reason=finish)],
                usage=SimpleNamespace(prompt_tokens=10, completion_tokens=20,
                                      completion_tokens_details=None))

        completions = SimpleNamespace(create=create)
        monkeypatch.setattr(ai, "make_client",
                            lambda: SimpleNamespace(chat=SimpleNamespace(completions=completions)))
        return sent

    return start
