"""Turns a saved note into Markdown, a plain-text format many note apps can read."""
import re


def to_markdown(note):
    content = note.content
    lines = [f"# {plain(note.title)}", "",
             f"{plain(note.subject)}. {note.style}, {note.level} level.", "",
             "> AI-generated. Check against your textbook.", "",
             "## Summary", "", plain(content["summary"]), "",
             "## Key points", "", *[f"- {plain(point)}" for point in content["key_points"]], "",
             "## Explanation", ""]
    for part in content["sections"]:
        lines += [f"### {plain(part['heading'])}", ""]
        if part["pages"]:
            lines += [f"Source: PDF page {', '.join(map(str, part['pages']))}", ""]
        lines += [plain(part["explanation"]), ""]

    if content["definitions"]:
        lines += ["## Definitions", ""]
        lines += [f"- **{plain(item['term'])}**: {plain(item['meaning'])}"
                  for item in content["definitions"]] + [""]

    if content["formulas_or_code"]:
        lines += ["## Formulas and code", ""]
        for item in content["formulas_or_code"]:
            lines += [f"### {plain(item['title'])}", "", *code_block(item["content"]), ""]

    lines += ["## Likely exam questions", ""]
    for number, item in enumerate(content["exam_questions"], 1):
        lines += [f"{number}. **{plain(item['question'])}**", "", f"   {plain(item['answer'])}", ""]

    lines += ["## Multiple-choice questions", ""]
    for number, mcq in enumerate(content["mcqs"], 1):
        lines += [f"{number}. **{plain(mcq['question'])}**", ""]
        lines += [f"   - {letter}. {plain(option)}" for letter, option in zip("ABCD", mcq["options"])]
        lines += ["", f"   Answer: {'ABCD'[mcq['correct_index']]}. {plain(mcq['reason'])}", ""]

    if content["missing_or_unclear"]:
        lines += ["## Missing or unclear in the material", ""]
        lines += [f"- {plain(point)}" for point in content["missing_or_unclear"]] + [""]
    return "\n".join(lines)


def plain(text):
    """Keep text on one line, and stop * and <tags> from acting as formatting."""
    text = " ".join(text.split()).replace("*", r"\*")
    return re.sub(r"<(?=[A-Za-z/!])", r"\\<", text)


def code_block(code):
    """Code sits between ``` lines. Use a longer line if the code contains ``` itself."""
    longest = max([len(run) for run in re.findall("`+", code)], default=0)
    fence = "`" * max(3, longest + 1)
    return [fence, code, fence]
