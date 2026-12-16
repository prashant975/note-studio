"""Solved answer copy, stage "paper": the uploads read (sources.py) and the question paper and
answer key read by PW AI (paper.py). PW AI is a fake session: nothing is paid, nothing leaves
the computer. Real small PDFs (PyMuPDF) and Word files (python-docx, OMML built with lxml)."""
from __future__ import annotations

import base64
import copy
import io
import json
import zipfile

import pytest

from note_studio.answers import model, paper, sources
from note_studio.typeset import ai

M_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"


# ------------------------------------------------------------------ files
def make_pdf(lines: list[str] | None = None, pages: int = 1, **save) -> bytes:
    import pymupdf

    with pymupdf.open() as doc:
        for n in range(pages):
            page = doc.new_page()
            for row, line in enumerate(lines or [f"Question paper page {n + 1}"]):
                page.insert_text((72, 72 + 18 * row), line)
        return doc.tobytes(**save)


def make_png(width: int, height: int, colour: str = "white") -> bytes:
    from PIL import Image

    out = io.BytesIO()
    Image.new("RGB", (width, height), colour).save(out, "PNG")
    return out.getvalue()


def docx_bytes(document) -> bytes:
    out = io.BytesIO()
    document.save(out)
    return out.getvalue()


def picture_docx(first=(200, 100), second=(2400, 1200)) -> bytes:
    """Text, a numbered list, a picture, a table, another picture."""
    import docx

    document = docx.Document()
    document.add_paragraph("SECTION A")
    document.add_paragraph("Which gas is collected in the jar?", style="List Number")
    document.add_picture(io.BytesIO(make_png(*first, "red")))
    table = document.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "(a) Oxygen"
    table.cell(0, 1).text = "(b) Hydrogen"
    table.cell(1, 0).text = "(c) Nitrogen"
    table.cell(1, 1).text = "(d) Chlorine"
    document.add_paragraph("Name the part shown.", style="List Number")
    document.add_picture(io.BytesIO(make_png(*second, "blue")))
    return docx_bytes(document)


def equation_docx() -> bytes:
    import docx
    from lxml import etree

    document = docx.Document()
    paragraph = document.add_paragraph("Simplify ")
    maths = (f'<m:oMath xmlns:m="{M_NS}">'
             '<m:f><m:num><m:r><m:t>a</m:t></m:r></m:num><m:den><m:r><m:t>b</m:t></m:r></m:den></m:f>'
             '<m:r><m:t>+</m:t></m:r>'
             '<m:sSup><m:e><m:r><m:t>x</m:t></m:r></m:e><m:sup><m:r><m:t>2</m:t></m:r></m:sup></m:sSup>'
             '<m:r><m:t>+</m:t></m:r>'
             '<m:sSub><m:e><m:r><m:t>v</m:t></m:r></m:e><m:sub><m:r><m:t>0</m:t></m:r></m:sub></m:sSub>'
             '<m:r><m:t>−</m:t></m:r>'
             '<m:rad><m:radPr><m:degHide m:val="1"/></m:radPr><m:deg/><m:e><m:r><m:t>y</m:t></m:r></m:e></m:rad>'
             '</m:oMath>')
    paragraph._p.append(etree.fromstring(maths))
    paragraph.add_run(" and give the answer.")
    return docx_bytes(document)


def with_media_replaced(data: bytes, junk: bytes) -> bytes:
    """The same Word file with its first picture's bytes replaced (a drawing PIL cannot open)."""
    source, out = zipfile.ZipFile(io.BytesIO(data)), io.BytesIO()
    first = sorted(n for n in source.namelist() if n.startswith("word/media/"))[0]
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as target:
        for item in source.infolist():
            target.writestr(item, junk if item.filename == first else source.read(item.filename))
    return out.getvalue()


OLE = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 504


# ------------------------------------------------------------------ sources: kinds and refusals
def test_kind_of():
    assert sources.kind_of("paper.pdf", make_pdf()) == "pdf"
    assert sources.kind_of("paper.docx", picture_docx()) == "docx"
    assert sources.kind_of("paper", picture_docx()) == "docx"             # by its first bytes
    assert sources.kind_of("paper.doc", OLE) == ""
    assert sources.kind_of("notes.txt", b"Q1. What is light?") == ""
    plain_zip = io.BytesIO()
    with zipfile.ZipFile(plain_zip, "w") as archive:
        archive.writestr("a.txt", "x")
    assert sources.kind_of("pack.zip", plain_zip.getvalue()) == ""


@pytest.mark.parametrize("name, data, words", [
    ("paper.doc", OLE, "paper.doc is an old Word file (.doc). Open it in Word and save it as .docx, or upload a PDF."),
    ("notes.txt", b"Q1. What is light?", "notes.txt is not a PDF or Word (.docx) file."),
    ("locked.pdf", "encrypted", "locked.pdf is locked with a password. Upload an unlocked copy."),
    ("locked.docx", OLE + "EncryptedPackage".encode("utf-16-le"),
     "locked.docx is locked with a password. Upload an unlocked copy."),
    ("empty.pdf", b"", "empty.pdf is empty. Make the file again, or upload a PDF."),
    ("broken.pdf", b"%PDF-1.4 not really a pdf", "broken.pdf could not be opened. Make the file again, or upload a PDF."),
    ("broken.docx", b"PK\x03\x04 not really a zip", "broken.docx could not be opened. Make the file again, or upload a PDF."),
])
def test_load_refuses_in_plain_words(name, data, words):
    if data == "encrypted":
        import pymupdf

        data = make_pdf(encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="secret", owner_pw="owner")
    with pytest.raises(model.AnswerError) as raised:
        sources.load("paper", name, data)
    assert str(raised.value) == words
    assert raised.value.code == "source"


