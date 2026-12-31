from io import BytesIO

import pytest
from cv_files import TEXT, docx, pdf, zipped
from pypdf import PdfReader, PdfWriter

from app.cv import MAX_BYTES, UnreadableCv, read_cv


def test_reads_pdf_and_word():
    assert read_cv(pdf()) == ("pdf", TEXT)
    assert read_cv(docx()) == ("docx", TEXT)


def test_word_tables_and_text_boxes_are_read_once():
    body = """
      <w:tbl><w:tr><w:tc>
        <w:p><w:r><w:t>Brightcart, 2023 to now</w:t></w:r></w:p>
      </w:tc></w:tr></w:tbl>
      <w:p><mc:AlternateContent>
        <mc:Choice><w:p><w:r><w:t>Python and PostgreSQL</w:t></w:r></w:p></mc:Choice>
        <mc:Fallback><w:p><w:r><w:t>Python and PostgreSQL</w:t></w:r></w:p></mc:Fallback>
      </mc:AlternateContent></w:p>
      <w:p><w:r><w:t>Mentors two developers</w:t></w:r></w:p>"""
    _, text = read_cv(docx(body))
    assert [line for line in text.split("\n") if line] == [
        "Brightcart, 2023 to now",
        "Python and PostgreSQL",
        "Mentors two developers",
    ]


def with_password(password: str) -> bytes:
    writer = PdfWriter(clone_from=PdfReader(BytesIO(pdf())))
    writer.encrypt(password, algorithm="RC4-128")
    out = BytesIO()
    writer.write(out)
    return out.getvalue()


@pytest.mark.parametrize(
    ("data", "reason"),
    [
        (b"", "PDF or a Word"),
        (b"MZ this is a program", "PDF or a Word"),
        (zipped("xl/workbook.xml", "<a/>"), "PDF or a Word"),
        (b"%PDF-1.7 and then nonsense", "damaged"),
        (docx()[:200], "damaged"),
        (zipped("word/document.xml", "<not closed"), "damaged"),
        (zipped("word/document.xml", '<!DOCTYPE a [<!ENTITY b "c">]><a>&b;</a>'), "damaged"),
        (zipped("word/document.xml", " " * (MAX_BYTES * 4 + 1)), "damaged"),
        (pdf("Hi"), "scan"),
        (pdf(pages=21), "too long"),
        (docx(f"<w:p><w:r><w:t>{'word ' * 7000}</w:t></w:r></w:p>"), "too long"),
        (with_password("secret"), "password"),
        (pdf() + b" " * MAX_BYTES, "larger than 5 MB"),
    ],
    ids=lambda value: value.replace(" ", "-") if isinstance(value, str) else "",
)
def test_unusable_files_are_refused_with_a_reason(data, reason):
    with pytest.raises(UnreadableCv, match=reason):
        read_cv(data)


def test_characters_the_database_refuses_are_removed():
    _, text = read_cv(pdf(TEXT + "\\000\\001"))
    assert text == TEXT
