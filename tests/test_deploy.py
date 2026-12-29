"""Checks on the settings used online."""
import json
import runpy
from pathlib import Path

import pytest

import config
from app import app

ROOT = Path(config.__file__).parent


def test_vercel_waits_longer_than_two_ai_calls():
    settings = json.loads((ROOT / "vercel.json").read_text())
    assert settings["functions"]["app.py"]["maxDuration"] > 2 * config.AI_TIMEOUT_SECONDS


def test_vercel_refuses_to_start_without_a_database(monkeypatch):
    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setenv("DATABASE_URL", "")
    with pytest.raises(RuntimeError, match="DATABASE_URL is missing"):
        runpy.run_path(str(ROOT / "config.py"))


def test_neon_address_gets_the_right_driver(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgres://me:pw@host/db?sslmode=require")
    settings = runpy.run_path(str(ROOT / "config.py"))
    assert settings["DATABASE_URL"] == "postgresql+psycopg://me:pw@host/db?sslmode=require"


def test_unexpected_errors_show_a_friendly_page(client, monkeypatch):
    def broken(*_args, **_values):
        raise RuntimeError("secret detail")
    monkeypatch.setitem(app.view_functions, "home", broken)
    monkeypatch.setitem(app.config, "PROPAGATE_EXCEPTIONS", False)
    reply = client.get("/")
    assert reply.status_code == 500 and "secret detail" not in reply.text


def test_private_files_are_ignored_by_git():
    ignored = (ROOT / ".gitignore").read_text().split()
    assert {".env", "*.db", "report/"} <= set(ignored)