# ------------------------------------------------------------------ sources: PDF
def test_pdf_source_pages_text_and_ai_parts():
    data = make_pdf(["Q1. Define refraction."], pages=3)
    source = sources.load("paper", "/somewhere/Science 31-1-1.pdf", data)
    assert (source.role, source.name, source.kind, source.pages) == ("paper", "Science 31-1-1.pdf", "pdf", 3)
    assert source.text.startswith("=== Page 1 ===\nQ1. Define refraction.")
    assert "=== Page 3 ===" in source.text
    assert source.pictures == [] and source.images == []
    import hashlib

    assert source.sha256 == hashlib.sha256(data).hexdigest()
    parts = source.ai_parts()
    assert parts[0] == {"text": "FILE (paper): Science 31-1-1.pdf"}
    assert parts[1]["inline_data"]["mime_type"] == "application/pdf"
    assert base64.b64decode(parts[1]["inline_data"]["data"]) == data          # light enough: sent as it is
    assert len(parts) == 2


def test_heavy_pdf_is_shrunk_for_pw_ai(monkeypatch):
    from note_studio.audio import chapter

    shrunk = []
    monkeypatch.setattr(chapter, "ai_copy", lambda data: shrunk.append(len(data)) or b"%PDF-small")
    parts = sources.load("key", "key.pdf", make_pdf()).ai_parts()
    assert shrunk and base64.b64decode(parts[1]["inline_data"]["data"]) == b"%PDF-small"
    assert parts[0] == {"text": "FILE (key): key.pdf"}


# ------------------------------------------------------------------ sources: Word
def test_docx_text_markers_and_picture_order():
    source = sources.load("paper", "paper.docx", picture_docx())
    assert source.kind == "docx" and source.pages >= 1
    lines = source.text.splitlines()
    assert lines[0] == "SECTION A"
    assert lines[1] == "1. Which gas is collected in the jar?"       # Word's own list number kept
    assert lines[2] == "[PICTURE 1]"
    assert lines[3] == "(a) Oxygen | (b) Hydrogen"
    assert lines[4] == "(c) Nitrogen | (d) Chlorine"
    assert lines[5] == "2. Name the part shown."
    assert lines[6] == "[PICTURE 2]"
    first, second = source.pictures
    assert (first.index, first.mime, first.width, first.height, first.page) == (1, "image/png", 200, 100, 1)
    assert (second.index, second.width, second.height) == (2, 2400, 1200)
    assert first.data == make_png(200, 100, "red")
    assert source.images is source.pictures


def test_docx_ai_parts_text_then_each_picture_downscaled():
    from PIL import Image

    parts = sources.load("paper", "paper.docx", picture_docx()).ai_parts()
    assert parts[0]["text"].startswith("FILE (paper): paper.docx\n\nSECTION A\n")
    assert [p.get("text") for p in parts[1::2]] == ["PICTURE 1:", "PICTURE 2:"]
    assert parts[2]["inline_data"]["mime_type"] == "image/png"
    assert base64.b64decode(parts[2]["inline_data"]["data"]) == make_png(200, 100, "red")   # small: as it is
    big = Image.open(io.BytesIO(base64.b64decode(parts[4]["inline_data"]["data"])))
    assert max(big.size) == sources.MAX_SIDE and big.size == (1600, 800)


def test_docx_drawing_that_cannot_be_shown():
    data = with_media_replaced(picture_docx(), b"\x01\x00\x00\x00 an EMF drawing")
    source = sources.load("paper", "paper.docx", data)
    assert source.pictures[0].width == 0
    parts = source.ai_parts()
    assert {"text": "PICTURE 1: (a drawing that cannot be shown)"} in parts
    assert [p.get("text") for p in parts if str(p.get("text", "")).startswith("PICTURE")] == \
        ["PICTURE 1: (a drawing that cannot be shown)", "PICTURE 2:"]


def test_docx_at_most_40_pictures_are_shown():
    import docx

    document = docx.Document()
    for n in range(sources.MAX_PICTURES + 2):
        document.add_paragraph(f"Figure {n + 1}")
        document.add_picture(io.BytesIO(make_png(10, 10)))
    source = sources.load("paper", "many.docx", docx_bytes(document))
    assert len(source.pictures) == 42 and source.pictures[-1].index == 42
    parts = source.ai_parts()
    assert sum(1 for p in parts if "inline_data" in p) == 40
    assert parts[-1] == {"text": "(2 more pictures are not shown.)"}


def test_docx_equation_becomes_inline_maths():
    source = sources.load("paper", "maths.docx", equation_docx())
    assert source.text == ("Simplify [[MATH_INLINE: \\frac{a}{b}+x^{2}+v_{0}−\\sqrt{y}]] and give the answer.")
    runs = model.runs(source.text)
    assert [r.math for r in runs] == ["", "inline", ""]


def test_docx_symbol_font_and_header_text():
    import docx
    from docx.oxml.ns import qn
    from lxml import etree

    document = docx.Document()
    document.sections[0].header.paragraphs[0].text = "Code No. 31/1/1"
    paragraph = document.add_paragraph("Angle of 30")
    symbol = etree.SubElement(paragraph.add_run()._r, qn("w:sym"))
    symbol.set(qn("w:font"), "Symbol")
    symbol.set(qn("w:char"), "F0B0")
    source = sources.load("paper", "paper.docx", docx_bytes(document))
    assert source.text.splitlines() == ["HEADER: Code No. 31/1/1", "Angle of 30°"]


def test_docx_subscripts_and_superscripts_become_inline_markup():
    import docx

    document = docx.Document()
    paragraph = document.add_paragraph("Ions: SO")
    paragraph.add_run("4").font.subscript = True
    paragraph.add_run("2-").font.superscript = True
    paragraph.add_run(" and H")
    paragraph.add_run("2").font.subscript = True
    paragraph.add_run("O")
    source = sources.load("key", "key.docx", docx_bytes(document))
    assert source.text == "Ions: SO_{4}^{2-} and H_{2}O"
    assert model.plain(source.text) == "Ions: SO₄²⁻ and H₂O"


def test_docx_without_anything_is_refused():
    import docx

    with pytest.raises(model.AnswerError) as raised:
        sources.load("paper", "blank.docx", docx_bytes(docx.Document()))
    assert raised.value.code == "source" and "blank.docx has no text or pictures" in str(raised.value)


