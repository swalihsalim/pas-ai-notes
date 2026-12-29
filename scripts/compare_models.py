"""Compare two models on the same study texts, for the project report.

1. Save your study texts as .txt files in report/texts.
2. Run: python -m scripts.compare_models
3. Read the notes in report/notes. Fill in the last three columns of report/results.csv.
4. Run: python -m scripts.compare_models table
"""
import csv
import sys
from pathlib import Path
from types import SimpleNamespace

import ai
import config
from export import to_markdown

MODELS = ["nvidia/nemotron-3.5-lightning-30b-a3b", "nvidia/nemotron-3-ultra-550b-a55b"]
SUBJECT, STYLE, LEVEL = "Study text", "Exam focused", "Intermediate"  # the same for every run
FOLDER = Path("report")
SCORES = ["accuracy_1_to_5", "coverage_1_to_5", "invented_facts"]  # you fill these in
COLUMNS = ["text", "model", "status", "valid_first_try", "seconds",
           "input_tokens", "output_tokens", *SCORES]
FINISHED = ("ok", "invalid_reply", "cut_off")  # the model answered, well or badly


def run(models):
    texts = sorted((FOLDER / "texts").glob("*.txt"))
    if not texts:
        sys.exit(f"Put your study texts in {FOLDER / 'texts'} as .txt files first.")
    (FOLDER / "notes").mkdir(exist_ok=True)

    # Finished runs are kept, so your scores are safe and you can continue later.
    rows = [row for row in read_rows() if row["status"] in FINISHED]
    done = {(row["text"], row["model"]) for row in rows}
    save_rows(rows)
    for model in models:
        for path in texts:
            if (path.stem, model) in done:
                continue
            row = compare_one(path, model)
            rows.append(row)
            save_rows(rows)
            print(f"{path.stem} | {model} | {row['status']} | {row['seconds']} s")
            if row["status"] in ("model_gone", "wrong_key"):
                print(f"Skipping the other texts: your key can't use {model}.")
                break


def compare_one(path, model):
    """Make one note with the app's own code, so the test matches real use."""
    config.AI_MODEL = model  # only for this script; the website never changes model
    text = path.read_text(encoding="utf-8-sig")
    try:
        note, usage = ai.generate_note([text], path.stem, SUBJECT, STYLE, LEVEL)
        status = "ok"
        page = SimpleNamespace(title=path.stem, subject=SUBJECT, style=STYLE, level=LEVEL,
                               content=note.model_dump())
        file = FOLDER / "notes" / f"{path.stem} - {model.split('/')[-1]}.md"
        file.write_text(to_markdown(page), encoding="utf-8")
    except ai.AIError as error:
        status, usage = error.kind, error.usage or ai.Usage(config.AI_SERVICE, model)
    first_try = "yes" if status == "ok" and usage.calls == 1 else "no"
    return {"text": path.stem, "model": model, "status": status, "valid_first_try": first_try,
            "seconds": usage.seconds, "input_tokens": usage.input_tokens,
            "output_tokens": usage.output_tokens, **dict.fromkeys(SCORES, "")}


def read_rows():
    file = FOLDER / "results.csv"
    if not file.exists():
        return []
    with file.open(encoding="utf-8-sig", newline="") as opened:
        return list(csv.DictReader(opened))


def save_rows(rows):
    try:
        with (FOLDER / "results.csv").open("w", encoding="utf-8-sig", newline="") as opened:
            writer = csv.DictWriter(opened, COLUMNS)
            writer.writeheader()
            writer.writerows(rows)
    except PermissionError:
        sys.exit("Close results.csv in Excel, then run this again.")


def make_table(rows):
    """One line per model, as a Markdown table for the report."""
    lines = ["| Model | Texts answered | Valid JSON first try | Complete notes | Average seconds "
             "| Accuracy (1-5) | Coverage (1-5) | Invented facts |", "|---" * 8 + "|"]
    for model in dict.fromkeys(row["model"] for row in rows):
        mine = [row for row in rows if row["model"] == model and row["status"] in FINISHED]
        good = [row for row in mine if row["status"] == "ok"]
        first = sum(row["valid_first_try"] == "yes" for row in mine)
        accuracy, coverage, invented = (numbers(good, name) for name in SCORES)
        lines.append(f"| {model} | {len(mine)} | {first} | {len(good)} "
                     f"| {average(numbers(mine, 'seconds'))} | {average(accuracy)} "
                     f"| {average(coverage)} | {sum(invented):g} in {len(invented)} scored notes |")
    return "\n".join(lines)


def numbers(rows, name):
    return [float(row[name]) for row in rows if str(row[name]).strip()]


def average(values):
    return f"{sum(values) / len(values):.1f}" if values else "none yet"


if __name__ == "__main__":
    if sys.argv[1:] == ["table"]:
        print(make_table(read_rows()))
    else:
        run(sys.argv[1:] or MODELS)
