"""Solved answer copies: a question paper (PDF or Word), and the team's answer key when there is one,
become a Word answer copy and a quality report (engines/answers.py, answer_service.py and their
wiring). PW AI is replaced by a fake: nothing is paid. The runner's own tests put stand-ins in place
of the six step modules (note_studio/answers); the tests at the bottom use the real ones."""
from __future__ import annotations

import base64
import copy as copying
import hashlib
import importlib
import io
import json
import types
import zipfile
from pathlib import Path
from urllib.parse import unquote

import pytest

from note_studio import answer_service, categories, db, guides, job_queue, make_service, models, note_types
from note_studio import answers as answers_package
from note_studio import requirements, whats_new
from note_studio.answers import model
from note_studio.engines import answers as engine

STEPS = ("sources", "paper", "answer", "checks", "figures", "docx_writer")
PAPER_NAME = "Science 31-1-1.pdf"
PAPER_TEXT = ("CBSE Class 10 Science (Code No. 31/1/1) 2025\nTime: 3 hours    Max. Marks: 3\nSECTION A\n"
              "1. Name the gas that plants give out in sunlight. [1]\n2. Write the chemical formula of water. [1]\n"
              "3. Why does the sky look blue? [1]")

from note_studio.answers.figures import asked_drawings as REAL_ASKED_DRAWINGS  # noqa: E402  the stand-ins use it


# ------------------------------------------------------------------ files
_PDFS: dict = {}
_WORDS: dict = {}


def pdf(text: str) -> bytes:
    """A small PDF; the same text gives the same bytes (PyMuPDF writes a new file ID on every save)."""
    import fitz

    if text not in _PDFS:
        with fitz.open() as doc:
            doc.new_page().insert_text((72, 72), text)
            _PDFS[text] = doc.tobytes()
    return _PDFS[text]


def word(text: str) -> bytes:
    """A Word file (python-docx); the same text gives the same bytes in one test session."""
    from docx import Document

    if text not in _WORDS:
        document = Document()
        for line in text.splitlines():
            document.add_paragraph(line)
        out = io.BytesIO()
        document.save(out)
        _WORDS[text] = out.getvalue()
    return _WORDS[text]