# ------------------------------------------------------------------ the fake PW AI
RAW_PAPER = {
    "board": "CBSE", "class": "X", "subject": "Science", "code": "31/1/1", "year": 2025, "set": "",
    "time": "3 hours", "max_marks": 13, "language": "English",
    "sections": [{"id": "Section A", "title": "SECTION A", "note": "Questions 1 and 2 carry 1 and 4 marks."}],
    "has_answers": False, "answers": [],
    "questions": [
        {"number": "Q.1", "section": "A", "marks": "1 mark", "kind": "mcq", "text": "Which is a displacement reaction?",
         "options": [{"letter": "(A)", "text": "Zn + CuSO_4"}, {"letter": "B.", "text": "H_2 + Cl_2"}],
         "parts": [], "choose": "", "or": None, "figure": None, "asks_diagram": False, "page": 1},
        {"number": 2, "section": "A", "marks": 4, "kind": "case", "text": "Read the passage on corrosion.",
         "options": [], "parts": [{"label": "(a)", "text": "One", "marks": 1}, {"label": "(b)", "text": "Two", "marks": 1},
                                  {"label": "(c)", "text": "Three", "marks": 1},
                                  {"label": "(d)", "text": "Four", "marks": 1}],
         "choose": "", "or": None, "figure": {"page": 1, "box_2d": [100, 200, 300, 400]}, "page": 1},
        {"number": "3", "section": "", "marks": 3, "kind": "short answer", "text": "State Ohm's law.",
         "or": {"text": "Define resistivity.", "options": [], "parts": []}, "page": 2},
        {"number": "4", "section": "B", "marks": 5, "kind": "long", "text": "Draw the human heart.",
         "asks_diagram": True, "figure": {"page": 9, "box_2d": [0, 0, 10, 10]}, "page": 2},
    ],
}
RAW_KEY = {"kind": "marking_scheme", "code": "31/1/1", "answers": [
    {"number": "1", "answer": "(a) Zn + CuSO_4", "points": ["Zinc is more reactive than copper."],
     "or_answer": "", "or_points": [], "figures": []},
    {"number": "Q4", "answer": "Labelled diagram of the heart", "points": "Four chambers",
     "figures": [{"page": 2, "box_2d": [100, 100, 500, 600]}]},
]}


class FakeSession:
    """session.json() answers with canned dicts (or raises), and remembers every call."""

    def __init__(self, paper_answer=None, key_answer=None):
        self.answers = {"question paper": paper_answer if paper_answer is not None else RAW_PAPER,
                        "answer key": key_answer if key_answer is not None else RAW_KEY}
        self.calls: list[dict] = []

    def json(self, kind, models, system, parts, schema, *, max_tokens=65000):
        self.calls.append({"kind": kind, "models": list(models), "system": system, "parts": parts,
                           "schema": schema, "max_tokens": max_tokens})
        found = self.answers[kind]
        if isinstance(found, BaseException):
            raise found
        return copy.deepcopy(found)

    def kinds(self) -> list[str]:
        return [c["kind"] for c in self.calls]


class Maker:
    """get_session(): counts the sessions made."""

    def __init__(self, session):
        self.session, self.made = session, 0

    def __call__(self):
        self.made += 1
        return self.session


@pytest.fixture
def paper_pdf():
    return sources.load("paper", "Science 31-1-1.pdf", make_pdf(["Q1. Which is a displacement reaction?"], pages=2))


@pytest.fixture
def key_pdf():
    return sources.load("key", "Marking scheme.pdf", make_pdf(["1. (a) Zn + CuSO4"], pages=2))


def run_read(session, paper_src, key_src, folder, language="auto", rules=""):
    said: list = []
    maker = Maker(session)
    found = paper.read(maker, ["gemini-3.7-flash"], paper_src, key_src, language=language, rules=rules,
                       folder=folder, say=lambda text, pct: said.append((text, pct)))
    return found, maker, said


# ------------------------------------------------------------------ read: calls, caching, reuse
def test_read_normalises_saves_and_reuses(tmp_path, paper_pdf):
    session = FakeSession()
    (found, key), maker, said = run_read(session, paper_pdf, None, tmp_path)
    assert key is None and session.kinds() == ["question paper"] and maker.made == 1
    assert said == [("Reading the question paper (PW AI)", 5)]
    call = session.calls[0]
    assert call["models"] == ["gemini-3.7-flash"] and call["schema"] is paper.PAPER_SCHEMA
    assert call["parts"][0] == {"text": "FILE (paper): Science 31-1-1.pdf"}
    assert "inline_data" in call["parts"][1] and call["parts"][-1] == {"text": paper.PAPER_TASK}
    assert "Do NOT answer or solve anything" in call["system"] and "box_2d" in call["system"]
    assert (found["class"], found["year"], found["language"], found["max_marks"]) == ("10", "2025", "english", 13)
    numbers = [q["number"] for q in found["questions"]]
    assert numbers == ["1", "2", "3", "4"]
    first, second, third, fourth = found["questions"]
    assert first["marks"] == 1 and first["marks_text"] == "1 Mark"
    assert [o["letter"] for o in first["options"]] == ["a", "b"]
    assert second["marks_text"] == "1 × 4 = 4 Marks"
    assert second["figure"] == {"file": "paper", "page": 1, "box": [200, 100, 400, 300]}   # box_2d turned round
    assert third["kind"] == "short" and third["section"] == "A"           # no section: the one before it
    assert third["or"]["text"] == "Define resistivity."
    assert fourth["figure"] is None                                      # page 9 of a 2-page paper
    assert [s["id"] for s in found["sections"]] == ["A", "B"]
    assert found["sections"][1] == {"id": "B", "title": "SECTION B", "note": ""}
    saved = json.loads((tmp_path / "paper.json").read_text("utf-8"))
    assert saved["identity"] == paper.identity(paper_pdf, None, "auto", "") and saved["paper"] == found
    assert saved["key"] is None

    again = FakeSession()
    (reused, reused_key), maker_again, said_again = run_read(again, paper_pdf, None, tmp_path)
    assert reused == found and reused_key is None
    assert again.calls == [] and maker_again.made == 0                  # no call, no session
    assert said_again == [("Reusing the question paper read by the previous attempt", 20)]


