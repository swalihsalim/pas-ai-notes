# PAS-AI Notes

A web app that turns study text or a PDF into exam-ready notes: a summary, key points, explanations with page numbers, definitions, likely exam questions and a five-question quiz.

It is a student portfolio project built with Python, Flask and a free AI service.

**Live site:** https://pas-ai-notes.vercel.app (the sample note and quiz need no login)

![The homepage](docs/home.png)

| A note | Quiz results |
|---|---|
| ![A note with highlighted headings](docs/note.png) | ![Marked quiz answers](docs/quiz.png) |
| **Saved notes** | **Dark theme** |
| ![Saved notes shown as index cards](docs/notes.png) | ![The form for making a note](docs/form-dark.png) |

The screenshots show the sample note, which was prepared in advance and did not come from the app's AI service.

## What it does

- Makes a note from pasted text or one PDF (up to 4 MB, 30 pages and 60,000 characters).
- Offers three styles (Quick revision, Detailed, Exam focused) and three levels.
- Saves notes, with search, rename and delete.
- Marks a multiple-choice quiz and explains each answer.
- Copies a note as Markdown, or prints it.
- Shows a public sample note and quiz without login.

## How a note is made

```mermaid
flowchart TD
    A[Text or PDF from the form] --> B{File, length and<br>form valid?}
    B -- No --> X[Clear error message]
    B -- Yes --> C{Daily limit left?}
    C -- No --> X
    C -- Yes --> D[Count one use]
    D --> E[Build the prompt:<br>rules, JSON schema, material]
    E --> F[AI service]
    F --> G{Pydantic: right shape,<br>5 questions, real pages?}
    G -- Yes --> H[(Save the note)]
    G -- "No, first time" --> I[Send the error back<br>and ask again]
    I --> F
    G -- "No, second time" --> X
    F -- "Service error" --> X
```

| File | Job |
|---|---|
| `app.py` | Pages, forms, login and daily limits |
| `ai.py` | Prompt, AI call, retry and error messages |
| `schemas.py` | The shape every note must have |
| `pdf_reader.py` | Reads PDF text page by page |
| `models.py` | Database tables |
| `export.py` | Markdown export |
| `config.py` | Settings and limits |

## Run it on your PC

You need Python 3.13 and a free API key from [build.nvidia.com](https://build.nvidia.com). These commands are for Windows PowerShell.

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Open `.env` and fill in `AI_API_KEY` and `SECRET_KEY`. The file explains how to make a `SECRET_KEY`. Then create the two accounts and start the app:

```powershell
.venv\Scripts\python -m scripts.create_users
.venv\Scripts\python -m flask run
```

Open http://127.0.0.1:5000. The owner account can make 20 notes a day and the demo account 5.

To run the tests, which work offline with a fake AI reply:

```powershell
.venv\Scripts\python -m pytest
```

To put the app online, see [docs/DEPLOY.md](docs/DEPLOY.md).

## Change the AI service

The app works with services that offer an OpenAI-compatible chat API and support `response_format` with a JSON schema. Change these settings and restart:

| Setting | Meaning |
|---|---|
| `AI_BASE_URL` | Address of the service |
| `AI_MODEL` | Exact model name |
| `AI_API_KEY` | Your key for that service |
| `AI_THINKING` | `off` or `on` for Nemotron. Leave it empty for other services |

The app never switches service by itself, because each one has its own privacy rules. Read them before you change.

## Compare two models

`scripts/compare_models.py` runs the same study texts through two models and records time, tokens and valid JSON. You score accuracy, coverage and invented facts yourself. The steps are at the top of the file.

## Safety

- The API key stays on the server. `.env` is never committed.
- Passwords are hashed, login attempts are limited and every form has CSRF protection.
- Each private query includes the user's id, so users can't open each other's notes.
- AI output is shown as text, never as HTML.
- PDFs are read in memory and not stored.

## Known limits

- The AI can make mistakes or add facts that aren't in the material. The checks prove that a note is complete, not that it is true.
- Page numbers are checked to exist, but the AI could still cite the wrong page.
- Diagrams, pictures and scanned pages are not read. Formulas appear as plain text.
- The free AI service can be slow, busy or change its models. A note usually takes about 20 to 60 seconds.
- NVIDIA's free API is for trial use and may use submitted material to improve its products, so never submit private or confidential content.
- There is no sign-up or password reset. Run `scripts/create_users.py` again to change a password.
