"""The answer copy's diagrams (note_studio/answers/figures.py): cut from the uploaded files,
else drawn by PW AI (checked, two tries), else left as boxes; their print widths, and the
pictures kept for Try again. Offline: real PDFs and pictures, a fake PW AI session."""
from __future__ import annotations

import contextvars
import hashlib
import io
import json
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

from note_studio.answers import figures
from note_studio.typeset import ai

MODELS = {"figures": ["image-model"], "qc": ["check-model"]}
FIGURE_BOX = [200, 250, 600, 500]       # where _pdf() draws its figure, in 0-1000 of the page
BLANK_BOX = [100, 700, 900, 900]        # nothing there
GOOD = {"usable": True, "misspelled": [], "missing": [], "extra": [], "faults": []}
BAD = {"usable": False, "misspelled": [{"found": "Trachae", "expected": "Trachea"}], "missing": ["Diaphragm"],
       "extra": [], "faults": ["the lungs are drawn as two ovals"]}


# --------------------------------------------------------------------------- stand-ins
@dataclass
class Picture:
    index: int
    data: bytes
    mime: str = "image/png"
    page: int = 0
    width: int = 0
    height: int = 0


@dataclass
class Source:
    role: str
    name: str
    kind: str
    data: bytes
    sha256: str = ""
    pictures: list = field(default_factory=list)
    pages: int = 1


def _source(role: str, kind: str, data: bytes, pictures=()) -> Source:
    return Source(role, f"{role}.{kind}", kind, data, hashlib.sha256(data).hexdigest(), list(pictures))


def _pdf(shift: int = 0) -> bytes:
    """One 600 x 800 pt page: a figure inside FIGURE_BOX (x 120-360, y 200-400 pt), a line of
    text above it, and nothing in BLANK_BOX. ``shift`` moves the figure (another upload)."""
    import pymupdf

    document = pymupdf.open()
    page = document.new_page(width=600, height=800)
    page.insert_text((60, 100), "Q.23 Draw a labelled circuit diagram.", fontsize=12)
    page.draw_rect(pymupdf.Rect(150 + shift, 230, 330, 370), color=(0, 0, 0), width=2)
    page.draw_line((150 + shift, 300), (330, 300), color=(0, 0, 0), width=2)
    page.draw_circle((240, 300), 40, color=(0, 0, 0), width=2)
    data = document.tobytes()
    document.close()
    return data


def _png(size=(600, 400), shape=(150, 100, 450, 300), *, mode="RGB", background="white", ink="black") -> bytes:
    image = Image.new(mode, size, background)
    draw = ImageDraw.Draw(image)
    draw.rectangle(shape, outline=ink, width=4)
    draw.line(shape, fill=ink, width=4)
    out = io.BytesIO()
    image.save(out, format="PNG")
    return out.getvalue()


class FakeSession:
    """ai.Session's image() and json(): pictures that differ call by call, check verdicts by call
    order (GOOD when none are left), errors by call order, and [kind, model, INR] in .calls."""

    def __init__(self, verdicts=(), *, image_errors=(), check_errors=(), before=()):
        self.verdicts = list(verdicts)
        self.image_errors = list(image_errors)
        self.check_errors = list(check_errors)
        self.prompts: list[str] = []
        self.drawn: list[bytes] = []
        self.checks: list[dict] = []
        self.calls: list = [list(c) for c in before]
        self.context: list = []
        self.active, self.most = 0, 0
        self.lock = threading.Lock()
        self.pause = 0.0

    def image(self, models, prompt):
        with self.lock:
            self.prompts.append(prompt)
            number = len(self.prompts)
            error = self.image_errors.pop(0) if self.image_errors else None
            self.context.append(RUN.get())
            self.active += 1
            self.most = max(self.most, self.active)
        try:
            time.sleep(self.pause)
            if error:
                raise error
            picture = _png(shape=(100 + 10 * number, 100, 450, 300))
            with self.lock:
                self.drawn.append(picture)
                self.calls.append(["figure", models[0], 2.0])
            return picture
        finally:
            with self.lock:
                self.active -= 1

    def json(self, kind, models, system, parts, schema, max_tokens=65000):
        with self.lock:
            self.checks.append({"kind": kind, "models": models, "system": system, "parts": parts, "schema": schema,
                                "max_tokens": max_tokens})
            error = self.check_errors.pop(0) if self.check_errors else None
            verdict = self.verdicts.pop(0) if self.verdicts else dict(GOOD)
        if error:
            raise error
        with self.lock:
            self.calls.append(["figure check", models[0], 0.5])
        return verdict


class Opener:
    """get_session(): counts the sessions made; with no session it fails the test if called."""

    def __init__(self, session=None):
        self.session, self.made = session, 0

    def __call__(self):
        self.made += 1
        assert self.session is not None, "a PW AI session was made when nothing was paid for"
        return self.session


