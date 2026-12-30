import pytest

from app import app, mark_quiz
from fakes import GOOD
from test_notes import saved  # noqa: F401 (a fixture: notes 1 and 2 are mine, 3 is demo's)

# In the fake note the correct answer to every question is option 1, shown as B.
ALL_RIGHT = {f"q{number}": "1" for number in range(5)}


@pytest.mark.parametrize("answers, score", [
    (ALL_RIGHT, 5),
    ({}, 0),
    ({**ALL_RIGHT, "q0": "0", "q4": "3"}, 3),
    ({"q0": "1"}, 1),
    ({"q0": "4", "q1": "-1", "q2": "x", "q3": "", "q9": "1"}, 0),
])
def test_scores(client, saved, answers, score):  # noqa: F811
    page = client.post("/notes/1/quiz", data=answers)
    assert page.status_code == 200 and f"You scored {score} out of 5." in page.text


def test_each_question_uses_its_own_answer():
    mcqs = [{**GOOD["mcqs"][0], "correct_index": number} for number in (0, 3, 2)]
    with app.test_request_context(method="POST", data={"q0": "0", "q1": "0"}) as context:
        results = mark_quiz(mcqs, context.request.form)
    assert results == [{"chosen": 0, "correct": True}, {"chosen": 0, "correct": False},
                       {"chosen": None, "correct": False}]


def test_results_explain_wrong_and_missing_answers(client, saved):  # noqa: F811
    page = client.post("/notes/1/quiz", data={"q0": "0"}).text
    assert "Your answer: A. a" in page and "<strong>B. b</strong>" in page
    assert page.count("Not answered") == 4


def test_answers_are_not_in_the_question_page(client, saved):  # noqa: F811
    page = client.get("/notes/1/quiz").text
    assert page.count('type="radio"') == 20
    assert "Correct answer" not in page and "<p>R</p>" not in page


def test_quiz_is_private(client, saved):  # noqa: F811
    assert client.get("/notes/3/quiz").status_code == 404
    assert client.post("/notes/3/quiz", data=ALL_RIGHT).status_code == 404
    client.post("/logout")
    assert client.get("/notes/1/quiz").location == "/login"


def test_each_question_has_a_clear_button_that_does_not_submit(client, saved):  # noqa: F811
    page = client.get("/notes/1/quiz").text
    assert page.count('type="button" class="quiet clear-choice"') == 5
    assert "quiz.js" in page and client.get("/quiz.js").status_code == 200