def test_a_changed_language_or_rule_reads_again(tmp_path, paper_pdf):
    run_read(FakeSession(), paper_pdf, None, tmp_path)
    for changes in ({"language": "hindi"}, {"rules": "Answers in NCERT words."}):
        session = FakeSession()
        run_read(session, paper_pdf, None, tmp_path, **changes)
        assert session.kinds() == ["question paper"]
    hindi = FakeSession()
    (found, _), _, _ = run_read(hindi, paper_pdf, None, tmp_path / "hindi", language="hindi")
    assert found["language"] == "hindi" and '"hindi": the answers will be written in Hindi.' in hindi.calls[0]["system"]
    ruled = FakeSession()
    run_read(ruled, paper_pdf, None, tmp_path / "ruled", rules="Keep NCERT words.")
    assert ruled.calls[0]["system"].endswith("Keep NCERT words.")


def test_the_key_call_is_made_only_with_a_key(tmp_path, paper_pdf, key_pdf):
    session = FakeSession()
    (found, key), maker, said = run_read(session, paper_pdf, key_pdf, tmp_path)
    assert session.kinds() == ["question paper", "answer key"] and maker.made == 1
    assert said == [("Reading the question paper (PW AI)", 5), ("Reading the answer key (PW AI)", 12)]
    call = session.calls[1]
    assert call["parts"][0] == {"text": "FILE (key): Marking scheme.pdf"} and call["schema"] is paper.KEY_SCHEMA
    listing = call["parts"][-1]["text"]
    assert listing.startswith("THE QUESTION PAPER (code 31/1/1) HAS THESE QUESTIONS.")
    assert "\n1 (mcq; 1 Mark): Which is a displacement reaction?" in listing
    assert "\n3 (short; 3 Marks; has an OR choice): State Ohm's law." in listing
    assert "parts (a), (b), (c), (d)" in listing
    assert "EXACTLY as written" in call["system"] and "copy only the English one" in call["system"]
    assert key["kind"] == "marking_scheme" and key["code"] == "31/1/1" and key["file"] == "key"
    assert list(key["answers"]) == ["1", "4"]                           # "Q4" under the paper's number
    assert key["answers"]["4"]["points"] == ["Four chambers"]
    assert key["answers"]["4"]["figures"] == [{"file": "key", "page": 2, "box": [100, 100, 600, 500]}]
    saved = json.loads((tmp_path / "paper.json").read_text("utf-8"))
    assert saved["key"] == key and saved["key_done"] is True

    again = FakeSession()
    (_, reused_key), maker_again, _ = run_read(again, paper_pdf, key_pdf, tmp_path)
    assert reused_key == key and again.calls == [] and maker_again.made == 0


def test_an_uploaded_key_wins_over_the_papers_own_answers(tmp_path, paper_pdf, key_pdf):
    solved = copy.deepcopy(RAW_PAPER)
    solved["has_answers"] = True
    solved["answers"] = [{"number": "1", "answer": "(b) H_2 + Cl_2", "points": []},
                         {"number": "3", "answer": "V = IR", "points": ["Current is proportional to voltage."],
                          "figures": [{"page": 1, "box_2d": [10, 10, 20, 20]}]}]
    (_, own), _, _ = run_read(FakeSession(solved), paper_pdf, None, tmp_path / "own")
    assert own["file"] == "paper" and own["kind"] == "solutions" and own["code"] == "31/1/1"
    assert own["answers"]["1"]["answer"] == "(b) H_2 + Cl_2"
    assert own["answers"]["3"]["figures"] == [{"file": "paper", "page": 1, "box": [10, 10, 20, 20]}]

    (_, key), _, _ = run_read(FakeSession(solved), paper_pdf, key_pdf, tmp_path / "key")
    assert key["file"] == "key" and key["answers"]["1"]["answer"] == "(a) Zn + CuSO_4"
    assert "3" not in key["answers"]


def test_a_failed_key_read_keeps_the_paper_reading(tmp_path, paper_pdf, key_pdf):
    session = FakeSession(key_answer=ai.AIError("PW AI's answer was not readable"))
    with pytest.raises(model.AnswerError) as raised:
        run_read(session, paper_pdf, key_pdf, tmp_path)
    assert str(raised.value) == "The answer key could not be read. Press Try again, or make the copy without the key."
    assert session.kinds() == ["question paper", "answer key"]

    retry = FakeSession()
    (found, key), maker, said = run_read(retry, paper_pdf, key_pdf, tmp_path)
    assert retry.kinds() == ["answer key"] and maker.made == 1             # the paper is not paid for again
    assert said[0] == ("Reusing the question paper read by the previous attempt", 10)
    assert key["answers"]["1"]["answer"] == "(a) Zn + CuSO_4" and found["questions"]


def test_a_key_with_no_answers_is_refused(tmp_path, paper_pdf, key_pdf):
    with pytest.raises(model.AnswerError) as raised:
        run_read(FakeSession(key_answer={"kind": "answer_key", "answers": []}), paper_pdf, key_pdf, tmp_path)
    assert raised.value.code == "source" and "No answers were found in Marking scheme.pdf" in str(raised.value)


@pytest.mark.parametrize("code", ["budget", "sign_in"])
def test_a_spent_budget_or_sign_in_stops_as_it_is(tmp_path, paper_pdf, key_pdf, code):
    with pytest.raises(ai.AIError) as raised:
        run_read(FakeSession(ai.AIError("budget words", code)), paper_pdf, None, tmp_path / "paper")
    assert raised.value.code == code
    with pytest.raises(ai.AIError) as raised:
        run_read(FakeSession(key_answer=ai.AIError("words", code)), paper_pdf, key_pdf, tmp_path / "key")
    assert raised.value.code == code


@pytest.mark.parametrize("problem", [ai.AIError("PW AI failed (status 500)"), RuntimeError("socket closed")])
def test_other_failures_are_plain_words(tmp_path, paper_pdf, problem):
    with pytest.raises(model.AnswerError) as raised:
        run_read(FakeSession(problem), paper_pdf, None, tmp_path)
    assert str(raised.value) == "The question paper could not be read. Press Try again."
    assert not (tmp_path / "paper.json").exists()


