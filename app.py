"""The web app: pages, forms and login. Vercel looks for `app` in this file."""
import json
from datetime import timedelta
from functools import wraps
from pathlib import Path

from flask import Flask, abort, flash, g, redirect, render_template, request, session, url_for
from flask_wtf.csrf import CSRFError, CSRFProtect
from sqlalchemy.exc import IntegrityError
from werkzeug.middleware.proxy_fix import ProxyFix
from werkzeug.security import check_password_hash, generate_password_hash

import ai
import config
from export import to_markdown
from models import DailyUsage, Generation, LoginAttempt, Note, User, db, now
from pdf_reader import PdfError, read_pdf

LOGIN_WINDOW = timedelta(minutes=15)
MAX_TRIES_PER_USERNAME = 5  # from one internet address
MAX_TRIES_PER_ADDRESS = 20  # for all usernames together

app = Flask(__name__, static_folder="public", static_url_path="")
app.config.update(
    SECRET_KEY=config.SECRET_KEY,
    MAX_CONTENT_LENGTH=config.MAX_REQUEST_BYTES,
    SQLALCHEMY_DATABASE_URI=config.DATABASE_URL,
    SQLALCHEMY_ENGINE_OPTIONS={"pool_pre_ping": True},  # reconnect if Neon went to sleep
    SESSION_COOKIE_HTTPONLY=True,          # JavaScript can't read the login cookie
    SESSION_COOKIE_SAMESITE="Lax",         # other sites can't send it with their forms
    SESSION_COOKIE_SECURE=config.ON_VERCEL,  # HTTPS only when online
    WTF_CSRF_TIME_LIMIT=None,              # forms keep working in long study sessions
)
if config.ON_VERCEL:
    # Vercel sits in front of the app. This gives us the visitor's real address.
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

db.init_app(app)
CSRFProtect(app)  # every POST form must carry our secret token

# Checked when the username doesn't exist, so both failures take the same time.
DUMMY_HASH = generate_password_hash("not a real password")


# The public sample. It is read from a file, so visitors use neither the AI nor the database.
SAMPLE = json.loads(Path(__file__).with_name("sample_note.json").read_text(encoding="utf-8"))


@app.before_request
def load_user():
    user_id = session.get("user_id")
    g.user = db.session.get(User, user_id) if user_id else None


def login_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if g.user is None:
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapper


@app.after_request
def add_safety_headers(response):
    # Only our own files may run, so injected scripts are blocked.
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'")
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "same-origin"
    if g.get("user"):
        response.headers["Cache-Control"] = "no-store"  # don't keep private pages after logout
    return response


@app.get("/")
def home():
    return render_template("home.html", note=SAMPLE, quiz_url=url_for("sample_quiz"))


@app.route("/sample/quiz", methods=["GET", "POST"])
def sample_quiz():
    return quiz_page(SAMPLE["title"], SAMPLE["content"]["mcqs"], url_for("home", _anchor="sample"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if g.user:
        return redirect(url_for("notes"))
    if request.method == "GET":
        return render_template("login.html")

    # Postgres can't store the \x00 character, and usernames are at most 80 long.
    username = request.form.get("username", "").replace("\x00", "").strip().lower()[:80]
    password = request.form.get("password", "")
    if too_many_tries(username, request.remote_addr or "unknown"):
        return render_template("login.html", username=username,
                               error="Too many tries. Please wait 15 minutes."), 429

    user = db.session.execute(db.select(User).filter_by(username=username)).scalar()
    password_ok = check_password_hash(user.password_hash if user else DUMMY_HASH, password)
    if not user or not password_ok:
        # Same message for both, so nobody learns which usernames exist.
        return render_template("login.html", username=username,
                               error="Wrong username or password."), 401

    db.session.execute(db.delete(LoginAttempt).filter_by(
        username=username, ip_address=request.remote_addr or "unknown"))
    db.session.commit()
    session.clear()  # start a fresh session for the logged-in user
    session["user_id"] = user.id
    return redirect(url_for("notes"))


def too_many_tries(username, address):
    """Save this try first, then count, so quick repeated tries can't slip through."""
    start = now() - LOGIN_WINDOW
    db.session.execute(db.delete(LoginAttempt).where(LoginAttempt.attempted_at < start))
    db.session.add(LoginAttempt(username=username, ip_address=address))
    db.session.commit()

    from_address = db.select(db.func.count()).select_from(LoginAttempt).where(
        LoginAttempt.ip_address == address, LoginAttempt.attempted_at >= start)
    for_username = from_address.where(LoginAttempt.username == username)
    return (db.session.scalar(for_username) > MAX_TRIES_PER_USERNAME
            or db.session.scalar(from_address) > MAX_TRIES_PER_ADDRESS)


@app.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))


