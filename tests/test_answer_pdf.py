"""The answer copy's PDF (note_studio/answer_pdf.py): the Word file becomes a temporary Google Doc,
Google exports it as a PDF, and the temporary Doc is always deleted. A fake Google stands in."""
from __future__ import annotations

import pytest

from note_studio import answer_pdf


def _pdf(pages: int) -> bytes:
    import fitz

    document = fitz.open()
    for _ in range(pages):
        document.new_page()
    return document.tobytes()


class _Call:
    def __init__(self, action):
        self.action = action

    def execute(self):
        return self.action()


class _Answer:
    def __init__(self, status: int, content: bytes):
        self.status_code, self.content = status, content


class FakeGoogle:
    def __init__(self, answers):
        self.answers = list(answers)
        self.made, self.deleted, self.asked = [], [], []
        google = self

        class Files:
            def create(self, body, media_body, fields):
                google.made.append((body, media_body.mimetype()))
                return _Call(lambda: {"id": "temp-doc"})

            def delete(self, fileId):
                return _Call(lambda: google.deleted.append(fileId))

        class Drive:
            def files(self):
                return Files()

        class Session:
            def get(self, url, timeout):
                google.asked.append(url)
                return google.answers.pop(0) if len(google.answers) > 1 else google.answers[0]

        self.drive, self.authorized = Drive(), Session()


@pytest.fixture(autouse=True)
def _no_waiting(monkeypatch):
    monkeypatch.setattr(answer_pdf.time, "sleep", lambda _seconds: None)


def test_the_word_file_is_printed_and_the_temporary_doc_deleted(tmp_path):
    docx = tmp_path / "Maths_Answer_Copy.docx"
    docx.write_bytes(b"PK word file")
    google = FakeGoogle([_Answer(429, b""), _Answer(200, _pdf(21)[:-200]), _Answer(200, _pdf(21))])
    said = []
    pages = answer_pdf.make(docx, tmp_path / "Maths_Answer_Copy.pdf", said.append, google=google)
    assert pages == 21 and (tmp_path / "Maths_Answer_Copy.pdf").read_bytes()[:4] == b"%PDF"
    [(body, mime)] = google.made
    assert body["mimeType"] == answer_pdf.GDOC_MIME and mime == answer_pdf.DOCX_MIME
    assert "temporary" in body["name"] and "Maths_Answer_Copy" in body["name"]
    assert google.asked == ["https://docs.google.com/document/d/temp-doc/export?format=pdf"] * 3
    assert len(said) == 2                                  # a refusal and a PDF cut short were asked again
    assert google.deleted == ["temp-doc"]
    assert not list(tmp_path.glob("*.part"))


def test_no_pdf_from_google_is_a_plain_error_and_the_temporary_doc_still_goes(tmp_path):
    docx = tmp_path / "copy.docx"
    docx.write_bytes(b"PK word file")
    google = FakeGoogle([_Answer(500, b"")])
    with pytest.raises(answer_pdf.PdfError, match=r"Google did not print the PDF \(status 500\)"):
        answer_pdf.make(docx, tmp_path / "copy.pdf", google=google)
    assert len(google.asked) == answer_pdf.EXPORT_TRIES and google.deleted == ["temp-doc"]
    assert not (tmp_path / "copy.pdf").exists()
