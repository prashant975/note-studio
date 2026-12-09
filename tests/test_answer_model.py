"""The answer copy's shared shapes (note_studio/answers/model.py): the inline markup, the
names printed on the copy, and the copy's shape check."""
from __future__ import annotations

import copy as copying

import pytest

from note_studio.answers import model


def _looks(text, bold=False):
    return [(r.text, r.bold, r.script, r.math) for r in model.runs(text, bold)]


def test_chemistry_scripts_and_charges():
    assert _looks("H_2O and SO_4^{2-}") == [("H", False, "", ""), ("2", False, "sub", ""), ("O and SO", False, "", ""),
                                            ("4", False, "sub", ""), ("2−", False, "sup", "")]
    assert _looks("Na^+ Cl^-") == [("Na", False, "", ""), ("+", False, "sup", ""), (" Cl", False, "", ""),
                                   ("−", False, "sup", "")]
    assert _looks("^{235}U")[0] == ("235", False, "sup", "")
    assert model.plain("Ca(OH)_2 + CO_2") == "Ca(OH)₂ + CO₂"
    assert model.plain("10^{-12} m") == "10⁻¹² m"
    assert model.plain("Cu^{2+}", "flat") == "Cu2+"


def test_bold_markers_keep_scripts_bold():
    assert _looks("**Cu^{2+}** ions") == [("Cu", True, "", ""), ("2+", True, "sup", ""), (" ions", False, "", "")]
    assert all(r.bold for r in model.runs("H_2SO_4 is an acid", bold=True))


def test_maths_tags_become_their_own_runs():
    found = _looks("So [[MATH_INLINE: \\frac{1}{2}]] of it; [[MATH_BLOCK: x^2]]")
    assert found == [("So ", False, "", ""), ("\\frac{1}{2}", False, "", "inline"), (" of it; ", False, "", ""),
                     ("x^2", False, "", "block")]


def test_blanks_and_plain_text_stay_as_written():
    assert _looks("Fill in the ____ here") == [("Fill in the ____ here", False, "", "")]
    assert model.runs("") == []


def test_words_count_what_a_reader_counts():
    assert model.words("H_2O is **water**.") == 3
    assert model.question_words({"blocks": [{"type": "bullet", "label": "Reason:", "text": "two words"},
                                            {"type": "or"}]}) == 3


def test_names_on_the_copy():
    paper = {"board": "CBSE", "class": "10", "subject": "Science", "code": "31/1/1", "year": "2025",
             "time": "3 hours", "max_marks": 80}
    assert model.file_name(paper) == "CBSE_Class10_Science_31-1-1_2025_Answer_Copy.docx"
    assert model.header_line(paper) == "CBSE Class 10 · Science · Code No. 31/1/1"
    assert model.title_line(paper) == "SCIENCE — CBSE CLASS 10 · 2025 · Code No. 31/1/1"
    assert model.meta_line(paper) == "Time: 3 hours · Max. Marks: 80"
    assert model.file_name({}) == "Question_Paper_Answer_Copy.docx"
    assert model.meta_line({}) == ""
    assert model.marks_text(1) == "1 Mark" and model.marks_text(5) == "5 Marks" and model.marks_text(0.5) == "½ Mark"
    assert model.section_heading({"id": "c"}) == "SECTION — C"
    assert model.section_heading({"id": "", "title": "Reading"}) == "READING"


def test_the_sample_copy_is_sound():
    assert model.validate_copy(model.SAMPLE_COPY) == []


@pytest.mark.parametrize("change, words", [
    (lambda c: c["sections"][0]["questions"][0].update(ans=[]), "has no answer line"),
    (lambda c: c["sections"][0]["questions"][1].update(number="1"), "appears twice"),
    (lambda c: c["sections"][0]["questions"][0]["blocks"].append({"type": "figure", "id": "f9"}), "not in the figures"),
    (lambda c: c["sections"][0]["questions"][0]["blocks"].append({"type": "poem"}), "unknown kind"),
    (lambda c: c["sections"][1]["questions"][1]["blocks"][0].update(rows=[]), "table with no rows"),
    (lambda c: c.update(sections=[]), "no sections"),
])
def test_shape_problems_are_named(change, words):
    broken = copying.deepcopy(model.SAMPLE_COPY)
    change(broken)
    assert any(words in problem for problem in model.validate_copy(broken))