@app.get("/notes")
@login_required
def notes():
    search = clean(request.args.get("q", ""))[:200]
    query = (db.select(Note).filter_by(user_id=g.user.id).order_by(Note.id.desc())
             .options(db.defer(Note.content)))  # the list doesn't need the long part
    if search:
        # autoescape makes % and _ ordinary characters instead of wildcards.
        query = query.where(Note.title.icontains(search, autoescape=True)
                            | Note.subject.icontains(search, autoescape=True))
    return render_template("notes.html", notes=db.session.scalars(query).all(), search=search)


@app.route("/notes/new", methods=["GET", "POST"])
@login_required
def new_note():
    if request.method == "GET":
        return show_form({})
    form = read_form()
    files = [file for file in request.files.getlist("pdf") if file.filename]
    problem = check_form(form, files)
    if problem:
        return show_form(form, problem), 400

    user_id, limit = g.user.id, g.user.daily_limit
    db.session.close()  # give the database connection back during the long AI call
    try:
        pages = read_pdf(files[0].read()) if files else [form["text"]]
        if not take_one_generation(user_id, limit):
            return show_form(form, f"You have used all {limit} of today's notes. "
                                   "The count starts again at midnight UTC."), 429
        note, usage = ai.generate_note(pages, form["title"], form["subject"],
                                       form["style"], form["level"], is_pdf=bool(files))
    except PdfError as error:
        return show_form(form, str(error)), 400
    except ai.AIError as error:
        if error.usage:  # empty when the AI was never called
            save_generation(user_id, error.usage, error.kind)
            db.session.commit()
        return show_form(form, str(error)), 503

    saved = Note(user_id=user_id, title=form["title"], subject=form["subject"],
                 style=form["style"], level=form["level"], content=note.model_dump(),
                 source_type="pdf" if files else "text", page_count=len(pages) if files else 0)
    db.session.add(saved)
    db.session.flush()  # gives the note its id
    save_generation(user_id, usage, "ok", saved.id)
    db.session.commit()  # the note and its record are saved together

    blank = [str(number) for number, text in enumerate(pages, 1) if not text]
    if blank:
        flash(f"No text was found on these PDF pages, so they were not used: {', '.join(blank)}.")
    return redirect(url_for("show_note", note_id=saved.id))


def take_one_generation(user_id, limit):
    """Count this try before the AI is called. Return False if today's limit is used up."""
    today = now().date()
    if used_today(user_id) is None:
        db.session.add(DailyUsage(user_id=user_id, day=today, count=0))
        try:
            db.session.commit()
        except IntegrityError:  # another request added today's row a moment earlier
            db.session.rollback()
    # Checking and adding happen in one database step, so quick clicks can't both pass.
    result = db.session.execute(
        db.update(DailyUsage)
        .where(DailyUsage.user_id == user_id, DailyUsage.day == today, DailyUsage.count < limit)
        .values(count=DailyUsage.count + 1))
    db.session.commit()
    db.session.close()
    return result.rowcount == 1


def used_today(user_id):
    """Today's count, or None if there is no row for today yet."""
    return db.session.scalar(
        db.select(DailyUsage.count).filter_by(user_id=user_id, day=now().date()))


def show_form(form, error=None):
    user = db.session.get(User, session["user_id"])
    left = max(0, user.daily_limit - (used_today(user.id) or 0))
    return render_template("new_note.html", form=form, error=error, styles=ai.STYLES,
                           levels=ai.LEVELS, service=config.AI_SERVICE,
                           max_chars=config.MAX_INPUT_CHARS, max_pages=config.MAX_PDF_PAGES,
                           max_bytes=config.MAX_PDF_BYTES, left=left, limit=user.daily_limit)


def read_form():
    names = ("title", "subject", "style", "level", "text")
    return {name: clean(request.form.get(name, "")) for name in names}


def clean(value):
    # Browsers send line ends as \r\n, and Postgres can't store \x00.
    return value.replace("\r\n", "\n").replace("\x00", "").strip()


TITLE_RULE = "Enter a title of up to 200 characters."


def title_ok(title):
    return 0 < len(title) <= 200


def check_form(form, files):
    """Return a message about the first problem, or None if the form is fine."""
    if not title_ok(form["title"]):
        return TITLE_RULE
    if not form["subject"] or len(form["subject"]) > 100:
        return "Enter a subject of up to 100 characters."
    if form["style"] not in ai.STYLES or form["level"] not in ai.LEVELS:
        return "Choose a note style and a level from the lists."
    if len(files) > 1:
        return "Choose one PDF at a time."
    if files and form["text"]:
        return "Paste text or choose a PDF, not both."
    if files:
        return None  # read_pdf checks the file itself
    if not form["text"]:
        return "Paste your study material or choose a PDF."
    if len(form["text"]) < config.MIN_INPUT_CHARS:
        return f"Paste at least {config.MIN_INPUT_CHARS} characters of study material."
    if len(form["text"]) > config.MAX_INPUT_CHARS:
        return (f"Your text has {len(form['text']):,} characters and the limit is "
                f"{config.MAX_INPUT_CHARS:,}. Please split it and make a note from each part.")
    return None


