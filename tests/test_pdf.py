import io

import pytest

import config
import pdf_reader
from fakes import changed, make_pdf
from models import Note
from pdf_reader import PdfError, read_pdf
from test_notes import FORM, rows, send  # noqa: F401 (send is a fixture)

LONG = "A queue is first in, first out. " * 10


def pages_reply(*pages):
    return changed(sections=[{"heading": "H", "explanation": "E", "pages": list(pages)}])


@pytest.fixture
def upload(send):  # noqa: F811
    def do(data, text="", name="notes.pdf"):
        return send(text=text, pdf=(io.BytesIO(data), name))
    return do


def test_text_is_read_page_by_page():
    pages = read_pdf(make_pdf(LONG, "Second page", ""))
    assert len(pages) == 3
    assert pages[0].startswith("A queue") and pages[1:] == ["Second page", ""]


def test_exactly_30_pages_is_allowed():
    assert len(read_pdf(make_pdf(*[LONG] * 30))) == 30


WHOLE = make_pdf(LONG)
BAD_FILES = {
    "empty": (b"", "not a PDF"),
    "renamed text file": (b"just some words", "not a PDF"),
    "over 4 MB": (WHOLE + b"0" * config.MAX_PDF_BYTES, "over 4 MB"),
    "31 pages": (make_pdf(*["x"] * 31), "31 pages"),
    "no pages": (make_pdf(), "no pages"),
    "scanned": (make_pdf("", ""), "scanned"),
    "password": (make_pdf(LONG, password="secret"), "encrypted"),
    "encrypted without a password": (make_pdf(LONG, password=""), "encrypted"),
    "only a header": (b"%PDF-1.7\n", "damaged"),
    "rubbish inside": (b"%PDF-1.7\n" + b"\x00\xff rubbish" * 500, "damaged"),
    "too much text": (make_pdf(*[LONG * 10] * 20), "characters"),
}


@pytest.mark.parametrize("data, message", BAD_FILES.values(), ids=BAD_FILES.keys())
def test_bad_files_have_clear_messages(data, message):
    with pytest.raises(PdfError, match=message):
        read_pdf(data)


def test_broken_characters_are_removed():
    assert pdf_reader.tidy(" a\x00b\ud800c ") == "abc"


def test_pdf_becomes_a_note_with_page_numbers(client, upload, fake_ai):
    sent = fake_ai(pages_reply(1, 3))
    page = client.get(upload(make_pdf(LONG, "", "Third page")).location).text
    assert "Source: PDF page 1, 3" in page and "Made from a PDF of 3 pages." in page
    assert "they were not used: 2." in page  # the blank page is mentioned
    assert "[Page 3]\nThird page" in sent[0]["messages"][1]["content"]
    note = rows(Note)[0]
    assert (note.source_type, note.page_count) == ("pdf", 3)


def test_page_numbers_that_do_not_exist_are_never_saved(upload, fake_ai):
    sent = fake_ai(pages_reply(9), pages_reply(9))
    assert upload(make_pdf(LONG)).status_code == 503
    assert len(sent) == 2 and rows(Note) == []


def test_bad_file_keeps_the_form_and_skips_the_ai(upload, fake_ai):
    sent = fake_ai()
    reply = upload(b"not really a pdf")
    assert reply.status_code == 400 and "not a PDF" in reply.text
    assert FORM["title"] in reply.text and sent == []


def test_text_and_pdf_together_or_neither(send, upload, fake_ai):  # noqa: F811
    sent = fake_ai()
    assert "not both" in upload(make_pdf(LONG), text=LONG).text
    assert "Paste your study material or choose a PDF." in send(text="").text
    two = [(io.BytesIO(WHOLE), "a.pdf"), (io.BytesIO(WHOLE), "b.pdf")]
    assert "one PDF at a time" in send(text="", pdf=two).text
    assert sent == []


def test_request_over_the_vercel_limit(upload, fake_ai):
    fake_ai()
    reply = upload(b"%PDF-" + b"0" * 4_600_000)
    assert reply.status_code == 413 and "up to 4 MB" in reply.text