RUN = contextvars.ContextVar("test_answer_figures_run", default="")


def _resolve(folder, copy, *, sources=None, session=None, draw=True, said=None):
    opener = Opener(session)
    said = [] if said is None else said
    results = figures.resolve(opener, MODELS, copy, sources or {"paper": None, "key": None}, draw=draw,
                              folder=folder, say=lambda text, pct=None: said.append((text, pct)))
    return results, opener


def _figure(kind="biology", labels=("Nasal passage", "Trachea", "Lungs", "Diaphragm"), ref=None, **more):
    return {"kind": kind, "description": "Human respiratory system, front view, NCERT style", "labels": list(labels),
            "caption": "Fig. 1: Human respiratory system", "ref": ref, "question": "27", **more}


def _size(path) -> tuple[int, int]:
    with Image.open(path) as image:
        return image.size


# --------------------------------------------------------------------------- pictures from the files
def test_crop_pdf_uses_the_exact_box():
    data = figures.crop_pdf(_pdf(), 1, FIGURE_BOX)
    with Image.open(io.BytesIO(data)) as image:
        assert abs(image.width - 240 * 220 / 72) <= 2 and abs(image.height - 200 * 220 / 72) <= 2
    tidy = figures.tidy_picture(data)
    with Image.open(io.BytesIO(tidy)) as image:          # only the drawing (182 x 142 pt), no text, 12 px border
        assert abs(image.width - (182 * 220 / 72 + 24)) <= 6
        assert abs(image.height - (142 * 220 / 72 + 24)) <= 6


def test_crop_pdf_stays_inside_the_page_and_refuses_what_is_not_there():
    whole = figures.crop_pdf(_pdf(), 1, [-50, -50, 1100, 1100])
    with Image.open(io.BytesIO(whole)) as image:
        assert abs(image.width - 600 * 220 / 72) <= 2 and abs(image.height - 800 * 220 / 72) <= 2
    assert figures.crop_pdf(_pdf(), 1, [600, 500, 200, 250]) == figures.crop_pdf(_pdf(), 1, FIGURE_BOX)
    assert figures.crop_pdf(_pdf(), 2, FIGURE_BOX) is None
    assert figures.crop_pdf(_pdf(), 0, FIGURE_BOX) is None
    assert figures.crop_pdf(_pdf(), 1, ["left", 0, 1, 1]) is None
    assert figures.crop_pdf(_pdf(), 1, [1100, 1100, 1200, 1200]) is None
    assert figures.crop_pdf(b"not a pdf", 1, FIGURE_BOX) is None


def test_tidy_picture_flattens_transparency_and_trims_the_border():
    drawn = _png(mode="RGBA", background=(0, 0, 0, 0), ink=(0, 0, 0, 255))
    with Image.open(io.BytesIO(drawn)) as image:
        x0, y0, x1, y1 = image.getchannel("A").getbbox()
    clean = figures.tidy_picture(drawn)
    with Image.open(io.BytesIO(clean)) as image:
        assert image.format == "PNG" and image.mode == "RGB"
        assert image.size == (x1 - x0 + 24, y1 - y0 + 24)
        assert image.getpixel((2, 2)) == (255, 255, 255)            # transparent became white, not black
        assert image.getpixel((151 - x0 + 12, 200 - y0 + 12)) == (0, 0, 0)   # the rectangle's left side


