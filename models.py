"""Database tables. The same code works with SQLite (my PC) and Postgres (online)."""
import sqlite3
from datetime import datetime, timezone

from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import event
from sqlalchemy.engine import Engine

db = SQLAlchemy()


def now():
    """Current UTC time, stored without a timezone because SQLite can't keep one."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


@event.listens_for(Engine, "connect")
def check_foreign_keys(connection, _record):
    """SQLite ignores links between tables unless told not to. Postgres always checks."""
    if isinstance(connection, sqlite3.Connection):
        connection.execute("PRAGMA foreign_keys = ON")


class User(db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)  # never the password itself
    role = db.Column(db.String(20), nullable=False)  # "owner" or "demo"
    daily_limit = db.Column(db.Integer, nullable=False)


class Note(db.Model):
    __tablename__ = "notes"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.ForeignKey("users.id"), nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False)
    subject = db.Column(db.String(100), nullable=False)
    style = db.Column(db.String(30), nullable=False)
    level = db.Column(db.String(30), nullable=False)
    source_type = db.Column(db.String(10), nullable=False)  # "text" or "pdf"
    page_count = db.Column(db.Integer, nullable=False, default=0)
    content = db.Column(db.JSON, nullable=False)  # the checked note from schemas.py
    created_at = db.Column(db.DateTime, nullable=False, default=now)


class DailyUsage(db.Model):
    """One row per user per day, so the daily limit is easy to check."""
    __tablename__ = "daily_usage"
    user_id = db.Column(db.ForeignKey("users.id"), primary_key=True)
    day = db.Column(db.Date, primary_key=True)
    count = db.Column(db.Integer, nullable=False, default=0)


class Generation(db.Model):
    """A record of each AI generation, for the usage page."""
    __tablename__ = "generations"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.ForeignKey("users.id"), nullable=False, index=True)
    note_id = db.Column(db.ForeignKey("notes.id", ondelete="SET NULL"))  # kept if the note goes
    service = db.Column(db.String(100), nullable=False)
    model = db.Column(db.String(150), nullable=False)
    status = db.Column(db.String(30), nullable=False)  # "ok" or the kind of AIError
    seconds = db.Column(db.Float, nullable=False, default=0)
    input_tokens = db.Column(db.Integer, nullable=False, default=0)
    output_tokens = db.Column(db.Integer, nullable=False, default=0)
    reasoning_tokens = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, nullable=False, default=now)


class LoginAttempt(db.Model):
    __tablename__ = "login_attempts"
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), nullable=False)
    ip_address = db.Column(db.String(45), nullable=False)
    attempted_at = db.Column(db.DateTime, nullable=False, default=now, index=True)
