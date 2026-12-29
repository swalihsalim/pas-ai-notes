import json
from datetime import timedelta

import pytest

import ai
import app as web
from app import app
from fakes import GOOD
from models import DailyUsage, Generation, Note, db, now
from test_notes import FORM, rows, saved, send  # noqa: F401 (some are fixtures)


def set_used(count, user_id=1, days_ago=0):
    with app.app_context():
        db.session.add(DailyUsage(user_id=user_id, count=count,
                                  day=now().date() - timedelta(days=days_ago)))
        db.session.commit()


def test_owner_gets_20_a_day(client, send, fake_ai):  # noqa: F811
    set_used(19)
    sent = fake_ai(json.dumps(GOOD))
    assert "1 of 20 notes left today" in client.get("/notes/new").text
    assert send().status_code == 302
    reply = send(text="Keep my text. " * 20)
    assert reply.status_code == 429 and "all 20 of today" in reply.text
    assert "Keep my text." in reply.text and "0 of 20 notes left" in reply.text
    assert len(sent) == 1 and rows(DailyUsage)[0].count == 20


def test_demo_gets_5_a_day(client, login, fake_ai):
    login("demo")
    sent = fake_ai(*[json.dumps(GOOD)] * 6)
    codes = [client.post("/notes/new", data=FORM).status_code for _ in range(6)]
    assert codes == [302] * 5 + [429] and len(sent) == 5


def test_limits_are_separate_and_restart_each_day(send, fake_ai):  # noqa: F811
    set_used(5, user_id=2)
    set_used(20, days_ago=1)
    fake_ai(json.dumps(GOOD))
    assert send().status_code == 302


def test_try_is_counted_before_the_ai_is_called(send, monkeypatch):  # noqa: F811
    seen = []

    def failing_ai(*args, **kwargs):
        seen.append(web.used_today(1))
        raise ai.AIError("timeout", "Too slow.")

    monkeypatch.setattr(ai, "generate_note", failing_ai)
    assert send().status_code == 503
    assert seen == [1] and rows(DailyUsage)[0].count == 1  # a failed try still counts


def test_a_retry_counts_once(send, fake_ai):  # noqa: F811
    fake_ai("bad", json.dumps(GOOD))
    assert send().status_code == 302 and rows(DailyUsage)[0].count == 1


def test_form_mistakes_are_not_counted(send, fake_ai):  # noqa: F811
    fake_ai()
    send(title="")
    assert rows(DailyUsage) == []


def test_usage_page(client, saved):  # noqa: F811
    with app.app_context():
        db.session.add_all([
            Generation(user_id=1, service="s", model="m", status="rate_limit", seconds=3,
                       input_tokens=1500, output_tokens=0),
            Generation(user_id=2, service="s", model="demo-model", status="ok")])
        db.session.commit()
    page = client.get("/usage").text
    assert "2 tries, 1 saved as notes. 1,500 tokens sent" in page
    assert "Failed: rate limit" in page and "Average time: 1.5" in page
    assert "demo-model" not in page and "<td>demo</td>" in page  # the owner sees demo's count


def test_usage_page_of_demo_and_visitors(client, login):
    assert client.get("/usage").location == "/login"
    login("demo")
    page = client.get("/usage").text
    assert "Nothing to show yet" in page and "<td>owner</td>" not in page


@pytest.mark.parametrize("path", ["/notes/3/print", "/notes/99/print"])
def test_print_page_is_private(client, saved, path):  # noqa: F811
    assert client.get(path).status_code == 404
    client.post("/logout")
    assert client.get(path).location == "/login"


def test_print_page_shows_all_answers(client, saved):  # noqa: F811
    page = client.get("/notes/1/print").text
    assert "<details" not in page and "Take the quiz" not in page
    assert page.count("<strong>B.</strong> R") == 5
    assert "AI-generated. Check against your textbook." in page