def test_a_file_with_no_questions(tmp_path, paper_pdf):
    with pytest.raises(model.AnswerError) as raised:
        run_read(FakeSession({"questions": [], "subject": "Science"}), paper_pdf, None, tmp_path)
    assert str(raised.value) == "No questions were found in Science 31-1-1.pdf. Upload the question paper itself."
    assert raised.value.code == "source"


def test_a_word_paper_points_figures_at_its_pictures(tmp_path):
    source = sources.load("paper", "paper.docx", picture_docx())
    raw = {"questions": [{"number": "1", "marks": 1, "kind": "mcq", "text": "Which gas?", "figure": {"image": 1}},
                         {"number": "2", "marks": 1, "kind": "very_short", "text": "Name it.", "figure": {"image": 7}}]}
    session = FakeSession(raw)
    (found, _), _, _ = run_read(session, source, None, tmp_path)
    assert found["questions"][0]["figure"] == {"file": "paper", "image": 1}
    assert found["questions"][1]["figure"] is None                      # there is no picture 7
    assert "[PICTURE n] marker" in session.calls[0]["system"]
    assert [p.get("text") for p in session.calls[0]["parts"] if p.get("text", "").startswith("PICTURE")] == \
        ["PICTURE 1:", "PICTURE 2:"]


# ------------------------------------------------------------------ normalise
def test_normalise_cleans_numbers_marks_kinds_and_letters():
    raw = {"language": "हिन्दी", "max_marks": "80 Marks", "questions": [
        {"number": 7.0, "marks": "½", "kind": "Multiple Choice", "options": ["(A) one", "(B) two"], "text": "x"},
        {"number": "प्रश्न ८", "marks": "1/2", "kind": "riddle", "text": "y"},
        {"number": "12 A", "marks": True, "kind": "Assertion-Reason", "text": "z",
         "options": [{"letter": "", "text": "Both true"}, {"letter": "", "text": "A true"}]},
    ]}
    found = paper.normalise(raw, "auto")
    assert found["language"] == "hindi" and found["max_marks"] == 80
    first, second, third = found["questions"]
    assert (first["number"], first["marks"], first["marks_text"], first["kind"]) == ("7", 0.5, "½ Mark", "mcq")
    assert first["options"] == [{"letter": "a", "text": "one"}, {"letter": "b", "text": "two"}]
    assert (second["number"], second["marks"], second["kind"]) == ("8", 0.5, "other")
    assert (third["number"], third["marks"], third["kind"]) == ("12A", 0, "assertion_reason")
    assert [o["letter"] for o in third["options"]] == ["a", "b"]
    assert found["sections"] == [{"id": "", "title": "", "note": ""}]
    assert paper.normalise(raw, "english")["language"] == "english"      # the operator's choice wins
    assert paper.normalise({**raw, "language": "Tamil"}, "auto")["language"] == "english"


def test_normalise_boxes_and_refs():
    def figure(value):
        return paper.normalise({"questions": [{"number": "1", "text": "x", "figure": value}]}, "english")[
            "questions"][0]["figure"]

    assert figure({"page": 2, "box_2d": [100, 50, 400, 900]}) == {"file": "paper", "page": 2, "box": [50, 100, 900, 400]}
    assert figure({"page": 1, "box": [-20, 10, 1300, 500]}) == {"file": "paper", "page": 1, "box": [0, 10, 1000, 500]}
    assert figure({"page": 1, "box": [0.1, 0.2, 0.5, 0.6]}) == {"file": "paper", "page": 1, "box": [100, 200, 500, 600]}
    assert figure({"page": 1, "box": [500, 10, 400, 500]}) is None       # x0 after x1
    assert figure({"page": 1, "box": [10, 10, 10, 500]}) is None         # no width
    assert figure({"page": 0, "box": [10, 10, 100, 500]}) is None        # no page
    assert figure({"page": 1}) is None
    assert figure({"file": "key", "image": 3}) == {"file": "paper", "image": 3}   # the paper's own file
    assert figure("page 2") is None


def test_normalise_drops_repeated_numbers_and_says_so():
    raw = {"questions": [{"number": "1", "text": "first"}, {"number": "2", "text": "two"},
                         {"number": "Q1", "text": "first again (Hindi)"}, {"number": "", "text": "no number"}]}
    found = paper.normalise(raw, "english")
    assert [q["text"] for q in found["questions"]] == ["first", "two"]
    details = {f["check"]: f for f in found["read_findings"]}
    assert details["Repeated questions"] == {"check": "Repeated questions", "result": "attention",
                                             "detail": "Question 1 came twice in the paper's reading; "
                                                       "the second one was left out."}
    assert details["Question numbers"]["detail"] == "1 question had no number and was left out."
    assert found["read_findings"][0] in paper.check(found, None)


def test_normalise_choose_question_and_case_marks():
    parts = [{"label": f"({c})", "text": c, "marks": 1} for c in "abcde"]
    raw = {"questions": [
        {"number": "3", "kind": "case", "marks": 5, "text": "Case", "parts": parts,
         "choose": "Attempt any four of (a) to (e)"},
        {"number": "4", "kind": "case", "marks": 0, "text": "Case", "parts": parts[:4]},
        {"number": "5", "kind": "case", "marks": 4, "text": "Case",
         "parts": [{"label": "(i)", "marks": 1, "text": "a"}, {"label": "(ii)", "marks": 1, "text": "b"},
                   {"label": "(iii)", "marks": 2, "text": "c OR d"}]},
        {"number": "6", "kind": "long", "marks": 5, "text": "Long", "parts": parts[:2]},
    ]}
    three, four, five, six = paper.normalise(raw, "english")["questions"]
    assert (three["marks"], three["choose_count"], three["marks_text"]) == (4, 4, "1 × 4 = 4 Marks")
    assert len(three["parts"]) == 5                                       # every part still listed
    assert (four["marks"], four["marks_text"]) == (4, "1 × 4 = 4 Marks")  # marks from the parts
    assert five["marks_text"] == "4 Marks"                                # parts of different marks
    assert six["marks_text"] == "5 Marks"                                 # not a case question


