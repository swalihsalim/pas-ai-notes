"""Checks an uploaded PDF and reads its text page by page. The file is never saved."""
import io

from pypdf import PdfReader
from pypdf.errors import DependencyError, FileNotDecryptedError

import config


class PdfError(Exception):
    """A problem with the file, with a message that is safe to show to the user."""


def read_pdf(data):
    """Return a list with the text of each page, or raise PdfError."""
    if len(data) > config.MAX_PDF_BYTES:
        raise PdfError("This PDF is over 4 MB. Compress it or split it into smaller files.")
    if b"%PDF-" not in data[:1024]:  # every real PDF starts with this mark
        raise PdfError("This file is not a PDF, even if its name ends in .pdf.")

    pages = extract_pages(data)
    letters = sum(len(page) for page in pages)
    if letters < config.MIN_INPUT_CHARS:
        raise PdfError("Almost no text was found. This looks like a scanned PDF, "
                       "and scanned PDFs are not supported yet.")
    if letters > config.MAX_INPUT_CHARS:
        raise PdfError(f"This PDF has {letters:,} characters and the limit is "
                       f"{config.MAX_INPUT_CHARS:,}. Please split it and make a note from each part.")
    return pages


def extract_pages(data):
    try:
        reader = PdfReader(io.BytesIO(data))
        encrypted = reader.is_encrypted
        page_count = 0 if encrypted else len(reader.pages)
        # Stop before reading the text if there are too many pages.
        pages = ([tidy(page.extract_text()) for page in reader.pages]
                 if page_count <= config.MAX_PDF_PAGES else [])
    except (DependencyError, FileNotDecryptedError):
        encrypted = True
    except Exception as error:  # a damaged PDF can fail in many different ways
        raise PdfError("This PDF is damaged and could not be read. "
                       "Try opening it and saving a new copy.") from error

    if encrypted:
        raise PdfError("This PDF is encrypted or password-protected. Save a copy without protection.")
    if page_count == 0:
        raise PdfError("This PDF has no pages.")
    if page_count > config.MAX_PDF_PAGES:
        raise PdfError(f"This PDF has {page_count} pages and the limit is "
                       f"{config.MAX_PDF_PAGES}. Please split it into smaller files.")
    return pages


def tidy(text):
    """Remove characters that can't be sent or stored: null characters and broken halves of letters."""
    return text.replace("\x00", "").encode("utf-8", "ignore").decode("utf-8").strip()
