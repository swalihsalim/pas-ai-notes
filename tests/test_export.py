from export import code_block, plain, to_markdown
from fakes import GOOD
from models import Note


def test_markdown_has_every_part():
    content = {**GOOD,
               "sections": [{"heading": "Basics", "explanation": "One\ntwo", "pages": [1, 4]}],
               "definitions": [{"term": "LIFO", "meaning": "Last in, first out"}],
               "formulas_or_code": [{"title": "Push", "content": "s = []\ns.append(1 * 2)"}],
               "missing_or_unclear": ["The proof"]}
    text = to_markdown(Note(title="Stacks", subject="DS", style="Detailed", level="Beginner",
                            content=content))
    for expected in ("# Stacks\n", "> AI-generated. Check against your textbook.", "- one\n",
                     "### Basics\n\nSource: PDF page 1, 4\n\nOne two\n",
                     "- **LIFO**: Last in, first out", "```\ns = []\ns.append(1 * 2)\n```",
                     "1. **Q**\n\n   A\n", "   - B. b\n", "5. **Q?**", "   Answer: B. R", "- The proof"):
        assert expected in text


def test_empty_parts_are_left_out():
    text = to_markdown(Note(title="T", subject="S", style="Detailed", level="Beginner", content=GOOD))
    assert "Definitions" not in text and "Formulas" not in text and "Missing" not in text


def test_symbols_do_not_become_formatting():
    assert plain("2*3*4 <script> a < b\n# x") == r"2\*3\*4 \<script> a < b # x"
    assert code_block("a ``` b") == ["````", "a ``` b", "````"]