def test_normalise_with_nothing_found():
    for raw in ({}, {"questions": "none"}, {"questions": [{"text": "no number"}]}, None):
        with pytest.raises(model.AnswerError) as raised:
            paper.normalise(raw, "english", name="notes.pdf")
        assert str(raised.value) == "No questions were found in notes.pdf. Upload the question paper itself."


def test_normalise_key_shapes():
    found = paper.normalise(RAW_PAPER, "english")
    as_dict = paper.normalise_key({"kind": "Answer Key", "answers": {"Q.1": "(a)", "2": {"answer": "(a) Rust"},
                                                                    "9": {"answer": ""}}}, found)
    assert as_dict["kind"] == "answer_key" and as_dict["file"] == "key"
    assert as_dict["answers"] == {
        "1": {"answer": "(a)", "points": [], "or_answer": "", "or_points": [], "figures": [], "or_figures": []},
        "2": {"answer": "(a) Rust", "points": [], "or_answer": "", "or_points": [], "figures": [], "or_figures": []}}
    unknown = paper.normalise_key({"answers": [{"number": "3", "answer": "V = IR", "points": ["V ∝ I"]}]}, found)
    assert unknown["kind"] == "solutions" and unknown["code"] == ""
    # an OR part PW AI gives as a second item of the same number is that question's choice, not dropped
    twice = paper.normalise_key({"kind": "solutions", "answers": [
        {"number": "1", "answer": "Main: Rust", "points": ["Iron reacts with air."]},
        {"number": "1", "answer": "OR: Copper", "points": ["Copper is displaced."]}]}, found)
    assert twice["answers"]["1"]["or_answer"] == "OR: Copper"
    assert twice["answers"]["1"]["or_points"] == ["Copper is displaced."] and len(twice["answers"]) == 1


def test_a_section_heading_or_the_paper_code_is_no_line_of_an_answer():
    # The team, 15 Dec 2026, on Q.14 of a copy: "bas ye beech m paper code vagera likha aa gya h". The file
    # prints "SECTION — B (SOLUTION KEY)   Code No. 31/1/1" at the top of the page after Q.14.
    for heading in ("SECTION — B (SOLUTION KEY) Code No. 31/1/1", "SECTION — A (SOLUTION KEY)", "Code No. 31/1/1",
                    "• Section C", "Paper Code: 30/2/1", "Page 3 of 13", "खण्ड – क",
                    "SECTION B — SHORT ANSWER TYPE QUESTIONS"):
        assert paper.running_line(heading), heading
    for answer in ("(a) Both A and R are true and R is correct explanation of the Assertion.", "Code 404",
                   "Section A of the Act applies to every company.", "Section modulus is larger for the I-beam.",
                   "Section B: Short answer questions are worth 3 marks each.", "H = I^2Rt", "2", "(b)", ""):
        assert not paper.running_line(answer), answer
    found = paper.normalise(RAW_PAPER, "english")
    key = paper.normalise_key({"kind": "solutions", "answers": [{
        "number": "1", "answer": "(a) Both A and R are true.\nSECTION — B (SOLUTION KEY) Code No. 31/1/1",
        "points": ["Evaluating Assertion (A) — True.", "SECTION — B (SOLUTION KEY) Code No. 31/1/1",
                   "Section A of the Act applies.\nCode No. 31/1/1"],
        "or_answer": "Code No. 31/1/1", "or_points": ["SECTION — C (SOLUTION KEY)"]}]}, found)
    assert key["answers"]["1"] == {"answer": "(a) Both A and R are true.", "or_answer": "", "or_points": [],
                                   "points": ["Evaluating Assertion (A) — True.", "Section A of the Act applies."],
                                   "figures": [], "or_figures": []}


# ------------------------------------------------------------------ check
def _paper(questions, max_marks=0, sections=None):
    raw = {"max_marks": max_marks, "questions": questions, "sections": sections or []}
    return paper.normalise(raw, "english")


def _q(number, marks=1, **extra):
    return {"number": number, "marks": marks, "kind": "short", "text": f"Question {number}", **extra}


def _by_check(findings, name):
    return [f for f in findings if f["check"] == name]


def test_check_numbering_gap_and_order():
    gap = paper.check(_paper([_q("1"), _q("2"), _q("4"), _q("5"), _q("8")]), None)
    assert _by_check(gap, "Question numbers") == [{"check": "Question numbers", "result": "attention",
                                                  "detail": "Questions 3, 6 and 7 were not found in the paper's reading."}]
    fine = paper.check(_paper([_q("1"), _q("2"), _q("3A"), _q("3B"), _q("4")]), None)
    assert _by_check(fine, "Question numbers") == [{"check": "Question numbers", "result": "ok",
                                                   "detail": "Questions 1 to 4 are all there, in order."}]
    order = paper.check(_paper([_q("1"), _q("3"), _q("2")]), None)
    assert "Out of order: question 2 comes after question 3." in [f["detail"] for f in order]


def test_check_marks_total_says_by_how_much():
    found = paper.check(_paper([_q("1", 1), _q("2", 3)], max_marks=6), None)
    assert _by_check(found, "Marks") == [{"check": "Marks", "result": "attention",
                                         "detail": "The questions add up to 4 marks, 2 fewer than the paper's 6. "
                                                   "Check that no question is missing or read with the wrong marks."}]
    more = paper.check(_paper([_q("1", 4), _q("2", 3)], max_marks=6,
                              sections=[{"id": "A", "note": "Attempt any one of questions 1 and 2."}]), None)
    # (one section listed, questions without one: they are in it)
    assert "1 more than the paper's 6. Some sections let students choose" in _by_check(more, "Marks")[0]["detail"]
    unknown = paper.check(_paper([_q("1", 2)]), None)
    assert _by_check(unknown, "Marks")[0]["result"] == "advice"


