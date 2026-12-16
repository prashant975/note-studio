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


def test_a_script_holding_a_script_prints_as_one_script():
    # row 36, 15 Dec 2026: "E°_{Sn^{2+}/Sn}" printed as written, braces and all
    assert _looks("E°_{Sn^{2+}/Sn} − E°_{Zn^{2+}/Zn}") == [
        ("E°", False, "", ""), ("Sn2+/Sn", False, "sub", ""), (" − E°", False, "", ""), ("Zn2+/Zn", False, "sub", "")]
    assert _looks("x_{a_{1}}") == [("x", False, "", ""), ("a1", False, "sub", "")]
    assert _looks("Fill in ____ here") == [("Fill in ____ here", False, "", "")]


def test_chemistry_names_and_configurations_print_as_written():
    # row 34, 15 Dec 2026: "E°_{Ag^+/Ag}" printed its caret, "E_cell" printed E꜀ell, "3d^54s^1" printed 3d⁵⁴s¹,
    # and on an answer line "d_{x^2−y^2}" printed its braces
    assert _looks("E°_{Ag^+/Ag}") == [("E°", False, "", ""), ("Ag+/Ag", False, "sub", "")]
    assert _looks("E_cell = 3.17 V") == [("E", False, "", ""), ("cell", False, "sub", ""), (" = 3.17 V", False, "", "")]
    assert _looks("K_sp")[1] == ("sp", False, "sub", "")
    assert [r.text for r in model.runs("Cr (3d^54s^1); Cu 3d^104s^1; x^23") if r.script == "sup"] == ["5", "1", "10", "1", "23"]
    line = [(r.text, r.script, r.math) for r in model.runs("e_g orbitals (d_{x^2−y^2}, d_{z^2})", True, plain_math=True)]
    assert ("x2−y2", "sub", "") in line and ("z2", "sub", "") in line and not any(r[2] for r in line)


def test_a_quantity_and_its_unit_before_a_spaced_slash_is_no_fraction():
    # row 38, 15 Dec 2026: "(or 16⅔ m / 16.67 m)" printed 16⅔ then m over 16.67, then m
    kept = model.math_markup("(or 16 [[MATH_INLINE: \\frac{2}{3}]] m / 16.67 m)", plain_math=True)
    assert kept.endswith("]] m / 16.67 m)") and kept.count("\\frac") == 1
    assert model.math_markup("speed = 20 m / 4 s", plain_math=True) == "speed = 20 m / 4 s"
    assert "\\frac{x}{3}" in model.math_markup("y = 2 x/3", plain_math=True)
    assert "\\frac{a}{b}" in model.math_markup("so a / b = 2", plain_math=True)


def test_a_number_grouped_by_commas_is_one_side_of_its_fraction():
    # row 35, 15 Dec 2026: "99,994 / 1,00,000" printed 99, then 994 over 1, then ,00,000
    marked = model.math_markup("(a) 3 / 1,00,000; (b) 99,994 / 1,00,000; (c) 6,99,988 / 10^10", plain_math=True)
    assert "\\frac{3}{1,00,000}" in marked and "\\frac{99,994}{1,00,000}" in marked
    assert "\\frac{6,99,988}{10^{10}}" in marked
    assert model.math_markup("₹ 3,00,000, ₹ 2,00,000", plain_math=True) == "₹ 3,00,000, ₹ 2,00,000"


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


def test_untagged_latex_becomes_one_equation_with_its_words_kept_as_text():
    """The user, 12 Dec 2026: "∴ K = \\frac{…}{…} \\quad \\left(\\text{or } … \\right)" printed as raw LaTeX: only
    each \\frac became maths. The whole stretch of maths round the commands is now one equation;
    \\text{or } stays a word, and a part label before it stays text."""
    line = r"∴ K = \frac{2K_1K_2}{K_1 + K_2} \quad \left(\text{or } \frac{2}{K} = \frac{1}{K_1} + \frac{1}{K_2} \right)"
    runs = model.runs(line, bold=True)
    assert [r.math for r in runs] == ["inline", "", "inline", ""]
    assert runs[0].text == r"∴ K = \frac{2K_1K_2}{K_1 + K_2} \quad \left(" and runs[1].text == "or "
    assert runs[2].text == r"\frac{2}{K} = \frac{1}{K_1} + \frac{1}{K_2} \right" and runs[3].text == ")"
    assert not any("\\" in r.text for r in runs if not r.math)
    assert _looks(r"(a) \sqrt{2} \times 3, so") == [("(a) ", False, "", ""), (r"\sqrt{2} \times 3", False, "", "inline"),
                                                   (", so", False, "", "")]
    assert _looks(r"Use \lim_{x\to 0} \frac{\sin x}{x} = 1 here.") == [
        ("Use ", False, "", ""), (r"\lim_{x\to 0} \frac{\sin x}{x} = 1", False, "", "inline"), (" here.", False, "", "")]
    assert _looks(r"The \text{Mean} only") == [("The Mean only", False, "", "")]
    assert _looks(r"half (that is \frac{1}{2}).")[1:] == [(r"\frac{1}{2}", False, "", "inline"), (").", False, "", "")]


