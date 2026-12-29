from app import SAMPLE, app
from models import db
from schemas import Note, check_pages


def test_sample_passes_the_same_checks_as_a_real_note():
    note = Note.model_validate(SAMPLE["content"])
    check_pages(note, len(SAMPLE["source_pages"]))


def test_sample_formulas_come_from_the_source():
    source = " ".join(SAMPLE["source_pages"])
    assert all(item["content"] in source for item in SAMPLE["content"]["formulas_or_code"])


def test_visitors_see_the_whole_sample_without_ai_or_login(client, fake_ai):
    sent = fake_ai()
    page = client.get("/").text
    for heading in ("Summary", "Key points", "Explanation", "Definitions", "Formulas and code",
                    "Likely exam questions", "Multiple-choice questions", "Missing or unclear"):
        assert f"<h2>{heading}" in page
    assert "AI-generated. Check against your textbook." in page
    assert 'href="/sample/quiz"' in page and sent == []


def test_visitors_can_take_the_sample_quiz(client, fake_ai):
    sent = fake_ai()
    assert client.get("/sample/quiz").text.count('type="radio"') == 20
    answers = {f"q{n}": mcq["correct_index"] for n, mcq in enumerate(SAMPLE["content"]["mcqs"])}
    assert "You scored 5 out of 5." in client.post("/sample/quiz", data=answers).text
    assert "You scored 0 out of 5." in client.post("/sample/quiz").text
    assert sent == []


def test_public_pages_work_without_the_database(client):
    with app.app_context():
        db.drop_all()
    assert client.get("/").status_code == 200
    assert client.get("/sample/quiz").status_code == 200


def test_homepage_buttons_after_login(client, login):
    login()
    assert "Open my notes" in client.get("/").text
