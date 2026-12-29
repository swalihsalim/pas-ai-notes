import json

import pytest

import config
from fakes import GOOD
from scripts import compare_models as compare

A, B = "nvidia/model-a", "nvidia/model-b"


@pytest.fixture
def folder(tmp_path, monkeypatch):
    monkeypatch.setattr(compare, "FOLDER", tmp_path)
    monkeypatch.setattr(config, "AI_MODEL", "test-model")  # put back after each test
    (tmp_path / "texts").mkdir()
    for name in ("one", "two"):
        (tmp_path / "texts" / f"{name}.txt").write_text("Study text.", encoding="utf-8")
    return tmp_path


def test_every_text_goes_to_both_models(folder, fake_ai):
    good = json.dumps(GOOD)
    sent = fake_ai(good, "bad", good, "bad", "bad", good)
    compare.run([A, B])
    assert [request["model"] for request in sent] == [A, A, A, B, B, B]
    rows = compare.read_rows()
    assert [row["status"] for row in rows] == ["ok", "ok", "invalid_reply", "ok"]
    assert [row["valid_first_try"] for row in rows] == ["yes", "no", "no", "yes"]
    assert (folder / "notes" / "one - model-a.md").exists()


def test_scores_survive_a_second_run(folder, fake_ai):
    fake_ai(json.dumps(GOOD), json.dumps(GOOD))
    compare.run([A])
    rows = compare.read_rows()
    rows[0].update(accuracy_1_to_5="4", coverage_1_to_5="5", invented_facts="1")
    rows[1].update(accuracy_1_to_5="5", coverage_1_to_5="4", invented_facts="0")
    compare.save_rows(rows)
    assert fake_ai() == []
    compare.run([A])  # would fail if it asked the AI again
    assert compare.read_rows() == rows
    assert "| 2 | 2 | 2 | 0.0 | 4.5 | 4.5 | 1 in 2 scored notes |" in compare.make_table(rows)


def test_missing_scores_are_not_counted_as_zero(folder, fake_ai):
    fake_ai(json.dumps(GOOD), json.dumps(GOOD))
    compare.run([A])
    assert "| none yet | none yet | 0 in 0 scored notes |" in compare.make_table(compare.read_rows())
