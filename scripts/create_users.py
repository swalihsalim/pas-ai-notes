"""Create the tables and the two accounts, or change their passwords.

Run: python -m scripts.create_users
"""
import sys
from getpass import getpass

from werkzeug.security import generate_password_hash

from app import app
from models import User, db

ACCOUNTS = {"owner": 20, "demo": 5}  # name (also the role): notes allowed per day
MIN_LENGTH = 10


def save_user(name, password):
    """Add the account, or update it if it already exists."""
    user = db.session.execute(db.select(User).filter_by(username=name)).scalar()
    if user is None:
        user = User(username=name)
        db.session.add(user)
    user.role = name
    user.daily_limit = ACCOUNTS[name]
    user.password_hash = generate_password_hash(password)
    db.session.commit()


def ask_password(name):
    while True:
        password = getpass(f"Password for '{name}' (typing stays hidden, Enter to skip): ")
        if not password:
            return None
        if len(password) < MIN_LENGTH:
            print(f"Use at least {MIN_LENGTH} characters.")
        elif password != getpass("Type it again: "):
            print("The two did not match.")
        else:
            return password


def main():
    with app.app_context():
        db.create_all()  # adds missing tables and leaves existing ones alone
        print(f"Database: {db.engine.url.get_backend_name()}")
        for name in ACCOUNTS:
            password = ask_password(name)
            if password:
                save_user(name, password)
                print(f"Saved '{name}'.")
            else:
                print(f"Skipped '{name}'.")


if __name__ == "__main__":
    sys.exit(main())