def test_plain_maths_in_answer_lines_reads_bracketed_fractions_and_powers():
    """Screenshot of 12 Dec 2026: "φ = tan^(−1)(1/(ωCR))" and "1/f = 1/v − 1/u" printed as typed."""
    looks = [(r.text, r.math) for r in model.runs("φ = tan^(−1)(1/(ωCR)) and (a + b)/2", plain_math=True)]
    assert looks == [("φ = ", ""), ("tan^{-1}", "inline"), ("(", ""), (r"\frac{1}{ωCR}", "inline"), (") and ", ""),
                     (r"\frac{a + b}{2}", "inline")]
    assert [r.math for r in model.runs("OR: 1/f = 1/v − 1/u", plain_math=True)] == ["", "inline", "", "inline", "",
                                                                                  "inline"]
    assert model.runs("(i)/(ii) and 12/05/2024", plain_math=True) == [model.Run("(i)/(ii) and 12/05/2024")]


def test_maths_markup_from_the_cisce_copy_keeps_labels_scripts_and_brackets():
    """The user, 14 Dec 2026 (CISCE Class 12 Mathematics): "(iii" then ")16/37", "(4 − x){" 1/3 "}",
    "d²ʸ", an interval without its "]", and a box for an invisible maths character."""
    looks = lambda text: [(r.text, r.script, r.math) for r in model.runs(text, plain_math=True)]  # noqa: E731
    assert looks(r"(iii) \frac{16}{37}") == [("(iii) ", "", ""), (r"\frac{16}{37}", "", "inline")]
    assert looks(r"(ii) (b) \frac{1}{2}")[0] == ("(ii) (b) ", "", "")
    assert looks(r"f^{-1}(x) = 7 + (4 - x)^{1/3}")[-2:] == [("(x) = 7 + (4 - x)", "", ""), ("1/3", "sup", "")]
    assert looks(r"so d^2y")[-2:] == [("2", "sup", ""), ("y", "", "")]
    assert looks(r"[[MATH_INLINE: x \in [0, \frac{3}{2}]]], so") == [
        (r"x \in [0, \frac{3}{2}]", "", "inline"), (", so", "", "")]
    assert "".join(r.text for r in model.runs("y = m⁡(x - x_1)")) == "y = m(x - x1)"


def test_a_formula_tag_left_open_is_closed_and_never_printed_raw():
    """Run 141 (15 Dec 2026): PW AI ended a tag with "}}]" for "}]]", and the copy printed
    "[[MATH_INLINE: \\frac{…}{…}}]." as raw text."""
    text = (r"LHS = [[MATH_INLINE: \frac{a}{b}]] + [[MATH_INLINE: \frac{\text{sin}^2 A}{\text{sin } A - "
            r"\text{cos } A}}]. Then [[MATH_INLINE: x^2]] = 4")
    mended = model.printable(text)
    assert r"\text{cos } A}]]. Then" in mended
    runs = model.runs(mended)
    assert [r.text for r in runs if r.math] == [r"\frac{a}{b}", r"\frac{\text{sin}^2 A}{\text{sin } A - \text{cos } A}",
                                                "x^2"]
    assert not any("MATH" in r.text for r in runs if not r.math)
    # nothing to mend it with: the opening goes, and the LaTeX is read as bare LaTeX
    runs = model.runs(model.printable(r"so [[MATH_INLINE: \frac{1}{2} + x and more"))
    assert not any("MATH" in r.text for r in runs) and any(r.math for r in runs)
    whole = r"[[MATH_INLINE: x \in [0, \frac{3}{2}]]], so"
    assert model.printable(whole) == whole


def test_a_text_command_read_as_a_tab_is_put_back():
    """Run 141 (15 Dec 2026): "\\text{\\textpi}" saved as "\\text{" + tab + "extpi}", printed "extpi"."""
    assert model.printable("\\frac{\\text{\textpi} R^2 H}{\\text{\textsum} f_i} \\text{\textsurd}3") == \
        r"\frac{\text{\textpi} R^2 H}{\text{\textsum} f_i} \text{\textsurd}3"
    assert model.printable("Name\textra cells") == "Name\textra cells"          # a real tab stays a tab


def test_a_root_written_over_braces_in_the_text_is_one_root():
    """Row 47's Q.12 (15 Dec 2026): "r = −√{b_{xy} · b_{yx}}" printed its braces."""
    line = ("r = −√{b_{xy} · b_{yx}} = −√{(−[[MATH_INLINE: \\frac{1}{3}]])(−[[MATH_INLINE: \\frac{1}{4}]])}"
            " = −[[MATH_INLINE: \\frac{1}{2\\sqrt{3}}]].")
    runs = model.runs(line)
    maths = [r.text for r in runs if r.math]
    assert maths[:2] == [r"\sqrt{b_{xy} · b_{yx}}", r"\sqrt{(−\frac{1}{3})(−\frac{1}{4})}"]
    assert "{" not in "".join(r.text for r in runs if not r.math)
    assert [r.text for r in model.runs("x = [[MATH_INLINE: √{2}]]") if r.math] == ["√{2}"]   # the tag's own
    assert "√{x" in "".join(r.text for r in model.runs("an open √{x"))                       # never closed