def test_check_a_file_numbered_by_part_and_printing_no_marks_raises_no_alarm():
    """15 Dec 2026, the team's sheet: ICSE solution files number by part ("1(a) & 1(b)", "1(i)(a)") and print
    no marks. Every copy was marked "needs a look" for questions 1 to 4 "not found" and "no marks read"."""
    numbers = ["1(a) & 1(b)", "1(c), 1(d) & 1(e)", "2(a) & 2(b)", "3(i)(a)", "4 (a)", "5(ii)", "6(c) & 7(a)",
               "7(b) & 7(c)", "8(a)"]
    found = paper.check(_paper([_q(n, 0) for n in numbers]), None)
    assert _by_check(found, "Question numbers") == [{"check": "Question numbers", "result": "ok",
                                                    "detail": "Questions 1(a) & 1(b) to 8(a) are all there, in order."}]
    assert _by_check(found, "Marks") == [{"check": "Marks", "result": "advice",
                                         "detail": "The file prints no marks for its questions."}]
    # English papers number their parts "1.1", "1.I", "1.(v)" (rows 49, 50, 58, 63): question 1 is there.
    for dotted in (["1.1", "1.2", "2.1", "2.2", "3"], ["1.I", "1.II", "2.I", "3"], ["1.(i)", "1.(v)", "2", "2.(ii)", "3.(i)"]):
        assert _by_check(paper.check(_paper([_q(n, 0) for n in dotted]), None), "Question numbers")[0]["result"] == "ok"
    gap = paper.check(_paper([_q("1(a) & 1(b)", 0), _q("4(i)(a)", 0)]), None)
    assert "Questions 2 and 3 were not found" in _by_check(gap, "Question numbers")[0]["detail"]
    some = paper.check(_paper([_q("1", 2), _q("2", 0)], max_marks=2), None)
    assert _by_check(some, "Marks")[0] == {"check": "Marks", "result": "attention",
                                          "detail": "No marks were read for question 2."}
    # An ICSE solutions file answers all seven questions of "attempt any four": more than the maximum, no fault.
    more = _by_check(paper.check(_paper([_q("1", 40), _q("2", 10), _q("3", 10)], max_marks=50), None), "Marks")
    assert more == [{"check": "Marks", "result": "advice",
                     "detail": "The questions add up to 60 marks, 10 more than the paper's 50. A paper that lets "
                               "students choose questions adds up to more when every question is answered."}]
    fewer = _by_check(paper.check(_paper([_q("1", 40)], max_marks=50), None), "Marks")
    assert fewer[0]["result"] == "attention" and "10 fewer" in fewer[0]["detail"]
    said = _by_check(paper.check(_paper([_q("1", 40), _q("2", 20)], max_marks=50,
                                        sections=[{"id": "A", "note": "All questions are compulsory."}]), None), "Marks")
    assert said[0]["result"] == "attention" and "Check that no question is missing" in said[0]["detail"]


def test_check_an_internal_choice_and_a_choose_question_count_once():
    parts = [{"label": f"({c})", "text": c, "marks": 1} for c in "abcde"]
    questions = [_q("1", 3, **{"or": {"text": "The other question", "parts": []}}),
                 {"number": "2", "kind": "case", "marks": 0, "text": "Case", "parts": parts, "choose_count": 4}]
    found = paper.check(_paper(questions, max_marks=7), None)
    assert _by_check(found, "Marks")[0]["result"] == "ok"
    assert _by_check(found, "Part marks")[0]["result"] == "ok"


def test_check_options_and_part_marks():
    questions = [{"number": "1", "kind": "mcq", "marks": 1, "text": "Pick one", "options": []},
                 {"number": "2", "kind": "short", "marks": 4, "text": "Parts",
                  "parts": [{"label": "(a)", "text": "a", "marks": 1}, {"label": "(b)", "text": "b", "marks": 2}]}]
    found = paper.check(_paper(questions, max_marks=5), None)
    assert _by_check(found, "Options")[0] == {"check": "Options", "result": "attention",
                                              "detail": "No options were read for multiple-choice question 1."}
    assert _by_check(found, "Part marks")[0]["detail"] == ("Question 2: the parts add up to 3 marks, "
                                                           "but the question carries 4 marks.")


def test_a_solutions_file_without_the_questions_is_advice_not_attention():
    """Run 29 (9 Dec 2026): a solutions file gives "Question 1 [1 Mark]" and the answers, no questions or
    options. Missing options are expected there; on a real paper they still need a look."""
    questions = [{"number": "1", "kind": "mcq", "marks": 1, "text": "Question 1", "options": []},
                 {"number": "2", "kind": "mcq", "marks": 1, "text": "Q.2", "options": []},
                 {"number": "3", "kind": "short", "marks": 2, "text": "Question 3 [2 Marks]"}]
    [options] = _by_check(paper.check(_paper(questions, max_marks=4), None), "Options")
    assert options["result"] == "advice"
    assert options["detail"].startswith("The file gives the solutions but not the questions, so it shows no options "
                                        "for multiple-choice questions 1 and 2")
    questions[2]["text"] = "Find the HCF of 144 and 198."                # a real question: the paper itself
    assert _by_check(paper.check(_paper(questions, max_marks=4), None), "Options")[0]["result"] == "attention"
    assert all(paper.without_text({"text": t}) for t in ("Question 1", "Q.12", "प्रश्न 4", "Question 36 (4 Marks)", ""))
    assert not any(paper.without_text({"text": t}) for t in ("Define osmosis.", "If 2 is a zero of kx² + 3x + k"))


def test_check_the_key_code_and_coverage():
    found = paper.normalise({**RAW_PAPER, "code": "31/1/1"}, "english")
    key = paper.normalise_key({"kind": "answer_key", "code": "31/2/1", "answers": [
        {"number": "1", "answer": "(a)"}, {"number": "2", "answer": "(i) b"}, {"number": "40", "answer": "x"}]}, found)
    findings = paper.check(found, key)
    assert {"check": "Key code", "result": "attention",
            "detail": "The key is for paper 31/2/1, the paper is 31/1/1."} in findings
    assert {"check": "Key answers", "result": "advice",
            "detail": "The key has no answer for questions 3 and 4; PW AI answers them itself."} in findings
    assert {"check": "Key answers", "result": "attention",
            "detail": "The key has answers for question 40, which is not in the paper."} in findings
    same = paper.normalise_key({"code": "31 / 1 / 1", "answers": {str(n): "x" for n in range(1, 5)}}, found)
    findings = paper.check(found, same)
    assert _by_check(findings, "Key code")[0]["result"] == "ok"
    assert _by_check(findings, "Key answers") == [{"check": "Key answers", "result": "ok",
                                                   "detail": "The key answers every question in the paper."}]


