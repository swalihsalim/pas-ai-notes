"""Fake notes and small PDFs for the tests."""
import io
import json

from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

MCQ = {"question": "Q?", "options": ["a", "b", "c", "d"], "correct_index": 1, "reason": "R"}
GOOD = {
    "summary": "S", "key_points": ["one", "two"],
    "sections": [{"heading": "H", "explanation": "E", "pages": []}],
    "definitions": [], "formulas_or_code": [],
    "exam_questions": [{"question": "Q", "answer": "A"}] * 2,
    "mcqs": [MCQ] * 5, "missing_or_unclear": [],
}


def changed(**fields):
    return json.dumps({**GOOD, **fields})


def make_pdf(*texts, password=None):
    """Build a PDF with one page per text. An empty text gives a blank page."""
    writer = PdfWriter()
    font = DictionaryObject({NameObject("/Type"): NameObject("/Font"),
                             NameObject("/Subtype"): NameObject("/Type1"),
                             NameObject("/BaseFont"): NameObject("/Helvetica")})
    for text in texts:
        page = writer.add_blank_page(width=600, height=800)
        if not text:
            continue
        lines = "".join(f"({line}) Tj T* " for line in text.split("\n"))
        stream = DecodedStreamObject()
        stream.set_data(f"BT /F1 12 Tf 14 TL 40 760 Td {lines}ET".encode("latin-1"))
        page[NameObject("/Resources")] = DictionaryObject(
            {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})})
        page[NameObject("/Contents")] = writer._add_object(stream)
    if password is not None:
        writer.encrypt(password, algorithm="RC4-128")
    output = io.BytesIO()
    writer.write(output)
    return output.getvalue()