def save_generation(user_id, usage, status, note_id=None):
    db.session.add(Generation(
        user_id=user_id, note_id=note_id, status=status, service=usage.service,
        model=usage.model, seconds=usage.seconds, input_tokens=usage.input_tokens,
        output_tokens=usage.output_tokens, reasoning_tokens=usage.reasoning_tokens))


@app.get("/notes/<int(max=2147483647):note_id>")
@login_required
def show_note(note_id):
    note = my_note(note_id)
    return render_template("note.html", note=note, markdown=to_markdown(note),
                           quiz_url=url_for("quiz", note_id=note_id))


@app.get("/notes/<int(max=2147483647):note_id>/print")
@login_required
def print_note(note_id):
    return render_template("print.html", note=my_note(note_id))


@app.get("/usage")
@login_required
def usage():
    mine = Generation.user_id == g.user.id
    totals = db.session.execute(db.select(
        db.func.count().label("tries"),
        db.func.count().filter(Generation.status == "ok").label("saved"),
        db.func.sum(Generation.input_tokens).label("input"),
        db.func.sum(Generation.output_tokens).label("output"),
        db.func.avg(Generation.seconds).label("seconds"),
    ).select_from(Generation).where(mine)).one()
    recent = db.session.scalars(
        db.select(Generation).where(mine).order_by(Generation.id.desc()).limit(50)).all()

    # Both accounts share one API key, so the owner also sees today's count for each.
    accounts = [g.user]
    if g.user.role == "owner":
        accounts = db.session.scalars(db.select(User).order_by(User.id)).all()
    today = [(user.username, used_today(user.id) or 0, user.daily_limit) for user in accounts]
    return render_template("usage.html", totals=totals, recent=recent, today=today)


@app.route("/notes/<int(max=2147483647):note_id>/quiz", methods=["GET", "POST"])
@login_required
def quiz(note_id):
    note = my_note(note_id)
    return quiz_page(note.title, note.content["mcqs"], url_for("show_note", note_id=note_id))


def quiz_page(title, mcqs, back_url):
    """Show the questions, or the marked answers after the form is sent."""
    results = mark_quiz(mcqs, request.form) if request.method == "POST" else None
    return render_template("quiz.html", title=title, mcqs=mcqs, results=results, back_url=back_url)


def mark_quiz(mcqs, answers):
    """Compare each answer with the saved note. The browser never decides the score."""
    results = []
    for number, mcq in enumerate(mcqs):
        chosen = answers.get(f"q{number}", type=int)  # None if missing or not a number
        if chosen not in range(len(mcq["options"])):
            chosen = None
        results.append({"chosen": chosen, "correct": chosen == mcq["correct_index"]})
    return results


@app.post("/notes/<int(max=2147483647):note_id>/rename")
@login_required
def rename_note(note_id):
    note = my_note(note_id)
    title = clean(request.form.get("title", ""))
    if title_ok(title):
        note.title = title
        db.session.commit()
        flash("Note renamed.")
    else:
        flash(TITLE_RULE, "error")
    return redirect(url_for("show_note", note_id=note_id))


@app.post("/notes/<int(max=2147483647):note_id>/delete")
@login_required
def delete_note(note_id):
    note = my_note(note_id)
    flash(f"Deleted \u201c{note.title}\u201d.")
    db.session.delete(note)  # its usage record stays, without the link to the note
    db.session.commit()
    return redirect(url_for("notes"))


def my_note(note_id):
    """Find a note of the logged-in user. Other people's notes look like missing pages."""
    query = db.select(Note).filter_by(id=note_id, user_id=g.user.id)
    return db.session.execute(query).scalar() or abort(404)


@app.errorhandler(CSRFError)
def form_expired(_error):
    return render_template("error.html", heading="This form has expired",
                           message="Go back, refresh the page and try again."), 400


@app.errorhandler(404)
def not_found(_error):
    return render_template("error.html", heading="Page not found",
                           message="Check the address, or start again from the homepage."), 404


@app.errorhandler(413)
def too_large(_error):
    return render_template("error.html", heading="That is too much to send",
                           message="A PDF can be up to 4 MB. Go back, split your material "
                                   "and send one part at a time."), 413


@app.errorhandler(500)
def server_error(_error):
    return render_template("error.html", heading="Something went wrong",
                           message="Please try again in a moment."), 500