def test_tidy_picture_lifts_a_scans_grey_paper_to_white():
    clean = figures.tidy_picture(_png(background=(232, 232, 232)))
    with Image.open(io.BytesIO(clean)) as image:
        assert image.getpixel((2, 2)) == (255, 255, 255)
        assert image.getpixel((image.width // 2, 5)) == (255, 255, 255)


def test_tidy_picture_rejects_blank_almost_blank_tiny_and_unreadable():
    blank = io.BytesIO()
    Image.new("RGB", (500, 500), "white").save(blank, format="PNG")
    specks = Image.new("RGB", (800, 800), "white")
    ImageDraw.Draw(specks).rectangle((10, 10, 16, 16), fill="black")
    ImageDraw.Draw(specks).rectangle((780, 780, 786, 786), fill="black")
    speck_bytes = io.BytesIO()
    specks.save(speck_bytes, format="PNG")
    cases = {"is blank": blank.getvalue(), "is almost blank": speck_bytes.getvalue(),
             "is too small to print": _png(size=(400, 400), shape=(100, 100, 140, 140)),
             "could not be read": b"\x01\x00\x00\x00" + b"\x00" * 200}       # EMF-like bytes
    for why, data in cases.items():
        assert figures.tidy_picture(data) is None
        assert figures._tidy(data)[1].startswith(why)
    assert figures.tidy_picture(b"") is None


def test_word_picture_by_its_number():
    first, second = _png(), _png(shape=(50, 50, 500, 350))
    source = _source("paper", "docx", b"PK word", [Picture(1, first), Picture(2, second)])
    assert figures.word_picture(source, 2) == second
    assert figures.word_picture(source, "1") == first
    assert figures.word_picture(source, 3) is None
    assert figures.word_picture(source, "x") is None


# --------------------------------------------------------------------------- resolve: from the files
def test_a_diagram_in_the_answer_key_pdf_is_cut_out_without_pw_ai(tmp_path):
    copy = {"figures": {"f1": _figure(ref={"file": "key", "page": 1, "box": FIGURE_BOX})}}
    said = []
    results, opener = _resolve(tmp_path, copy, sources={"paper": None, "key": _source("key", "pdf", _pdf())},
                               said=said)
    result = results["f1"]
    assert result["source"] == "file" and result["problems"] == [] and result["cost_inr"] == 0.0
    assert Path(result["path"]) == tmp_path / "figures" / "f1.png" and Path(result["path"]).is_file()
    assert Path(result["path"]).read_bytes() == figures.crop_pdf(_pdf(), 1, FIGURE_BOX)
    assert result["width_cm"] == 9.0
    assert opener.made == 0
    assert ("Diagram 1 of 1 (Q27): taken from the answer key", 85) in said
    saved = json.loads((tmp_path / "figures.json").read_text(encoding="utf-8"))
    assert saved["f1"]["result"] == result and len(saved["f1"]["identity"]) == 64


def test_a_word_files_picture_is_taken_by_its_number(tmp_path):
    second = _png(shape=(50, 50, 500, 350), mode="RGBA", background=(0, 0, 0, 0), ink=(120, 30, 180, 255))
    paper = _source("paper", "docx", b"PK word", [Picture(1, _png()), Picture(2, second)])
    copy = {"figures": {"f1": _figure("apparatus", ref={"file": "paper", "image": 2})}}
    results, opener = _resolve(tmp_path, copy, sources={"paper": paper, "key": None})
    assert results["f1"]["source"] == "file" and opener.made == 0
    assert Path(results["f1"]["path"]).read_bytes() == second


@pytest.mark.parametrize("draw", [True, False])
def test_a_missing_source_diagram_is_reported_and_left_as_a_box(tmp_path, draw):
    copy = {"figures": {"f1": _figure(ref={"file": "key", "page": 1, "box": BLANK_BOX})}}
    results, opener = _resolve(tmp_path, copy, sources={"paper": None, "key": _source("key", "pdf", _pdf())},
                               draw=draw)
    assert results["f1"] == {"id": "f1", "source": "box", "path": "", "width_cm": 9.0, "cost_inr": 0.0,
                             "problems": ["The diagram on page 1 of the answer key is blank."]}
    assert opener.made == 0


def test_a_reference_to_a_file_not_uploaded_falls_through(tmp_path):
    copy = {"figures": {"f1": _figure(ref={"file": "key", "page": 1, "box": FIGURE_BOX}),
                        "f2": _figure(ref={"file": "paper"})}}
    results, _ = _resolve(tmp_path, copy, sources={"paper": _source("paper", "pdf", _pdf()), "key": None}, draw=False)
    assert results["f1"]["problems"][0] == "It points to the answer key, which was not uploaded."
    assert results["f2"]["problems"][0] == "Where the diagram is in the question paper is not clear."


# --------------------------------------------------------------------------- resolve: drawn by PW AI
def test_a_usable_first_drawing_takes_one_call(tmp_path):
    figure = _figure("ray", ["P", "F", "C", "Object", "Image"],
                     description="Concave mirror, object between F and C, image beyond C, real and inverted")
    session = FakeSession([GOOD])
    said = []
    results, _ = _resolve(tmp_path, {"figures": {"f1": figure}}, session=session, said=said)
    assert len(session.prompts) == 1 and len(session.checks) == 1
    prompt = session.prompts[0]
    assert prompt.startswith(figures.STYLE) and figures.HINTS["ray"] in prompt
    assert "Draw: Concave mirror, object between F and C, image beyond C, real and inverted." in prompt
    assert 'Labels, spelled exactly, each once: "P", "F", "C", "Object", "Image".' in prompt
    assert "faults" not in prompt and len(prompt) <= figures.MAX_PROMPT
    check = session.checks[0]
    assert check["kind"] == "figure check" and check["models"] == ["check-model"]
    assert check["parts"][0]["inline_data"]["mime_type"] == "image/png" and check["parts"][1] == {"text": "Check this picture."}
    assert '"Object", "Image"' in check["system"] and figures.PHYSICS["ray"] in check["system"]
    assert set(check["schema"]["required"]) == {"usable", "misspelled", "missing", "extra", "faults"}
    result = results["f1"]
    assert result["source"] == "ai" and result["problems"] == []
    assert Path(result["path"]).read_bytes() == figures.tidy_picture(session.drawn[0])
    assert result["width_cm"] == 11.0
    assert ("Diagram 1 of 1 (Q27): drawn by PW AI", 85) in said


def test_circuit_drawings_ask_for_standard_symbols_and_their_check_asks_about_the_physics(tmp_path):
    session = FakeSession()
    _resolve(tmp_path, {"figures": {"f1": _figure("circuit", ["Battery", "Plug key", "Ammeter", "Voltmeter"])}},
             session=session)
    assert figures.HINTS["circuit"] in session.prompts[0]
    assert figures.PHYSICS["circuit"] in session.checks[0]["system"]


def test_an_unusable_first_drawing_is_drawn_again_with_its_faults(tmp_path):
    session = FakeSession([BAD, GOOD])
    results, _ = _resolve(tmp_path, {"figures": {"f1": _figure()}}, session=session)
    assert len(session.prompts) == 2
    assert "A first drawing had these faults; avoid them: " not in session.prompts[0]
    second = session.prompts[1]
    assert "A first drawing had these faults; avoid them: " in second
    assert '"Trachae" should read "Trachea"' in second and len(second) <= figures.MAX_PROMPT
    assert results["f1"]["source"] == "ai" and results["f1"]["problems"] == []
    assert Path(results["f1"]["path"]).read_bytes() == figures.tidy_picture(session.drawn[1])


def test_two_unusable_drawings_make_a_box_with_the_problems(tmp_path):
    session = FakeSession([BAD, BAD])
    results, _ = _resolve(tmp_path, {"figures": {"f1": _figure()}}, session=session)
    result = results["f1"]
    assert result["source"] == "box" and result["path"] == "" and len(session.prompts) == 2
    assert result["problems"] == ['PW AI drew it twice, but neither drawing was fit to print: "Trachae" should read '
                                  '"Trachea"; label missing: "Diaphragm"; the lungs are drawn as two ovals.']


def test_the_better_usable_drawing_is_kept_and_the_first_of_equals(tmp_path):
    one = {**GOOD, "extra": ["Fig. 1"]}
    two = {**GOOD, "extra": ["Fig. 1"], "missing": ["Lungs"]}
    session = FakeSession([two, one])                        # the second has fewer problems
    results, _ = _resolve(tmp_path / "a", {"figures": {"f1": _figure()}}, session=session)
    assert Path(results["f1"]["path"]).read_bytes() == figures.tidy_picture(session.drawn[1])
    assert results["f1"]["problems"] == ['extra text "Fig. 1"']
    session = FakeSession([one, {**GOOD, "faults": ["a leader line points at nothing"]}])   # equal: the first
    results, _ = _resolve(tmp_path / "b", {"figures": {"f1": _figure()}}, session=session)
    assert Path(results["f1"]["path"]).read_bytes() == figures.tidy_picture(session.drawn[0])
    assert results["f1"]["problems"] == ['extra text "Fig. 1"']


def test_drawing_off_makes_a_box_with_no_calls(tmp_path):
    results, opener = _resolve(tmp_path, {"figures": {"f1": _figure()}}, draw=False)
    assert results["f1"]["source"] == "box" and results["f1"]["problems"] == [figures.OFF_WORDS]
    assert opener.made == 0


def test_maps_use_a_source_picture_or_leave_a_box_listing_the_places(tmp_path):
    ref = {"file": "key", "page": 1, "box": FIGURE_BOX}
    supplied = _figure("map", ["Delhi", "Chennai"], ref=ref)
    missing = _figure("map", ["Delhi", "Chennai"])
    results, opener = _resolve(tmp_path, {"figures": {"m1": supplied, "m2": missing}},
                               sources={"paper": None, "key": _source("key", "pdf", _pdf())})
    assert results["m1"]["source"] == "file"
    assert results["m2"] == {"id": "m2", "source": "box", "path": "", "width_cm": 0.0, "cost_inr": 0.0,
                             "problems": [figures.MAP_WORDS]}
    assert opener.made == 0


def test_a_spent_budget_or_a_lost_sign_in_stops_the_run(tmp_path):
    session = FakeSession(image_errors=[ai.AIError(ai.BUDGET_WORDS, "budget")])
    with pytest.raises(ai.AIError) as stopped:
        _resolve(tmp_path / "a", {"figures": {"f1": _figure()}}, session=session)
    assert stopped.value.code == "budget" and len(session.prompts) == 1
    session = FakeSession(check_errors=[ai.AIError("The Google sign-in has expired.", "sign_in")])
    with pytest.raises(ai.AIError) as stopped:
        _resolve(tmp_path / "b", {"figures": {"f1": _figure()}}, session=session)
    assert stopped.value.code == "sign_in"


def test_a_session_that_cannot_be_made_stops_the_run(tmp_path):
    class SignInNeeded(Exception):
        pass

    def refuse():
        raise SignInNeeded("sign in first")

    with pytest.raises(SignInNeeded):
        figures.resolve(refuse, MODELS, {"figures": {"f1": _figure()}}, {"paper": None, "key": None}, draw=True,
                        folder=tmp_path, say=lambda text, pct=None: None)


def test_figures_done_before_a_stop_are_kept_for_try_again(tmp_path):
    copy = {"figures": {"f1": _figure(ref={"file": "key", "page": 1, "box": FIGURE_BOX}), "f2": _figure()}}
    sources = {"paper": None, "key": _source("key", "pdf", _pdf())}
    with pytest.raises(ai.AIError):
        _resolve(tmp_path, copy, sources=sources,
                 session=FakeSession(image_errors=[ai.AIError(ai.BUDGET_WORDS, "budget")]))
    saved = json.loads((tmp_path / "figures.json").read_text(encoding="utf-8"))
    assert list(saved) == ["f1"] and saved["f1"]["result"]["source"] == "file"


def test_another_failure_makes_only_that_figure_a_box(tmp_path):
    failed = ai.AIError("the picture route failed (status 500)")
    copy = {"figures": {"f1": _figure(), "f2": _figure(ref={"file": "key", "page": 1, "box": FIGURE_BOX})}}
    results, _ = _resolve(tmp_path, copy, sources={"paper": None, "key": _source("key", "pdf", _pdf())},
                          session=FakeSession(image_errors=[failed, failed]))
    assert results["f1"]["source"] == "box"
    assert results["f1"]["problems"] == ["PW AI could not draw it: the picture route failed (status 500)."]
    assert results["f2"]["source"] == "file"


def test_a_drawing_that_could_not_be_checked_is_kept_and_flagged(tmp_path):
    session = FakeSession(check_errors=[ai.AIError("PW AI did not answer")])
    results, _ = _resolve(tmp_path, {"figures": {"f1": _figure()}}, session=session)
    assert results["f1"]["source"] == "ai" and results["f1"]["problems"] == [figures.UNCHECKED_WORDS]
    assert len(session.prompts) == 1


def test_up_to_three_at_a_time_each_with_the_runs_context(tmp_path):
    session = FakeSession()
    session.pause = 0.05
    copy = {"figures": {f"f{n}": _figure(labels=[f"Part {n}"]) for n in range(1, 6)}}
    token = RUN.set("run-42")
    try:
        results, opener = _resolve(tmp_path, copy, session=session)
    finally:
        RUN.reset(token)
    assert list(results) == ["f1", "f2", "f3", "f4", "f5"]              # the copy's order
    assert all(r["source"] == "ai" for r in results.values())
    assert session.context == ["run-42"] * 5 and 1 <= session.most <= 3
    assert opener.made == 1                                             # one session, shared


# --------------------------------------------------------------------------- caching
def test_a_second_run_reuses_the_pictures_with_no_session(tmp_path):
    copy = {"figures": {"f1": _figure(), "f2": _figure("circuit", ["Battery", "Ammeter"]),
                        "f3": _figure(ref={"file": "key", "page": 1, "box": FIGURE_BOX}),
                        "m1": _figure("map", ["Delhi"])}}
    sources = {"paper": None, "key": _source("key", "pdf", _pdf())}
    first, _ = _resolve(tmp_path, copy, sources=sources, session=FakeSession())
    said = []
    again, opener = _resolve(tmp_path, copy, sources=sources, said=said)        # no session: it must not be made
    assert opener.made == 0
    assert said[0] == ("Reusing 3 diagrams from the previous attempt", 60)
    assert {k: (r["source"], r["path"]) for k, r in again.items()} == {k: (r["source"], r["path"]) for k, r in first.items()}
    assert again["m1"]["problems"] == [figures.MAP_WORDS]


def test_changing_a_label_draws_only_that_figure_again(tmp_path):
    copy = {"figures": {"f1": _figure(), "f2": _figure("circuit", ["Battery", "Ammeter"])}}
    _resolve(tmp_path, copy, session=FakeSession())
    copy["figures"]["f1"]["labels"] = ["Nasal passage", "Trachea", "Bronchus"]
    session = FakeSession()
    said = []
    results, _ = _resolve(tmp_path, copy, session=session, said=said)
    assert len(session.prompts) == 1 and '"Bronchus"' in session.prompts[0]
    assert ("Reusing 1 diagram from the previous attempt", 60) in said
    assert results["f2"]["cost_inr"] == 0.0 and results["f1"]["cost_inr"] == 2.5


def test_a_new_upload_cuts_the_picture_again(tmp_path):
    copy = {"figures": {"f1": _figure(ref={"file": "key", "page": 1, "box": FIGURE_BOX})}}
    first, _ = _resolve(tmp_path, copy, sources={"paper": None, "key": _source("key", "pdf", _pdf())})
    before = Path(first["f1"]["path"]).read_bytes()
    again, _ = _resolve(tmp_path, copy, sources={"paper": None, "key": _source("key", "pdf", _pdf(shift=40))})
    assert again["f1"]["source"] == "file" and Path(again["f1"]["path"]).read_bytes() != before


def test_a_box_is_worked_out_again_so_try_again_can_draw_it(tmp_path):
    _resolve(tmp_path, {"figures": {"f1": _figure()}}, draw=False)
    session = FakeSession()
    results, _ = _resolve(tmp_path, {"figures": {"f1": _figure()}}, session=session)
    assert results["f1"]["source"] == "ai" and len(session.prompts) == 1


# --------------------------------------------------------------------------- sizes, prompts, cost
def test_widths_by_kind_and_the_nine_cm_height_cap():
    assert figures.width_cm("ray", 1000, 500) == 11.0
    assert figures.width_cm("chemistry_structure", 400, 400) == 5.0
    assert figures.width_cm("maths", 800, 600) == 8.0
    assert figures.width_cm("biology", 900, 1000) == 8.1           # 9 cm wide would print 10 cm tall
    assert figures.width_cm("ray", 100, 400) == 2.25
    assert figures.width_cm("graph") == figures.width_cm("circuit") == figures.width_cm("apparatus") == 9.0
    assert figures.width_cm("map", 1000, 500) == 0.0
    assert figures.width_cm("something else", 1000, 500) == 9.0


def test_a_tall_picture_prints_at_most_nine_cm_tall(tmp_path):
    tall = _png(size=(400, 1200), shape=(50, 50, 350, 1150))
    paper = _source("paper", "docx", b"PK word", [Picture(1, tall)])
    results, _ = _resolve(tmp_path, {"figures": {"f1": _figure("ray", ref={"file": "paper", "image": 1})}},
                          sources={"paper": paper, "key": None})
    width, height = _size(results["f1"]["path"])
    assert results["f1"]["width_cm"] * height / width == pytest.approx(9.0, abs=0.01)


def test_prompts_stay_short_whatever_they_carry():
    long_labels = [f"A rather long label number {n}" for n in range(20)]
    faults = [f"fault number {n} is a long description of what went wrong" for n in range(10)]
    for kind in figures.FIGURE_KINDS:
        figure = {"kind": kind, "description": "word " * 500, "labels": long_labels}
        for given in (None, faults):
            prompt = figures.drawing_prompt(figure, given)
            assert len(prompt) <= figures.MAX_PROMPT
            assert prompt.rstrip().endswith(".")
            assert f'"{long_labels[0]}"' in prompt
    short = figures.drawing_prompt(_figure(), ["label missing: \"Diaphragm\""])
    assert short.endswith(' A first drawing had these faults; avoid them: label missing: "Diaphragm".')


def test_each_figure_gets_its_share_of_the_cost(tmp_path):
    copy = {"figures": {"f1": _figure(labels=["One"]), "f2": _figure(labels=["Two"])}}
    session = FakeSession(before=[["notes", "text-model", 10.0]])         # an earlier step's call
    results, _ = _resolve(tmp_path, copy, session=session)
    assert results["f1"]["cost_inr"] == 2.5 and results["f2"]["cost_inr"] == 2.5
    session = FakeSession([BAD, GOOD])
    results, _ = _resolve(tmp_path / "again", {"figures": {"f1": _figure()}}, session=session)
    assert results["f1"]["cost_inr"] == 5.0


def test_no_figures_no_work(tmp_path):
    assert _resolve(tmp_path, {"figures": {}})[0] == {}
    assert _resolve(tmp_path, {})[0] == {}


# --------------------------------------------------------------------------- 12 Dec 2026: SVG drawings, tight boxes
SVG = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 300 240" width="300" height="240">'
       '<line x1="150" y1="120" x2="150" y2="40" stroke="black" stroke-width="2"/>'
       '<line x1="150" y1="120" x2="60" y2="180" stroke="black" stroke-width="2"/>'
       '<line x1="150" y1="120" x2="240" y2="180" stroke="black" stroke-width="2"/>'
       '<text x="140" y="130" font-family="Arial" font-size="18">Xe</text>'
       '<text x="143" y="34" font-family="Arial" font-size="18">O</text>'
       '<text x="45" y="200" font-family="Arial" font-size="18">F</text>'
       '<text x="240" y="200" font-family="Arial" font-size="18">F</text></svg>')
TEXT_MODELS = {**MODELS, "notes": ["text-model"]}


class SvgSession(FakeSession):
    """FakeSession whose "figure svg" calls answer with ``svgs`` in order (the last one repeats)."""

    def __init__(self, svgs, verdicts=()):
        super().__init__(verdicts)
        self.svgs = list(svgs)
        self.asked: list[dict] = []

    def json(self, kind, models, system, parts, schema, max_tokens=65000):
        if kind != "figure svg":
            return super().json(kind, models, system, parts, schema, max_tokens)
        with self.lock:
            self.asked.append({"models": models, "system": system, "text": parts[-1]["text"]})
            self.calls.append(["figure svg", models[0], 0.3])
            return {"svg": self.svgs.pop(0) if len(self.svgs) > 1 else self.svgs[0]}


def _resolve_with_text(folder, copy, session):
    opener = Opener(session)
    return figures.resolve(opener, TEXT_MODELS, copy, {"paper": None, "key": None}, draw=True, folder=folder,
                           say=lambda text, pct=None: None)


def test_a_structure_is_drawn_as_svg_by_the_text_model_first(tmp_path):
    """The user, 12 Dec 2026: the picture model drew XeOF4 with "Xe" twice. Structures (and circuits,
    graphs, geometry, ray diagrams) are written as SVG by the text model: typed labels, exact lines."""
    figure = _figure("chemistry_structure", ["Xe", "O", "F"], description="XeOF4, square pyramidal, one lone pair")
    session = SvgSession([SVG])
    results = _resolve_with_text(tmp_path, {"figures": {"f1": figure}}, session)
    assert results["f1"]["source"] == "ai" and results["f1"]["problems"] == []
    assert session.prompts == [] and len(session.asked) == 1 and len(session.checks) == 1
    asked = session.asked[0]
    assert asked["models"] == ["text-model"] and figures.SVG_RULES["chemistry_structure"] in asked["system"]
    assert asked["text"] == 'Draw: XeOF4, square pyramidal, one lone pair. Labels, spelled exactly, each once: ' \
                            '"Xe", "O", "F".'
    assert figures.PHYSICS["chemistry_structure"] in session.checks[0]["system"]
    with Image.open(results["f1"]["path"]) as picture:
        assert picture.mode == "RGB" and max(picture.size) > 1000          # drawn large, then trimmed
    assert results["f1"]["cost_inr"] == pytest.approx(0.8)                  # its SVG and its check


def test_an_svg_that_cannot_be_used_falls_back_to_the_picture_model(tmp_path):
    session = SvgSession(['<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>'])
    results = _resolve_with_text(tmp_path, {"figures": {"f1": _figure("circuit", ["Cell", "Key"])}}, session)
    assert len(session.asked) == 2 and len(session.prompts) == 1             # two SVG tries, then a picture
    assert results["f1"]["source"] == "ai"
    assert Path(results["f1"]["path"]).read_bytes() == figures.tidy_picture(session.drawn[0])


def test_biology_keeps_the_picture_model_first_and_svg_comes_second(tmp_path):
    session = SvgSession([SVG], verdicts=[BAD, BAD, GOOD])
    results = _resolve_with_text(tmp_path, {"figures": {"f1": _figure()}}, session)
    assert len(session.prompts) == 2 and len(session.asked) == 1 and results["f1"]["source"] == "ai"
    assert "A first drawing had these faults" not in session.asked[0]["text"]


def test_clean_svg_keeps_only_a_drawing():
    assert figures.clean_svg("Here it is:\n" + SVG + "\nDone") == SVG
    assert figures.clean_svg(SVG.replace(' xmlns="http://www.w3.org/2000/svg"', "")).startswith(
        '<svg xmlns="http://www.w3.org/2000/svg"')
    for bad in ('<svg><image href="http://x/y.png"/></svg>', '<svg onload="x()"></svg>', "no svg here",
                "<svg>" + "<line/>" * 20000 + "</svg>"):
        assert figures.clean_svg(bad) is None
    assert figures.tidy_picture(figures.svg_picture("<svg>broken") or b"") is None     # nothing drawn: no picture


def test_a_tight_pdf_box_is_widened_over_a_label_it_cuts_but_not_over_other_text():
    """The user, 12 Dec 2026: a circuit's top label "R_S" was cut through."""
    import pymupdf

    document = pymupdf.open()
    page = document.new_page(width=600, height=800)
    page.insert_text((60, 240), "Q.12 Draw the circuit of a Zener regulator.", fontsize=12)
    page.insert_text((200, 296), "RS", fontsize=14)                       # glyphs about y 286-296
    page.draw_rect(pymupdf.Rect(150, 300, 450, 500), color=(0, 0, 0), width=2)
    data = document.tobytes()
    document.close()
    box = [200, 1000 * 291 / 800, 800, 1000 * 520 / 800]                   # its top runs through the label
    with Image.open(io.BytesIO(figures.crop_pdf(data, 1, box))) as image:
        height_pt = image.height * 72 / 220
        top = next(y for y in range(image.height)
                   if any(image.getpixel((x, y))[0] < 230 for x in range(image.width)))
    assert 520 - 291 + 4 < height_pt < 520 - 291 + 15                      # the label whole, the question left out
    assert top > 0                                                          # a white edge above it
    exact = [200, 1000 * 280 / 800, 800, 1000 * 520 / 800]                 # a clean edge stays exact
    with Image.open(io.BytesIO(figures.crop_pdf(data, 1, exact))) as image:
        assert abs(image.height - 240 * 220 / 72) <= 2


def test_a_diagram_a_question_asks_for_and_the_file_never_draws_is_drawn_by_pw_ai():
    """The user, 16 Dec 2026: "if diagram is needed then use ai to generate the diagram"."""
    paper = {"subject": "Biology", "questions": [
        {"number": "11", "text": "", "asks_diagram": True},
        {"number": "12", "text": "Draw the human heart.", "asks_diagram": True,
         "or": {"text": "Draw a nephron.", "asks_diagram": True}},
        {"number": "13", "text": "Name the gas.", "asks_diagram": False}]}
    copy = {"figures": {"f1": {"kind": "other", "description": "The diagram in the file's solution", "labels": [],
                               "caption": "", "ref": {"file": "paper", "page": 2, "box": [1, 2, 3, 4]}, "question": "12"}},
            "sections": [{"heading": "", "questions": [
                {"number": "11", "ans": ["(i) Flowchart above"], "blocks": [
                    {"type": "bullet", "label": "", "text": "Fertilised eggs become females."},
                    {"type": "bullet", "label": "", "text": "The flowchart shows the two kinds of eggs."},
                    {"type": "bullet", "label": "", "text": "Males are haploid."}]},
                {"number": "12", "ans": ["Main: …", "OR: …"], "blocks": [
                    {"type": "text", "text": "The heart has four chambers."}, {"type": "figure", "id": "f1"},
                    {"type": "or"}, {"type": "text", "text": "A nephron filters the blood."}]},
                {"number": "13", "ans": ["Oxygen"], "blocks": [{"type": "text", "text": "Oxygen."}]}]}]}
    assert figures.asked_drawings(copy, paper) == ["11", "12"]
    q11, q12, q13 = copy["sections"][0]["questions"]
    assert [b["type"] for b in q11["blocks"]] == ["bullet", "bullet", "figure", "bullet"]   # after its own line
    new = copy["figures"][q11["blocks"][2]["id"]]
    assert new["asked"] and new["ref"] is None and new["caption"] == "" and new["kind"] == "biology"
    assert "flowchart shows the two kinds of eggs" in new["description"]
    assert [b["type"] for b in q12["blocks"]] == ["text", "figure", "or", "text", "figure"]   # the OR's own one
    assert "Draw a nephron." in copy["figures"][q12["blocks"][4]["id"]]["description"]
    assert [b["type"] for b in q13["blocks"]] == ["text"]
    assert figures.asked_drawings(copy, paper) == []                                         # once only


def test_a_drawing_the_question_asks_for_may_carry_the_names_and_values_its_answer_gives():
    """Row 41 (16 Dec 2026): PW AI's histogram was refused for no axis labels, then, drawn with them,
    for "extra text" under "exactly these labels: (no labels)". An asked drawing is checked for the
    names, units and values its description gives, and asked to show them."""
    figure = {"kind": "graph", "labels": [], "caption": "", "ref": None, "new_drawing": True, "asked": True,
              "description": "Plotting the Histogram: Draw rectangles on class intervals 30–40, 40–50 with "
                             "heights 6, 12."}
    check = figures.check_prompt(figure)
    assert "exactly these labels" not in check and "(no labels)" not in check
    assert "names, units and values this description gives" in check
    assert 'in "extra" only text the description does not support' in check
    assert "class intervals 30–40, 40–50" in check
    for prompt in (figures.svg_request(figure), figures.drawing_prompt(figure)):
        assert prompt.endswith(figures.ASKED_DRAW) and "no title or caption" in prompt
    plain = {**figure, "asked": False}
    assert "exactly these labels: (no labels)" in figures.check_prompt(plain)       # other drawings as before
    assert figures.ASKED_DRAW not in figures.svg_request(plain) + figures.drawing_prompt(plain)
    assert figures.identity(figure, {}) != figures.identity(plain, {})