def _placed(*items) -> dict:
    return {"questions": [{"number": number, "section": section, "page": page} for number, section, page in items]}


def _order(found: dict) -> list[str]:
    return [f'{q["number"]}{q["section"]}' for q in found["questions"]]


def test_a_question_read_out_of_its_place_is_put_back_between_its_neighbours():
    # 15 Dec 2026, run 62: Q.30 came from a second reading and was printed last, after Q.38, under no section.
    found = _placed(("28", "C", 0), ("29", "C", 0), ("31", "C", 0), ("32", "D", 0), ("33", "D", 0), ("34", "D", 0),
                    ("35", "D", 0), ("36", "E", 0), ("30", "", 0))
    ordered, moved = paper.in_order(found)
    assert moved == ["30"] and _order(ordered) == ["28C", "29C", "30C", "31C", "32D", "33D", "34D", "35D", "36E"]
    assert found["questions"][-1] == {"number": "30", "section": "", "page": 0}      # the reading itself is not changed
    # run 66: Q.18 read under the next section, so printed after Q.21
    found = _placed(("15", "A", 0), ("16", "A", 0), ("17", "B", 0), ("19", "B", 0), ("20", "B", 0), ("21", "B", 0),
                    ("18", "C", 0), ("22", "C", 0), ("23", "C", 0))
    ordered, moved = paper.in_order(found)
    assert moved == ["18"] and _order(ordered) == ["15A", "16A", "17B", "18B", "19B", "20B", "21B", "22C", "23C"]
    # run 78: a paper numbered by part; a question that keeps a section of the questions around it keeps it
    found = _placed(("1 (i)", "A", 1), ("1 (ii)", "A", 1), ("2 (i)", "B", 2), ("2 (ii)", "B", 3), ("4 (i)", "B", 3),
                    ("5 (i)", "B", 4), ("7 (i)", "C", 5), ("8", "C", 5), ("3 (i)", "", 0), ("6 (i)", "C", 0))
    ordered, moved = paper.in_order(found)
    assert moved == ["3 (i)", "6 (i)"]
    assert _order(ordered) == ["1 (i)A", "1 (ii)A", "2 (i)B", "2 (ii)B", "3 (i)B", "4 (i)B", "5 (i)B", "6 (i)C",
                               "7 (i)C", "8C"]


def test_a_paper_whose_numbers_do_not_run_upward_keeps_the_order_it_was_read_in():
    in_place = _placed(*[(str(n), "A", 0) for n in range(1, 9)])
    assert paper.in_order(in_place) == (in_place, [])
    # each section starts at 1 again
    restart = _placed(*[(str(n), "A", 0) for n in range(1, 7)], ("1", "B", 0), ("2", "B", 0))
    assert paper.in_order(restart) == (restart, [])
    # lettered questions
    lettered = _placed(("A1", "A", 0), ("A2", "A", 0), ("B1", "B", 0), ("A3", "A", 0))
    assert paper.in_order(lettered) == (lettered, [])
    # the file itself prints Q.3 after Q.8: its page says so
    printed = _placed(("1", "A", 1), ("2", "A", 1), ("4", "A", 2), ("5", "A", 2), ("6", "A", 3), ("7", "A", 3),
                      ("8", "A", 3), ("3", "A", 4))
    assert paper.in_order(printed) == (printed, [])
    # too many out of place to be a slip of the reading
    mixed = _placed(*[(str(n), "A", 0) for n in (5, 6, 7, 8, 1, 2, 3, 4)])
    assert paper.in_order(mixed) == (mixed, [])
    assert paper.in_order({"questions": []}) == ({"questions": []}, [])


def test_a_bare_number_read_beside_its_own_parts_is_the_part_the_key_answers():
    # row 63, 15 Dec 2026: the file labels Q.2.(i) as just "2"; the reading kept "2" and "2.(ii)", the key read
    # "2", "2.(i)" and "2.(ii)", so Q.2.(i)'s own answer was left out and "2" mixed both parts.
    found = {"questions": [{"number": "1", "text": ""}, {"number": "2", "text": ""},
                           {"number": "2.(ii)", "text": ""}, {"number": "3", "text": ""}]}
    key = {"answers": {"1": {"answer": "a"}, "2": {"answer": "both"}, "2.(i)": {"answer": "first"},
                       "2.(ii)": {"answer": "second"}, "3": {"answer": "c"}}}
    named, key_named, renamed = paper.first_part_named(found, key)
    assert renamed == ["2.(i)"]
    assert [q["number"] for q in named["questions"]] == ["1", "2.(i)", "2.(ii)", "3"]
    assert "2" not in key_named["answers"] and key_named["answers"]["2.(i)"] == {"answer": "first"}
    assert [q["number"] for q in found["questions"]] == ["1", "2", "2.(ii)", "3"]     # the reading is not changed
    # a question with its own parts or words, a number with no siblings, or two unread parts: left as read
    for question in ({"number": "2", "parts": ["(a)"]}, {"number": "2", "text": "Explain."}):
        same = {"questions": [question, {"number": "2.(ii)"}]}
        assert paper.first_part_named(same, key) == (same, key, [])
    alone = {"questions": [{"number": "2"}, {"number": "3"}]}
    assert paper.first_part_named(alone, key) == (alone, key, [])
    two = {"answers": {"2": {}, "2.(i)": {}, "2.(iii)": {}, "2.(ii)": {}}}
    pair = {"questions": [{"number": "2"}, {"number": "2.(ii)"}]}
    assert paper.first_part_named(pair, two) == (pair, two, [])
    assert paper.first_part_named(pair, None) == (pair, None, [])