def png() -> bytes:
    """A small line drawing (a box with a cross), as PNG."""
    import fitz

    pixmap = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 240, 160), False)
    pixmap.clear_with(255)
    for x in range(30, 210):
        for y in (30, 31, 129, 130):
            pixmap.set_pixel(x, y, (0, 0, 0))
    for y in range(30, 131):
        for x in (30, 31, 209, 210, 30 + (y - 30) * 18 // 10):
            pixmap.set_pixel(min(x, 239), y, (0, 0, 0))
    return pixmap.tobytes("png")


def kind_of(name: str, data: bytes) -> str:
    """The stand-in for sources.kind_of: a PDF, or a ZIP that holds a Word document."""
    if data[:5] == b"%PDF-":
        return "pdf"
    if data[:4] == b"PK\x03\x04":
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                return "docx" if "word/document.xml" in archive.namelist() else ""
        except zipfile.BadZipFile:
            return ""
    return ""


def _zip(entries: dict) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, data in entries.items():
            archive.writestr(name, data)
    return buffer.getvalue()


# ------------------------------------------------------------------ what the stand-ins give back
def _question(number: str, section: str, marks: int, text: str) -> dict:
    return {"number": number, "section": section, "marks": marks, "marks_text": model.marks_text(marks),
            "kind": "short", "text": text, "options": [], "parts": [], "choose": "", "or": None, "figure": None,
            "asks_diagram": False, "page": 1}


PAPER = {"board": "CBSE", "class": "10", "subject": "Science", "code": "31/1/1", "year": "2025", "set": "",
         "time": "3 hours", "max_marks": 6, "language": "english", "has_answers": False,
         "sections": [{"id": "A", "title": "SECTION A", "note": ""}, {"id": "B", "title": "SECTION B", "note": ""}],
         "questions": [_question("1", "A", 1, "Name the gas that plants give out in sunlight."),
                       _question("2", "A", 2, "Write the chemical formula of water."),
                       _question("3", "B", 3, "Draw a labelled diagram of the human respiratory system.")]}
KEY = {"kind": "marking_scheme", "code": "31/1/1",
       "answers": {n: {"answer": a, "points": [], "or_answer": "", "or_points": [], "figures": []}
                   for n, a in (("1", "Oxygen"), ("2", "H_2O"), ("3", "The labelled diagram"))}}
COPY = {
    "header": model.header_line(PAPER), "title": model.title_line(PAPER), "subtitle": "Solved Answer Copy",
    "meta": model.meta_line(PAPER), "language": "english",
    "sections": [
        {"heading": "SECTION — A", "questions": [
            {"number": "1", "suffix": "", "marks": "1 Mark", "ans": ["Oxygen"],
             "blocks": [{"type": "bullet", "label": "Reason:", "text": "Photosynthesis gives out O_2."},
                        {"type": "figure", "id": "f1"}]},
            {"number": "2", "suffix": "", "marks": "2 Marks", "ans": ["H_2O_2"],
             "blocks": [{"type": "equation", "text": "2H_2 + O_2 → 2H_2O"}]}]},
        {"heading": "SECTION — B", "questions": [
            {"number": "3", "suffix": "", "marks": "3 Marks", "ans": ["The labelled diagram below."],
             "blocks": [{"type": "figure", "id": "f2"}, {"type": "figure", "id": "f3"}]}]}],
    "figures": {
        "f1": {"kind": "biology", "description": "A leaf giving out oxygen", "labels": ["Leaf", "O_2"],
               "caption": "Fig. 1: A leaf in sunlight", "ref": {"file": "paper", "page": 1, "box": [100, 100, 900, 500]},
               "question": "1"},
        "f2": {"kind": "biology", "description": "Human respiratory system, front view",
               "labels": ["Trachea", "Lungs", "Diaphragm"], "caption": "Fig. 2: Human respiratory system", "ref": None,
               "question": "3"},
        "f3": {"kind": "map", "description": "Outline map of India with Delhi marked", "labels": ["Delhi"],
               "caption": "Fig. 3: Delhi", "ref": None, "question": "3"}},
}


def _saved(folder, name: str, make):
    """A step's saved work, as the real modules keep it in the run folder; made (and paid for) once."""
    path = Path(folder) / name
    if path.is_file():
        return json.loads(path.read_text(encoding="utf-8"))
    value = make()
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
    return value


class Stand:
    """The six step modules, standing in. Each paid step asks the fake PW AI once (its kind is the
    system text) and saves its work under the real modules' file names, so Try again pays nothing."""

    def __init__(self):
        self.seen: dict = {}
        self.fail: dict = {}            # step -> the exception it raises
        self.undrawn = False            # PW AI's drawing fails its label check: a box although drawing was on
        self.doubts: list = []          # where PW AI doubts the key
        self.word_fails = 0             # times the Word step fails before it works
        self.missing: list = []         # questions the coverage check finds the reading lost
        self.fix = False                # the final check offers a notation fix

    def _raise(self, step: str) -> None:
        if step in self.fail:
            raise self.fail[step]

    def modules(self) -> dict:
        ns = types.SimpleNamespace
        return {"sources": ns(kind_of=kind_of, load=self.load),
                "paper": ns(read=self.read, check=lambda paper, key: [
                    {"check": "Questions in order", "result": "ok", "detail": "1 to 3"}]),
                "answer": ns(write=self.write),
                "checks": ns(tidy=lambda copy, paper=None: (copy, ["Q2: a doubled space was taken out."]),
                             local=self.local),
                "coverage": ns(ensure=self.ensure),
                "final_check": ns(run=self.final, findings=self.final_findings),
                "figures": ns(resolve=self.resolve, asked_drawings=self.asked_drawings),
                "docx_writer": ns(build=self.build, PRINTERS=("word", "google"))}

    def load(self, role, name, data):
        if data.startswith(b"%PDF-1.4 locked"):
            raise model.AnswerError(f"{name} is locked with a password. Upload an unlocked copy.", "source")
        return types.SimpleNamespace(role=role, name=name, kind=kind_of(name, data), data=data, pages=3,
                                     text=f"{role} text", pictures=[], sha256=hashlib.sha256(data).hexdigest(),
                                     ai_parts=lambda: [{"text": f"FILE ({role}): {name}"}])

    def read(self, get_session, models_, paper_source, key_source, *, language, rules, folder, say):
        self.seen["paper"] = {"models": models_, "paper": paper_source, "key": key_source, "language": language,
                              "rules": rules}
        self._raise("paper")

        def ask():
            get_session().json("paper", models_, "paper", paper_source.ai_parts(), {"type": "object"})
            return {"paper": PAPER, "key": KEY if key_source is not None else None}
        saved = _saved(folder, "paper.json", ask)
        return copying.deepcopy(saved["paper"]), copying.deepcopy(saved["key"])

    def write(self, get_session, models_, paper, key, sources, *, rules, diagrams, folder, say):
        self.seen["answers"] = {"models": models_, "key": key, "rules": rules, "diagrams": diagrams,
                                "sources": sources}
        self._raise("answers")

        def ask():
            get_session().json("answers", models_, "answers", [{"text": "answer every question"}], {"type": "object"})
            return COPY
        written = copying.deepcopy(_saved(folder, "answers-01.json", ask))
        written["doubts"] = list(self.doubts) or written.get("doubts") or []
        return written

    def local(self, paper, key, copy):
        self.seen["local"] = copy["sections"][0]["questions"][1]["ans"]
        return [{"check": "Every question answered", "result": "ok", "detail": "3 of 3"}]

    def ensure(self, get_session, models_, paper_source, key_source, paper, key, *, language, rules, folder, say, also=None):
        """The reading checked against the file (concise notes' source coverage), saved like the real one."""
        self.seen["coverage"] = {"models": models_, "paper": paper_source, "key": key_source}
        self._raise("coverage")

        def ask():
            get_session().json("coverage", models_, "coverage", paper_source.ai_parts(), {"type": "object"})
            return {"missing": list(self.missing)}
        found = _saved(folder, "coverage.json", ask)
        if found["missing"]:
            return paper, key, [{"check": "Every question of the file read", "result": "attention",
                                 "detail": f"The file has questions {', '.join(found['missing'])}, but they were not "
                                           "read. Press Try again: what is missing is read again."}]
        return paper, key, [{"check": "Every question of the file read", "result": "ok",
                             "detail": f"{len(paper['questions'])} questions read."}]

    def final(self, get_session, models_, copy, pdf_path, reprint, *, folder, say):
        """The printed PDF checked page by page (concise notes' final check); a notation fix is printed again."""
        self.seen["final"] = {"models": models_, "pdf": Path(pdf_path).name}
        self._raise("final")

        def ask():
            get_session().json("final", models_, "final", [{"text": "every page"}], {"type": "object"})
            return {"reviewed": True}
        _saved(folder, "final_check.json", ask)
        if self.fix:
            fixed = copying.deepcopy(copy)
            fixed["sections"][0]["questions"][1]["ans"] = ["H_2O"]
            if reprint(fixed) is not None:
                copy.clear()
                copy.update(fixed)
        return {"verdict": "passed", "reviewed_pages": [1], "blocking": [], "remarks": [],
                "corrections": 1 if self.fix else 0}

    @staticmethod
    def final_findings(outcome):
        return [{"check": "Final check of the printed copy (as for concise notes)", "result": "ok",
                 "detail": f"All {len(outcome['reviewed_pages'])} page inspected: nothing wrong."}]

    @staticmethod
    def asked_drawings(copy, paper):
        return REAL_ASKED_DRAWINGS(copy, paper)

    def resolve(self, get_session, models_, copy, sources, *, draw, folder, say):
        self.seen["figures"] = {"models": models_, "draw": draw}
        self._raise("figures")
        folder = Path(folder)
        saved = folder / "figures.json"
        if saved.is_file():
            return json.loads(saved.read_text(encoding="utf-8"))
        (folder / "figures").mkdir(exist_ok=True)
        out = {}
        for ident, figure in copy["figures"].items():
            path, source, problems, cost = folder / "figures" / f"{ident}.png", "box", [], 0.0
            if figure.get("ref"):
                path.write_bytes(png())
                source = "file"
            elif figure["kind"] == "map":
                problems = ["Maps are marked by hand: the places are listed in the box."]
            elif not draw:
                problems = ["Drawing by PW AI is off for this run, so the team draws it in the box."]
            else:
                path.write_bytes(get_session().image(models_["figures"], figure["description"]))
                source, cost = "ai", 1.0
                if self.undrawn:
                    source, problems = "box", ['label missing: "Trachea"']
            out[ident] = {"id": ident, "source": source, "path": str(path) if source != "box" else "",
                          "width_cm": 9.0, "problems": problems, "cost_inr": cost}
        saved.write_text(json.dumps(out), encoding="utf-8")
        return out

    def build(self, copy, figures, out_path, *, logo=True, printer="word"):
        from docx import Document

        if printer != "word":                     # the copy laid out for Google to print (the PDF)
            self.seen.setdefault("printed_copies", []).append((Path(out_path).parent.name, printer, logo))
        else:
            self.seen["docx"] = {"title": copy["title"], "logo": logo, "figures": figures,
                                 "ans": copy["sections"][0]["questions"][1]["ans"]}
        if self.word_fails:
            self.word_fails -= 1
            raise model.AnswerError("The Word file was not made: the disk is full.")
        document = Document()
        document.add_paragraph(copy["title"] + ("" if printer == "word" else " (laid out for Google)"))
        for question in model.copy_questions(copy):
            document.add_paragraph(f"Q.{question['number']}  [{question['marks']}]")
        document.save(str(out_path))
        boxes = sum(1 for f in figures.values() if f["source"] == "box")
        return {"questions": len(model.copy_questions(copy)), "est_pages": 2, "equations": 1, "tables": 0,
                "figures_placed": len(figures) - boxes, "boxes": boxes, "sub_runs": 4, "sup_runs": 0}


# ------------------------------------------------------------------ PW AI, faked
TRUE_WORDS = {"ok", "usable", "passed", "pass", "acceptable", "correct", "readable", "matches", "complete", "good",
              "fits", "valid"}
NO_ITEMS = {"options", "parts", "corrections", "changes", "fixes", "key_doubts", "doubts", "problems", "issues",
            "findings", "missing", "misspelled", "extra", "faults", "wrong", "errors", "skipped", "applied", "points",
            "or_points", "refs", "warnings", "pictures"}
WORDS = {"board": "CBSE", "class": "10", "subject": "Science", "code": "31/1/1", "year": "2025", "set": "",
         "time": "3 hours", "language": "english", "number": "1", "question": "1", "section": "A", "id": "A",
         "marks_text": "1 Mark", "marks": "1 Mark", "title": "SECTION A", "heading": "SECTION — A",
         "header": "CBSE Class 10 · Science · Code No. 31/1/1", "subtitle": "Solved Answer Copy",
         "meta": "Time: 3 hours · Max. Marks: 3", "label": "Reason:", "marker": "1.", "answer": "Oxygen",
         "ans": "Oxygen", "type": "bullet", "kind": "short", "result": "ok", "suffix": "", "choose": "", "note": "",
         "caption": "Fig. 1: A green leaf", "description": "A green leaf in sunlight, labelled", "labels": "Leaf",
         "file": "paper"}


def instance(schema, name: str = ""):
    """A small answer that fits a request's schema, with likely values for the answer copy's fields."""
    if not isinstance(schema, dict):
        return None
    if schema.get("anyOf"):
        return instance(schema["anyOf"][0], name)
    if (schema.get("nullable") and name) or name == "ref":            # no diagram in the file: PW AI draws it
        return None
    kind = schema.get("type") or "object"
    if isinstance(kind, list):
        kind = next((k for k in kind if str(k).lower() != "null"), "string")
    kind = str(kind).lower()
    if schema.get("enum"):
        choices = list(schema["enum"])
        return WORDS.get(name) if WORDS.get(name) in choices else choices[0]
    if kind == "object":
        return {key: instance(value, key) for key, value in (schema.get("properties") or {}).items()}
    if kind == "array":
        if name in NO_ITEMS:
            return []
        if name == "box":
            return [100, 100, 900, 900]
        item = schema.get("items") or {"type": "string"}
        first = instance(item, name)
        kinds = ((item.get("properties") or {}).get("type") or {}).get("enum") or []
        if name == "blocks" and "figure" in kinds:                       # an explanation line, then a diagram
            return [first, {**first, "type": "figure"}]
        return [first]
    if kind == "boolean":
        return name in TRUE_WORDS
    if kind in ("integer", "number"):
        return 1
    return WORDS.get(name, "Plants give out oxygen in sunlight.")


class FakePW:
    """pw_access.gemini_generate and gemini_image. A stand-in names its call in the system text
    ("paper", "coverage", "answers", "final"); a real step is answered from its request's schema."""
    STAND_IN = ("paper", "coverage", "answers", "final")

    def __init__(self):
        self.calls: list[dict] = []
        self.fail: dict = {}            # kind -> the proxy's error text

    def gemini_generate(self, token_provider, *, model, request, filename="", input_unit="", count=None, task_id=""):
        import pw_access

        system = "".join(p.get("text", "") for p in (request.get("systemInstruction") or {}).get("parts") or [])
        kind = system if system in self.STAND_IN else "real"
        self.calls.append({"kind": kind, "model": model, "count": count, "task_id": task_id,
                           "token": token_provider(), "filename": filename})
        if kind in self.fail:
            raise pw_access.PWAccessError(self.fail[kind])
        schema = (request.get("generationConfig") or {}).get("responseSchema") or {}
        answer = instance(schema) if kind == "real" else {"ok": True}
        return {"candidates": [{"content": {"parts": [{"text": json.dumps(answer, ensure_ascii=False)}]},
                                "finishReason": "STOP"}], "cost_inr": 2.0}

    def gemini_image(self, token_provider, *, prompt, model, filename="", task_id="", **_kw):
        import pw_access

        self.calls.append({"kind": "figure", "model": model, "count": None, "task_id": task_id,
                           "token": token_provider(), "filename": filename})
        if "figure" in self.fail:
            raise pw_access.PWAccessError(self.fail["figure"])
        return {"result": {"image_base64": base64.b64encode(png()).decode()}, "cost_inr": 1.0}

    def kinds(self) -> list[str]:
        return [c["kind"] for c in self.calls]


@pytest.fixture
def fake(monkeypatch):
    from note_studio import engine_catalog
    from note_studio.typeset import ai

    engine_catalog.put_shortnotes_on_path()
    import pw_access

    found = FakePW()
    monkeypatch.setattr(pw_access, "gemini_generate", found.gemini_generate)
    monkeypatch.setattr(pw_access, "gemini_image", found.gemini_image)
    monkeypatch.setattr(make_service, "typeset_token", lambda: (lambda: "test-token"))
    monkeypatch.setattr(ai, "RETRY_PAUSE", 0.0)
    return found


PRINTED: list = []


@pytest.fixture(autouse=True)
def printed(monkeypatch):
    """The PDF is printed by Google in the app; here a stand-in writes a one-page PDF."""
    PRINTED.clear()

    def make_pdf(docx, pdf, say):
        import fitz

        document = fitz.open()
        document.new_page()
        document.save(str(pdf))
        PRINTED.append(Path(docx).name)
        return 1

    monkeypatch.setattr(answer_service, "make_pdf", make_pdf)
    return PRINTED


@pytest.fixture
def pw(fake):
    yield fake
    job_queue.wait_idle(120)


@pytest.fixture
def stand(monkeypatch):
    found = Stand()
    for name, module in found.modules().items():
        monkeypatch.setattr(answers_package, name, module, raising=False)
    return found


@pytest.fixture
def kinds(monkeypatch):
    """The real sources.kind_of when that module is here; until then the stand-in, with the same rule."""
    try:
        importlib.import_module("note_studio.answers.sources")
    except ImportError:
        monkeypatch.setattr(answers_package, "sources", types.SimpleNamespace(kind_of=kind_of), raising=False)


def _token():
    return lambda: "test-token"


def _make(tmp_path, paper=(PAPER_NAME, None), key=None, pdf_maker=None, **changes):
    order = {stage: models.default_order("answer_copy", stage) for stage in models.stages("answer_copy")}
    settings = engine.Settings(models=order, **changes)
    steps = []
    result = engine.make((paper[0], paper[1] if paper[1] is not None else pdf(PAPER_TEXT)), key, tmp_path / "run",
                         settings, token_provider=_token, step=lambda text, pct=None: steps.append((text, pct)),
                         pdf_maker=pdf_maker)
    return result, steps


class SignInNeeded(RuntimeError):
    """Named as signin.SignInNeeded, which gdoc_service raises with no Google sign-in."""


def test_the_pdf_comes_after_the_word_file_and_a_failed_pdf_leaves_the_word_file(tmp_path, fake, stand):
    printed = []

    def printer(docx, target, say):
        say("Google is not ready to print the PDF yet; waiting 10 s")
        printed.append((docx.name, target.name))
        xml = zipfile.ZipFile(docx).read("word/document.xml").decode("utf-8")
        assert docx.parent.name == "print_copy" and docx.parent != target.parent     # the copy laid out for Google
        assert "(laid out for Google)" in xml
        target.write_bytes(b"%PDF-1.4 stand-in")
        return 21

    result, steps = _make(tmp_path, pdf_maker=printer)
    assert result.state == "complete", result.message
    assert stand.seen["printed_copies"] == [("print_copy", "google", True)]
    assert not any(path.name == "print_copy" for path in tmp_path.rglob("*"))         # removed after printing
    assert [(o["kind"], o["label"]) for o in result.outputs] == [
        ("docx", "CBSE_Class10_Science_31-1-1_2025_Answer_Copy.docx"),
        ("pdf", "CBSE_Class10_Science_31-1-1_2025_Answer_Copy.pdf")]
    assert printed == [("CBSE_Class10_Science_31-1-1_2025_Answer_Copy.docx",
                        "CBSE_Class10_Science_31-1-1_2025_Answer_Copy.pdf")]
    assert ("Making the PDF: Google prints the answer copy", 92) in steps
    assert ("Google is not ready to print the PDF yet; waiting 10 s", None) in steps
    [check] = [c for c in result.report["checks"] if c["check"] == "PDF file"]
    assert check == {"check": "PDF file", "result": "ok", "detail": "CBSE_Class10_Science_31-1-1_2025_Answer_Copy.pdf:"
                     " 21 pages, printed by Google Docs."}
    assert result.report["verdict"] == "passed"

    for problem, words in ((RuntimeError("Google did not print the PDF (status 500)"),
                            "Google did not print the PDF (status 500)"),
                           (SignInNeeded("Sign in with Google in Settings"), "Google is not signed in (Settings → Sign in)")):
        def failing(docx, target, say, problem=problem):
            raise problem

        result, _steps = _make(tmp_path / problem.__class__.__name__, pdf_maker=failing)
        assert result.state == "complete" and [o["kind"] for o in result.outputs] == ["docx"]
        assert result.report["verdict"] == "needs_attention"
        assert {"check": "PDF file", "result": "attention",
                "detail": f"The PDF could not be made: {words}. The Word file is ready; press Try again to make the "
                          "PDF (no AI cost)."} in result.report["checks"]


FORM = {"category": "foundation", "note_type": "answer_copy", "subject": "auto", "language": "auto",
        "diagrams": "draw", "logo": "on"}


def _post(client, uploads=None, **changes):
    form = {k: v for k, v in {**FORM, **changes}.items() if v is not None}
    uploads = {"paper": (PAPER_NAME, pdf(PAPER_TEXT))} if uploads is None else uploads
    files = [(field, (name, data, "application/octet-stream")) for field, (name, data) in uploads.items()]
    return client.post("/new", data=form, files=files, follow_redirects=False)


def _runs() -> list[dict]:
    return db.query("SELECT * FROM runs WHERE note_type='answer_copy' ORDER BY id")


def _files(run) -> dict:
    return {r["label"]: Path(r["output_path"]) for r in
            db.query("SELECT label, output_path FROM run_items WHERE run_id=? ORDER BY position", (run["id"],))}


def _events(run) -> list[str]:
    return [e["text"] for e in db.query("SELECT text FROM run_events WHERE run_id=? ORDER BY id", (run["id"],))]


# ------------------------------------------------------------------ the runner, with stand-ins
def test_the_stand_ins_copy_is_a_sound_copy():
    assert model.validate_copy(COPY) == []
    assert model.file_name(PAPER) == "CBSE_Class10_Science_31-1-1_2025_Answer_Copy.docx"


def test_a_complete_run_makes_the_word_file_and_a_passed_report(tmp_path, fake, stand):
    result, steps = _make(tmp_path, title="SCIENCE — CBSE CLASS 10 · 2025 · Set 1", logo=False)
    assert result.state == "complete", result.message
    [made] = result.outputs
    assert made["label"] == model.file_name(PAPER) and made["kind"] == "docx"
    from docx import Document

    assert Document(made["path"]).paragraphs[0].text == "SCIENCE — CBSE CLASS 10 · 2025 · Set 1"   # the form's title
    assert stand.seen["docx"]["logo"] is False
    assert stand.seen["docx"]["ans"] == ["H_2O_2"] == stand.seen["local"]    # no PW AI re-check rewrites answers
    assert (result.questions, result.marks, result.figures) == (3, 6, {"file": 1, "ai": 1, "box": 1})
    assert fake.kinds() == ["paper", "coverage", "answers", "figure"]          # no PDF here: no final check
    assert stand.seen["coverage"]["models"] == ["gemini-3.7-flash"] and "final" not in stand.seen
    assert result.cost_inr == pytest.approx(3 * 2.0 + 1.0) and result.calls == 4
    assert {c["count"] for c in fake.calls if c["kind"] != "figure"} == {3}          # the paper's pages
    assert all(c["task_id"].startswith("studio-answers-") and c["token"] == "test-token" for c in fake.calls)
    assert {c["model"] for c in fake.calls if c["kind"] != "figure"} == {"gemini-3.7-flash"}
    assert fake.calls[-1]["model"] == "gemini-3.1-flash-image"
    assert stand.seen["paper"]["models"] == ["gemini-3.7-flash"] and stand.seen["paper"]["language"] == "auto"
    assert stand.seen["paper"]["key"] is None and stand.seen["figures"]["draw"] is True
    assert stand.seen["figures"]["models"]["figures"] == ["gemini-3.1-flash-image", "gemini-2.5-flash-image"]
    pcts = [pct for _text, pct in steps if pct is not None]
    assert pcts == sorted(pcts) and steps[0][0] == "Opening the question paper"

    report = result.report
    assert report["verdict"] == "passed" and report["engine"] == "answers" and report["revision"] == model.REVISION
    assert report["counts"] == {"questions": 3, "marks": 6, "figures": {"file": 1, "ai": 1, "box": 1}}
    assert report["paper"]["code"] == "31/1/1" and report["paper"]["questions"] == 3 and report["paper"]["key"] is None
    checks = {c["check"]: c for c in report["checks"]}
    assert list(checks) == ["Question paper read", "Every question of the file read", "Questions in order",
                            "Every question answered", "Tidied before checking", "Diagrams", "Maps", "Word file"]
    assert checks["Diagrams"]["detail"].startswith("3 diagrams: 1 from your file, 1 drawn by PW AI, 1 box to fill.")
    assert checks["Maps"]["result"] == "advice" and "f3 (Q3) Fig. 3: Delhi" in checks["Maps"]["detail"]
    assert not any(name.startswith("Second check") for name in checks)            # replaced by concise notes' checks
    assert "about 2 pages" in checks["Word file"]["detail"]
    assert [f["source"] for f in report["figures"]] == ["file", "ai", "box"] and report["cost_inr"] == pytest.approx(7.0)


def test_a_missed_diagram_and_doubts_about_the_key_need_attention(tmp_path, fake, stand):
    stand.undrawn = True
    stand.doubts = [{"question": "2", "detail": "The key gives H2O2; water is H2O."}]
    result, _steps = _make(tmp_path, key=("Marking scheme.docx", word("Marking scheme 31/1/1")))
    assert result.state == "complete", result.message
    report = result.report
    assert report["verdict"] == "needs_attention" and result.figures == {"file": 1, "ai": 0, "box": 2}
    checks = {c["check"]: c for c in report["checks"]}
    assert checks["Answer key followed"]["result"] == "ok" and checks["Answer key followed"]["detail"].startswith(
        "Marking scheme: the key's answers are printed for 3 questions")
    assert checks["Diagrams"]["result"] == "attention" and 'label missing: "Trachea"' in checks["Diagrams"]["detail"]
    assert report["key_doubts"] == ["Q2: The key gives H2O2; water is H2O."]     # the answers' own doubts
    assert stand.seen["paper"]["key"].name == "Marking scheme.docx" and stand.seen["paper"]["key"].kind == "docx"
    assert stand.seen["answers"]["key"] == KEY and stand.seen["answers"]["sources"]["key"].role == "key"


def test_with_drawing_off_a_box_is_what_was_asked_for(tmp_path, fake, stand):
    result, _steps = _make(tmp_path, diagrams="box")
    assert result.state == "complete" and stand.seen["figures"]["draw"] is False
    assert stand.seen["answers"]["diagrams"] == "box" and "figure" not in fake.kinds()
    checks = {c["check"]: c for c in result.report["checks"]}
    assert checks["Diagrams"]["result"] == "ok" and checks["Diagrams left as boxes, as chosen"]["result"] == "advice"
    assert result.report["verdict"] == "passed" and result.figures == {"file": 1, "ai": 0, "box": 2}


def test_a_lost_sign_in_stops_the_run_and_keeps_the_paper_read(tmp_path, fake, stand):
    fake.fail["answers"] = "gemini proxy error 401: token expired"
    result, _steps = _make(tmp_path)
    assert result.state == "failed" and result.failure == "sign_in" and not result.outputs
    assert result.message.startswith("The Google sign-in has expired.")
    assert result.message.endswith("Try again reuses the work already done (the paper read).")
    assert result.cost_inr == pytest.approx(4.0) and (tmp_path / "run" / "paper.json").is_file()   # paper + coverage
    assert (tmp_path / "run" / "coverage.json").is_file()
    assert result.detail == "note_studio.typeset.ai.AIError"


def test_a_spent_budget_says_so_in_plain_words(tmp_path, fake, stand):
    fake.fail["paper"] = "gemini proxy error 429: Budget has been exceeded for this app"
    result, _steps = _make(tmp_path)
    assert result.failure == "model_budget_exceeded"
    assert result.message == ("The PW AI budget for this model is spent. Ask the administrator to renew it, then press "
                              "Try again. Try again reuses the work already done.")


@pytest.mark.parametrize("step, failure, code, words", [
    ("paper", model.AnswerError("No questions were found in it."), "paper",
     "The question paper could not be read into its questions. No questions were found in it."),
    ("answers", model.AnswerError("PW AI left Section B unanswered."), "answers",
     "The answers could not be written for this paper. PW AI left Section B unanswered. "
     "Press Try again: the work already done (the paper read) is reused."),
])
def test_a_step_that_cannot_be_done_is_named_in_plain_words(tmp_path, fake, stand, step, failure, code, words):
    stand.fail[step] = failure
    result, _steps = _make(tmp_path)
    assert result.state == "failed" and result.failure == code and result.message == words


def test_a_word_file_or_a_paper_that_cannot_be_used_is_named_in_plain_words(tmp_path, fake, stand):
    stand.word_fails = 1
    result, _steps = _make(tmp_path)
    assert result.failure == "docx" and result.message == (
        "The answers are ready, but the Word file could not be made. The Word file was not made: the disk is full. "
        "Press Try again: the work already done (the paper read, the answers written) is reused.")
    locked, _steps = _make(tmp_path, paper=("Locked.pdf", b"%PDF-1.4 locked"))
    assert locked.failure == "source" and locked.message == "Locked.pdf is locked with a password. Upload an unlocked copy."
    assert locked.cost_inr == 0 and locked.calls == 0


def test_a_diagram_that_cannot_be_made_never_stops_the_copy(tmp_path, fake, stand):
    stand.fail["figures"] = model.AnswerError("The picture route is closed today.")
    result, _steps = _make(tmp_path)
    assert result.state == "complete" and result.figures == {"file": 0, "ai": 0, "box": 3}
    checks = {c["check"]: c for c in result.report["checks"]}
    assert checks["Diagrams"]["result"] == "attention" and "The picture route is closed today." in checks["Diagrams"]["detail"]
    assert result.report["verdict"] == "needs_attention"
    stand.fail.clear()
    fake.fail["figure"] = "gemini image proxy error 401: token expired"         # even a lost sign-in
    again, _steps = _make(tmp_path / "second")
    assert again.state == "complete" and again.figures == {"file": 0, "ai": 0, "box": 3}
    assert "sign-in has expired" in {c["check"]: c for c in again.report["checks"]}["Diagrams"]["detail"]


def test_questions_the_reading_lost_are_never_passed_as_complete(tmp_path, fake, stand):
    """Run 31 (14 Dec 2026): a 30-question solved paper read as 1 question passed every check."""
    stand.missing = ["2", "3"]
    result, _steps = _make(tmp_path)
    assert result.state == "complete" and result.report["verdict"] == "needs_attention"
    check = {c["check"]: c for c in result.report["checks"]}["Every question of the file read"]
    assert check["result"] == "attention" and "2, 3" in check["detail"] and "Try again" in check["detail"]


def test_the_final_check_inspects_the_printed_copy_and_prints_a_fix_again(tmp_path, fake, stand):
    printed = []

    def printer(docx, target, say):
        printed.append(target.name)
        target.write_bytes(b"%PDF-1.4 stand-in")
        return 2

    stand.fix = True
    result, _steps = _make(tmp_path, pdf_maker=printer)
    assert result.state == "complete" and result.report["verdict"] == "passed", result.report["checks"]
    assert stand.seen["final"] == {"models": ["gemini-3.7-flash"],
                                   "pdf": "CBSE_Class10_Science_31-1-1_2025_Answer_Copy.pdf"}
    assert len(printed) == 2 and stand.seen["docx"]["ans"] == ["H_2O"]         # the fix reached Word and the PDF
    assert [o["kind"] for o in result.outputs] == ["docx", "pdf"]               # still one Word file and one PDF
    assert fake.kinds() == ["paper", "coverage", "answers", "figure", "final"]
    names = [c["check"] for c in result.report["checks"]]
    assert names[-1] == "PDF file" and "Final check of the printed copy (as for concise notes)" in names


def test_the_runs_choices_and_the_done_words():
    settings = engine.run_settings({"paper_title": "  SCIENCE   2025 ", "diagrams": "odd", "logo": False}, "rules",
                                   {"notes": ["m"]}, language="hindi")
    assert (settings.title, settings.diagrams, settings.language, settings.logo, settings.rules) == (
        "SCIENCE 2025", "draw", "hindi", False, "rules")
    assert engine.run_settings({"diagrams": "box"}, "", {}, language="gujarati").language == "auto"
    assert engine.run_settings({"diagrams": "box"}, "", {}).diagrams == "box" and engine.run_settings({}, "", {}).logo
    done = engine.Result(state="complete", questions=39, marks=80, figures={"file": 2, "ai": 3, "box": 1})
    assert answer_service.done_words(done) == ("Done: 39 questions (80 marks), 6 diagrams: 2 from your file, "
                                               "3 drawn by PW AI, 1 box to fill.")
    assert answer_service.done_words(engine.Result(state="complete", questions=1, marks=1)) == "Done: 1 question (1 mark)."
    assert engine.diagram_words({"file": 0, "ai": 0, "box": 2}) == "2 diagrams: 2 boxes to fill"


# ------------------------------------------------------------------ the type, the form and Settings
def test_foundation_offers_the_answer_copy_with_two_drop_zones(client):
    assert 'value="answer_copy"' in client.get("/new?category=foundation").text
    page = client.get("/new?category=foundation&type=answer_copy").text
    for words in ('value="answer_copy" checked', 'name="paper"', 'name="key"', "<h2>The question paper</h2>",
                  "Answer key, marking scheme or solutions (optional)",
                  "The answers follow it exactly; where PW AI doubts it, the run page says so.",
                  "A question paper becomes a solved answer copy", "Make the answer copy",
                  "This uses PW AI credit for the paper.", "Same as the paper", "Answer language", "Title on the copy",
                  "PW logo in the header", "From your file, else drawn by PW AI (checked)", "On the answer copy"):
        assert words in page, words
    assert page.count("data-dropzone") == 2 and "Traceback" not in page
    assert '<option value="sanskrit"' in page and '<option value="gujarati"' not in page
    assert 'value="answer_copy"' not in client.get("/new?category=neet_jee").text
    entry = note_types.get("answer_copy")
    assert entry["engine"] == "answers" and entry["inputs"] == ["paper_upload"] and entry["max_file_mb"] == 100
    assert entry["revision"] == model.REVISION == engine.REVISION
    assert any(s.startswith("Solved answer copy (Word), in Foundation") for s in guides.for_path("/new")["steps"])
    tour = next(t for t in whats_new.TOURS if t["id"] == "2026-12-09-answer-copy")
    assert tour["title"] == "Solved answer copies (Word)"
    assert {s["href"] for s in tour["steps"]} == {"/new"}
    ids = [t["id"] for t in whats_new.TOURS]
    assert ids[:8] == ["2026-12-16-answer-copy-maths-lines", "2026-12-15-answer-copy-parts",
                       "2026-12-15-answer-copy-pictures",
                       "2026-12-14-answer-copy-fast", "2026-12-14-answer-copy-checks", "2026-12-14-answer-copy-maths",
                       "2026-12-12-answer-copy-fixes", "2026-12-10-answer-notebook"]
    lines = whats_new.TOURS[0]
    assert lines["title"] == "Answer copies: fractions in their place on every maths line"
    assert [s["href"] for s in lines["steps"]] == ["/new", "/new", "/automation#answers", "/new"]
    assert "a question asks for a diagram" in lines["steps"][3]["text"]
    assert any("or the link of a Drive folder that holds the paper" in s for s in guides.for_path("/automation")["steps"])
    parts = whats_new.TOURS[1]
    assert parts["title"] == "Answer copies: a diagram in every part, a clear Problem column"
    assert [s["href"] for s in parts["steps"]] == ["/new", "/new", "/automation#answers"]
    assert any("a diagram drawn inside one part" in s for s in guides.for_path("/new")["steps"])
    assert any("The Problem column lists only what someone must fix" in s
               for s in guides.for_path("/automation")["steps"])
    kept = whats_new.TOURS[2]
    assert kept["title"] == "Answer copies: every picture kept, no page headings"
    assert [s["href"] for s in kept["steps"]] == ["/new", "/new", "/automation#answers"]
    assert any("Every picture of your file" in s for s in guides.for_path("/new")["steps"])
    fast = whats_new.TOURS[3]
    assert fast["title"] == "Answer copies from a solved file in about two minutes"
    assert {s["href"] for s in fast["steps"]} == {"/new"}
    checks = whats_new.TOURS[4]
    assert [s["href"] for s in checks["steps"]] == ["/new", "/new", "/automation#answers", "/settings/system#team-record"]
    assert any(s.startswith("Answer copies from a sheet: on an empty tab press Write the header")
               for s in guides.for_path("/automation")["steps"])
    assert any("printed in its own words" in s for s in guides.for_path("/new")["steps"])
    assert any("data: every finished run is written to the team's sheet" in s
               for s in guides.for_path("/settings")["steps"])
    for tour_id in ids[5:7]:
        fixes = next(t for t in whats_new.TOURS if t["id"] == tour_id)
        assert {s["href"] for s in fixes["steps"]} == {"/new"}
    assert any("Matrices and determinants print as grids" in s for s in guides.for_path("/new")["steps"])
    assert any("clean line drawings with typed labels" in s for s in guides.for_path("/new")["steps"])
    assert any("faded PW watermark" in s and "ruled lines" in s for s in guides.for_path("/new")["steps"])
    assert "A solved answer copy (Word) from a question paper" in client.get("/settings/system").text


OLD_WORD = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1 an old Word file"
LOCKED_WORD = OLD_WORD + "EncryptedPackage".encode("utf-16-le")


@pytest.mark.parametrize("uploads, words", [
    ({}, "Add the question paper (PDF or Word)."),
    ({"paper": ("notes.txt", b"just some text")}, "notes.txt is not a PDF or Word (.docx) file. Add the question paper"),
    ({"paper": ("Science.doc", OLD_WORD)}, "save it as .docx (Word Document)"),
    ({"paper": ("Science.docx", LOCKED_WORD)}, "Science.docx is locked with a password."),
    ({"paper": ("Papers.zip", _zip({"Science.pdf": b"%PDF-1.4"}))}, "Papers.zip is a ZIP."),
    ({"paper": ("Science.pdf", "same"), "key": ("Key.pdf", "same")}, "Science.pdf and Key.pdf are the same file."),
    ({"paper": (PAPER_NAME, PAPER_TEXT), "key": ("Key.txt", b"1. Oxygen")},
     "Add the answer key, marking scheme or solutions as a PDF or a Word file."),
])
def test_the_form_says_what_is_wrong_in_plain_words(client, kinds, uploads, words):
    uploads = {field: (name, pdf(data) if isinstance(data, str) else data) for field, (name, data) in uploads.items()}
    response = _post(client, uploads)
    assert response.status_code == 400 and words in response.text, response.text[-600:]
    assert "Make the answer copy" in response.text and "Traceback" not in response.text   # still the answer copy form
    assert not db.query("SELECT id FROM job_queue")


def test_a_paper_larger_than_the_limit_is_refused(client, kinds, monkeypatch):
    monkeypatch.setitem(note_types.get("answer_copy"), "max_file_mb", 1)
    big = pdf("big") + b"\n%" + b"0" * (1024 * 1024)
    response = _post(client, {"paper": ("Big.pdf", big)})
    assert response.status_code == 400 and "Big.pdf is larger than 1 MB." in response.text


def test_the_same_request_is_added_once(client, kinds):
    job_queue.hold("paused")
    first = _post(client)
    assert first.status_code == 303 and first.headers["location"].startswith("/queue")
    assert "Added the question paper to the Smart Queue: it becomes one solved answer copy (Word)." in unquote(
        first.headers["location"])
    assert "not added twice" in unquote(_post(client).headers["location"])
    key = ("Key.pdf", pdf("1. Oxygen 2. H2O"))
    assert "Added the question paper" in unquote(_post(client, {"paper": (PAPER_NAME, pdf(PAPER_TEXT)), "key": key})
                                                 .headers["location"])
    rows = db.query("SELECT title, payload_json FROM job_queue ORDER BY id")
    assert len(rows) == 2 and rows[0]["title"] == "Science 31-1-1"
    payload = json.loads(rows[1]["payload_json"])
    assert payload["file"] == "paper - Science 31-1-1.pdf"
    assert payload["options"]["files"] == ["paper - Science 31-1-1.pdf", "key - Key.pdf"]
    assert (payload["options"]["paper_file"], payload["options"]["key_file"]) == (
        "paper - Science 31-1-1.pdf", "key - Key.pdf")


def test_settings_can_stop_offering_answer_copies_and_offer_them_again(client):
    page = client.get("/settings/categories").text
    assert 'action="/settings/categories/foundation/answer_copy"' in page and "Stop offering answer copies" in page
    assert "Solved answer copies (Word): a question paper becomes a solved answer copy." in page
    off = client.post("/settings/categories/foundation/answer_copy", data={"on": "0"}, follow_redirects=False)
    assert "kind=ok" in off.headers["location"]
    folder = Path(categories.get("foundation")["folder"])
    meta = json.loads((folder / "category.json").read_text("utf-8"))
    assert meta["note_types"] == ["concise_handdrawn"] and meta["offer_answer_copy"] is False
    assert "answer_copy" in json.loads((folder / "category.json.bak").read_text("utf-8"))["note_types"]
    categories.seed()                                                          # the next start leaves it off
    assert categories.get("foundation")["note_types"] == ["concise_handdrawn"]
    assert 'value="answer_copy"' not in client.get("/new?category=foundation").text
    client.post("/settings/categories/foundation/answer_copy", data={"on": "1"})
    meta = json.loads((folder / "category.json").read_text("utf-8"))
    assert meta["note_types"] == ["concise_handdrawn", "answer_copy"] and "offer_answer_copy" not in meta
    assert meta["default_note_type"] == "concise_handdrawn"
    assert "Offer answer copies" in client.get("/settings/categories").text                   # NEET-JEE, for one
    client.post("/settings/categories/neet_jee/answer_copy", data={"on": "1"})
    assert 'value="answer_copy"' in client.get("/new?category=neet_jee").text


def test_an_installed_foundation_pack_is_given_the_type_once_and_an_edited_one_is_left_alone():
    categories.seed()
    foundation = categories.get("foundation")
    assert foundation["note_types"] == ["concise_handdrawn", "answer_copy"]
    assert foundation["default_note_type"] == "concise_handdrawn"
    path = Path(foundation["folder"]) / "category.json"
    meta = json.loads(path.read_text(encoding="utf-8"))
    meta["note_types"] = ["concise_handdrawn"]                                 # as an earlier version seeded it
    path.write_text(json.dumps(meta), encoding="utf-8")
    assert "foundation" in categories.seed()
    assert categories.get("foundation")["note_types"] == ["concise_handdrawn", "answer_copy"]
    assert categories.get("foundation")["default_note_type"] == "concise_handdrawn"
    assert json.loads((path.parent / "category.json.bak").read_text(encoding="utf-8"))["note_types"] == ["concise_handdrawn"]
    meta["note_types"] = ["concise_handdrawn", "typeset_notes"]               # an operator's own list
    path.write_text(json.dumps(meta), encoding="utf-8")
    categories.seed()
    assert categories.get("foundation")["note_types"] == ["concise_handdrawn", "typeset_notes"]


def test_models_read_the_paper_first_and_use_gemini_only(client):
    assert models.stages("answer_copy") == ["paper", "notes", "qc", "figures"] and next(iter(models.STAGES)) == "paper"
    assert models.STAGES["paper"] == "Reading the question paper" and "answers" in models.GEMINI_ONLY
    for stage in ("paper", "notes", "qc"):
        assert models.default_order("answer_copy", stage) == ["gemini-3.7-flash"]
        assert models.slots("answer_copy", stage) == 2
        assert not any(m["id"].startswith("gpt") for m in models.selectable("answer_copy", stage))
    assert models.default_order("answer_copy", "figures") == ["gemini-3.1-flash-image", "gemini-2.5-flash-image"]
    assert [m["id"] for m in models.selectable("answer_copy", "figures")] == [
        "gemini-3.1-flash-image", "gemini-2.5-flash-image"]
    assert "gemini-3.6" not in json.dumps(note_types.get("answer_copy")["models"])
    assert "Reading the question paper" in client.get("/settings/ai").text
    saved = client.post("/settings/ai", data={"type_id": "answer_copy", "stage": "paper", "model_0": "gemini-3.7-flash",
                                              "model_1": "", "model_2": "", "model_3": ""}, follow_redirects=False)
    assert "kind=ok" in saved.headers["location"] and models.order("answer_copy", "paper") == ["gemini-3.7-flash"]


def test_only_the_answer_copys_own_rules_are_sent():
    categories.seed()
    assert requirements.APPLIED["answers"] == ("type", "category_type", "profile", "run")
    assert requirements.ENGINE_PROMPTS["answers"] == "note_studio/answers/answer.py"
    resolved = requirements.resolve("foundation", "answer_copy", "mathematics", "english", extra="Keep it short.")
    assert resolved.engine == "answers" and "subject" in [l.layer for l in resolved.layers]   # Foundation maths rules
    assert "subject" not in [l.layer for l in resolved.applied()] and "run" in [l.layer for l in resolved.applied()]


# ------------------------------------------------------------------ through the app, with stand-ins
def test_the_paper_and_key_become_one_run_with_both_files(client, pw, stand):
    folder = Path(categories.get("foundation")["folder"]) / "rules"
    (folder / "types").mkdir(parents=True, exist_ok=True)
    (folder / "types" / "answer_copy.txt").write_text("Show the mark split for every 3-mark answer.\n", encoding="utf-8")
    key = ("Marking scheme.docx", word("Marking scheme 31/1/1"))
    response = _post(client, {"paper": (PAPER_NAME, pdf(PAPER_TEXT)), "key": key}, subject="mathematics",
                     instructions="Use British spelling.")
    assert response.status_code == 303
    assert job_queue.wait_idle(120)
    [run] = _runs()
    assert run["state"] == "complete", (run["error"], run["message"])
    assert (run["engine"], run["source"], run["title"]) == ("answers", "answers", "Science 31-1-1")
    assert run["message"] == "Done: 3 questions (6 marks), 3 diagrams: 1 from your file, 1 drawn by PW AI, 1 box to fill."
    assert run["cost_inr"] == pytest.approx(9.0)        # paper, coverage, answers, final (2 each), a drawing (1)
    inputs = Path(run["run_dir"]) / "input"
    assert sorted(p.name for p in inputs.iterdir()) == ["key - Marking scheme.docx", "paper - Science 31-1-1.pdf"]
    assert (inputs / "key - Marking scheme.docx").read_bytes() == key[1]
    assert stand.seen["paper"]["paper"].name == PAPER_NAME and stand.seen["paper"]["key"].name == "Marking scheme.docx"
    rules = stand.seen["answers"]["rules"]
    assert "Show the mark split for every 3-mark answer." in rules and "Use British spelling." in rules
    maths = requirements.without_comments((folder / "mathematics.txt").read_text(encoding="utf-8"))
    assert maths and maths not in rules                                        # the hand-drawn notes' rules stay out
    options = json.loads(run["options_json"])
    assert (options["paper_file"], options["key_file"]) == ("paper - Science 31-1-1.pdf", "key - Marking scheme.docx")

    files = _files(run)                                       # two downloads: the Word file, then the PDF
    assert list(files) == ["CBSE_Class10_Science_31-1-1_2025_Answer_Copy.docx",
                           "CBSE_Class10_Science_31-1-1_2025_Answer_Copy.pdf"]
    assert files["CBSE_Class10_Science_31-1-1_2025_Answer_Copy.pdf"].read_bytes()[:4] == b"%PDF"
    report = json.loads((Path(run["run_dir"]) / "quality_report.json").read_text("utf-8"))
    assert report["verdict"] == "passed" and report["paper"]["key"]["kind"] == "marking_scheme"
    assert {"check": "PDF file", "result": "ok", "detail": "CBSE_Class10_Science_31-1-1_2025_Answer_Copy.pdf: "
            "1 page, printed by Google Docs."} in report["checks"]
    page = client.get(f"/runs/{run['id']}").text
    assert "Traceback" not in page and 'href="/new?category=foundation&amp;type=answer_copy"' in page
    assert "Check these notes" not in page
    assert page.count("> Download</a>") == 2 and "Quality report" not in page
    assert f"All checks ({len(report['checks'])})" in page and "PDF file" in page
    db.execute("INSERT INTO run_items (run_id, position, label, state, output_path, cost_inr, created_at, finished_at)"
               " VALUES (?,?,?,?,?,?,?,?)", (run["id"], 3, "Quality report.json", "complete",
                                             str(Path(run["run_dir"]) / "quality_report.json"), 0, 0, 0))
    assert client.get(f"/runs/{run['id']}").text.count("> Download</a>") == 2    # a run made before 9 Dec 2026
    item = db.query("SELECT id FROM run_items WHERE run_id=? AND label LIKE '%.docx'", (run["id"],))[0]["id"]
    assert client.get(f"/runs/{run['id']}/files/{item}").content[:2] == b"PK"


def test_a_lost_sign_in_holds_the_queue_and_try_again_pays_only_for_what_is_left(client, pw, stand):
    pw.fail["answers"] = "gemini proxy error 401: token expired"
    _post(client)
    assert job_queue.wait_idle(120)
    [run] = _runs()
    assert run["state"] == "failed" and "sign-in has expired" in run["error"]
    assert "Try again reuses the work already done (the paper read)." in run["error"]
    assert json.loads(run["options_json"])["sign_in_problem"] is True and job_queue.held() == "signin"
    job_queue.resume()
    pw.fail.clear()
    again = client.post(f"/runs/{run['id']}/again", follow_redirects=False)
    assert again.headers["location"].startswith("/queue")
    assert job_queue.wait_idle(120)
    retried = _runs()[1]
    assert retried["state"] == "complete", retried["error"]
    assert pw.kinds() == ["paper", "coverage", "answers", "answers", "figure", "final"]  # read and checked once
    assert "sign_in_problem" not in json.loads(retried["options_json"])
    assert any(e.startswith("Reusing the paper read from the earlier run") for e in _events(retried))


def test_try_again_after_the_word_file_failed_pays_for_nothing(client, pw, stand):
    stand.word_fails = 1
    _post(client, {"paper": (PAPER_NAME, pdf(PAPER_TEXT)), "key": ("Key.pdf", pdf("1. Oxygen"))})
    assert job_queue.wait_idle(120)
    [run] = _runs()
    assert run["state"] == "failed" and "the Word file could not be made" in run["error"]
    assert "Press Try again: the work already done (the paper read, the answers written) is reused." \
        in run["error"]
    paid = pw.kinds()
    assert paid == ["paper", "coverage", "answers", "figure"]
    client.post(f"/runs/{run['id']}/again", follow_redirects=False)
    assert job_queue.wait_idle(120)
    retried = _runs()[1]
    assert retried["state"] == "complete", retried["error"]
    assert pw.kinds() == paid + ["final"]                       # nothing paid twice: only the final check,
    assert retried["cost_inr"] == pytest.approx(2.0)            # which the failed run never reached
    assert sorted(p.name for p in (Path(retried["run_dir"]) / "input").iterdir()) == [
        "key - Key.pdf", "paper - Science 31-1-1.pdf"]
    assert sorted(p.name for p in (Path(retried["run_dir"]) / "figures").iterdir()) == ["f1.png", "f2.png"]
    assert any(e.startswith("Reusing the paper read, the answers, the diagrams from the earlier run")
               for e in _events(retried))


# ------------------------------------------------------------------ the real steps (run once they are all here)
def _real_steps() -> None:
    for name in STEPS:
        pytest.importorskip(f"note_studio.answers.{name}")


def test_the_real_steps_make_a_word_file_through_the_smart_queue(client, pw):
    _real_steps()
    response = _post(client)
    assert response.status_code == 303
    assert job_queue.wait_idle(300)
    [run] = _runs()
    assert run["state"] in ("complete", "needs_attention"), (run["error"], run["message"])
    assert run["message"].startswith("Done:")
    files = _files(run)
    [made] = [path for name, path in files.items() if name.endswith("_Answer_Copy.docx")]
    from docx import Document

    assert any(p.text.strip() for p in Document(str(made)).paragraphs)
    assert [name.rsplit(".", 1)[1] for name in files] == ["docx", "pdf"]
    report = json.loads((Path(run["run_dir"]) / "quality_report.json").read_text("utf-8"))
    assert report["engine"] == "answers" and report["revision"] == model.REVISION and report["checks"]
    assert {c["model"] for c in pw.calls if c["kind"] != "figure"} == {"gemini-3.7-flash"}
    assert "figure" in pw.kinds() and [f["source"] for f in report["figures"]] == ["ai"]      # drawn and checked
    assert run["message"].endswith("1 diagram: 1 drawn by PW AI.") or run["state"] == "needs_attention"


def test_the_real_steps_pay_for_nothing_twice_on_try_again(client, pw, monkeypatch):
    _real_steps()
    from note_studio.answers import docx_writer

    real, fails = docx_writer.build, [1]

    def build(*args, **kwargs):
        if fails[0]:
            fails[0] -= 1
            raise model.AnswerError("The Word file was not made: the disk is full.")
        return real(*args, **kwargs)

    monkeypatch.setattr(docx_writer, "build", build)
    _post(client)
    assert job_queue.wait_idle(300)
    [run] = _runs()
    assert run["state"] == "failed" and "Press Try again" in run["error"], run["error"]
    paid = len(pw.calls)
    client.post(f"/runs/{run['id']}/again", follow_redirects=False)
    assert job_queue.wait_idle(300)
    retried = _runs()[1]
    assert retried["state"] in ("complete", "needs_attention"), retried["error"]
    assert len(pw.calls) == paid + 1              # only the final check, which the failed run never reached
    assert (Path(retried["run_dir"]) / "coverage.json").is_file() and (Path(retried["run_dir"]) / "final_check.json").is_file()
