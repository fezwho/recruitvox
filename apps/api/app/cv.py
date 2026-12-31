"""Reads the text out of an uploaded CV. The file comes from a stranger, so nothing is trusted."""

import re
import zipfile
from io import BytesIO
from xml.etree import ElementTree

from pypdf import PdfReader

MAX_BYTES = 5 * 1024 * 1024
MAX_PAGES = 20
MAX_CHARACTERS = 30_000
MIN_CHARACTERS = 50

WORD = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
FALLBACK = "{http://schemas.openxmlformats.org/markup-compatibility/2006}Fallback"


class UnreadableCv(Exception):
    """The message is shown to the person who uploaded the file."""


def read_cv(data: bytes) -> tuple[str, str]:
    """The file type and the text. The type comes from the content, never from the file name."""
    if len(data) > MAX_BYTES:
        raise UnreadableCv("The file is larger than 5 MB.")
    if data.startswith(b"%PDF-"):
        kind, extract = "pdf", _pdf_text
    elif data.startswith(b"PK\x03\x04"):
        kind, extract = "docx", _docx_text
    else:
        raise UnreadableCv("Please upload a PDF or a Word (.docx) file.")
    try:
        text = _tidy(extract(data))
    except UnreadableCv:
        raise
    except Exception as exc:  # damaged files break the parsers in many different ways
        raise UnreadableCv("We can't open this file. It may be damaged.") from exc
    if len(text) < MIN_CHARACTERS:
        raise UnreadableCv("We found no text in this file. It may be a scan or a picture.")
    if len(text) > MAX_CHARACTERS:
        raise UnreadableCv("This file is too long for a CV.")
    return kind, text


def _pdf_text(data: bytes) -> str:
    reader = PdfReader(BytesIO(data))
    if reader.is_encrypted and not reader.decrypt(""):
        raise UnreadableCv("This file is protected with a password.")
    if len(reader.pages) > MAX_PAGES:
        raise UnreadableCv("This file is too long for a CV.")
    return "\n".join(page.extract_text() for page in reader.pages)


def _docx_text(data: bytes) -> str:
    """A .docx is a zip file with the text in one XML file inside it."""
    with zipfile.ZipFile(BytesIO(data)) as archive:
        try:
            part = archive.open("word/document.xml")
        except KeyError as exc:
            raise UnreadableCv("Please upload a PDF or a Word (.docx) file.") from exc
        with part:
            # A tiny zip can unpack to gigabytes, so stop reading at a limit.
            xml = part.read(MAX_BYTES * 4 + 1)
    if len(xml) > MAX_BYTES * 4 or b"<!DOCTYPE" in xml:
        raise UnreadableCv("We can't open this file. It may be damaged.")
    pieces: list[str] = []
    _collect(ElementTree.fromstring(xml), pieces)
    return "".join(pieces)


def _collect(element: ElementTree.Element, pieces: list[str]) -> None:
    """Walks everything in order, so tables and text boxes count too, not only paragraphs."""
    if element.tag == FALLBACK:  # a second copy of a text box, for old versions of Word
        return
    if element.tag == f"{WORD}t":
        pieces.append(element.text or "")
    elif element.tag == f"{WORD}tab":
        pieces.append(" ")
    elif element.tag in (f"{WORD}p", f"{WORD}br"):
        pieces.append("\n")
    for child in element:
        _collect(child, pieces)


def _tidy(text: str) -> str:
    # PostgreSQL refuses NUL characters and broken Unicode, and PDFs contain both.
    text = text.encode("utf-8", "ignore").decode()
    text = re.sub(r"[^\S\n]+", " ", re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", "", text))
    return re.sub(r"\s*\n\s*\n\s*", "\n\n", text).strip()
