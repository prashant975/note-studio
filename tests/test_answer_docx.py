"""The answer copy's Word writer (note_studio/answers/docx_writer.py): the reference's page,
header, footer and line kinds (SPEC.md §1), and the §3 fixes (tabs, bold scripts, gaps,
numbered captions, picture slots, native maths, tables, boxes, Devanagari, metadata)."""
from __future__ import annotations

import copy as copying
import math
import re
import zipfile
from pathlib import Path

import pytest
from docx import Document
from docx.oxml.ns import qn
from docx.shared import Cm, RGBColor
from lxml import etree
from PIL import Image, ImageDraw

from note_studio.answers import docx_writer, model

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = ROOT / "tests" / "data" / "answer_copy" / "reference.docx"
REFERENCE_HEADER = ROOT / "note_studio" / "answers" / "assets" / "reference_header1.xml"
NAVY, BLACK = RGBColor.from_string("1F3A93"), RGBColor.from_string("000000")
NS = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
      "wp": "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing",
      "m": "http://schemas.openxmlformats.org/officeDocument/2006/math"}


def _png(path: Path, size=(800, 500)) -> Path:
    """A drawing that reaches every edge (nothing to trim)."""
    picture = Image.new("RGB", size, "white")
    draw = ImageDraw.Draw(picture)
    draw.line((0, 0, size[0], size[1]), fill="black", width=4)
    draw.line((0, size[1], size[0], 0), fill="black", width=4)
    picture.save(path)
    return path


def _figure(path, source="ai", width_cm=9.0) -> dict:
    return {"id": "f1", "source": source, "path": str(path), "width_cm": width_cm, "problems": []}


def _build(tmp_path, copy=None, figures=None, **options):
    out = tmp_path / "copy.docx"
    stats = docx_writer.build(copy or model.SAMPLE_COPY, figures if figures is not None else {}, out, **options)
    return out, stats, Document(str(out))


@pytest.fixture
def built(tmp_path):
    return _build(tmp_path, figures={"f1": _figure(_png(tmp_path / "f1.png"))})


def _find(doc, start):
    return next(p for p in doc.paragraphs if p.text.startswith(start))


def _line(p_element) -> tuple[str, int]:
    spacing = p_element.find("w:pPr/w:spacing", NS)
    return spacing.get(qn("w:lineRule")), int(spacing.get(qn("w:line")))


# --------------------------------------------------------------------------- page, header, footer
def test_page_size_and_margins_equal_the_reference(built):
    out, _, _ = built

    def sect(path):
        with zipfile.ZipFile(path) as package:
            root = etree.fromstring(package.read("word/document.xml"))
        sect_pr = root.find("w:body/w:sectPr", NS)
        return (dict(sect_pr.find("w:pgSz", NS).attrib), dict(sect_pr.find("w:pgMar", NS).attrib))

    assert sect(out) == sect(REFERENCE)
    size, margins = sect(out)
    assert size == {qn("w:w"): "11906", qn("w:h"): "16838"}
    assert margins[qn("w:top")] == "1440" and margins[qn("w:left")] == "1760" and margins[qn("w:header")] == "200"


def test_header_has_the_ruled_page_behind_the_text_the_logo_and_the_header_line(built):
    _, _, doc = built
    header = doc.sections[0].header._element
    reference = etree.parse(str(REFERENCE_HEADER)).getroot()
    every, theirs = header.findall(".//wp:anchor", NS), reference.findall(".//wp:anchor", NS)
    assert len(every) == 3 and len(theirs) == 2
    ours = [every[0], every[2]]                       # the ruled sheet and the logo; the watermark between
    for mine, model_anchor in zip(ours, theirs):
        assert dict(mine.attrib) == dict(model_anchor.attrib)
        for path in ("wp:positionH/wp:posOffset", "wp:positionV/wp:posOffset"):
            assert mine.find(path, NS).text == model_anchor.find(path, NS).text
        assert dict(mine.find("wp:extent", NS).attrib) == dict(model_anchor.find("wp:extent", NS).attrib)
        assert dict(mine.find("wp:docPr", NS).attrib) == dict(model_anchor.find("wp:docPr", NS).attrib)
        assert mine.find("wp:wrapNone", NS) is not None
    ruled, logo = ours
    assert ruled.get("behindDoc") == "1" and ruled.get("locked") == "1"
    assert ruled.find("wp:extent", NS).attrib == {"cx": "7560309", "cy": "10692130"}
    assert logo.get("behindDoc") == "0" and logo.find("wp:docPr", NS).get("name") == "logo"
    line = doc.sections[0].header.paragraphs[1]
    assert line.text == model.SAMPLE_COPY["header"]
    assert line.alignment == 1 and line.runs[0].bold and line.runs[0].font.size.pt == 10
    assert doc.sections[0].header.paragraphs[0].style.name == "Header"


def test_the_pw_logo_and_its_faded_watermark_are_the_neet_jee_notes_ones(built):
    """The user, 9 Dec 2026: "header paper code water mark, logo"."""
    from note_studio.typeset import render

    _, _, doc = built
    header = doc.sections[0].header
    corner, faded = render.pw_logos()
    watermark = header._element.findall(".//wp:anchor", NS)[1]
    assert watermark.find("wp:docPr", NS).get("name") == "watermark"
    assert watermark.get("behindDoc") == "1" and int(watermark.get("relativeHeight")) > 0   # over the ruled sheet
    extent = watermark.find("wp:extent", NS)
    width, height = int(extent.get("cx")), int(extent.get("cy"))
    assert width == round(124 * 36000)
    x = int(watermark.find("wp:positionH/wp:posOffset", NS).text)
    y = int(watermark.find("wp:positionV/wp:posOffset", NS).text)
    assert abs(x + width / 2 - 7560309 / 2) < 2 and abs(y + height / 2 - 10692130 / 2) < 2     # the page's middle
    pictures = {rel.target_part.blob for rel in header.part.rels.values() if "image" in rel.reltype}
    assert corner in pictures and faded in pictures
    assert model.SAMPLE_COPY["header"] == header.paragraphs[1].text and "Code No." in header.paragraphs[1].text


def test_no_logo_when_asked(tmp_path):
    _, _, doc = _build(tmp_path, logo=False)
    names = [d.get("name") for d in doc.sections[0].header._element.iter(qn("wp:docPr"))]
    assert names == ["ruled"]


def test_the_ruled_lines_are_lifted_so_the_text_sits_on_them(tmp_path):
    """The user, 9 Dec 2026: the letters stood in the middle of the lines. Word sets a line's
    baseline 4.4 pt above the rule and Google Docs about 8 pt, so each copy lifts the lines."""
    from PIL import Image
    import io

    def rule_rows(data: bytes) -> list[int]:
        with Image.open(io.BytesIO(data)) as sheet:
            sheet = sheet.convert("RGB")
            return [y for y in range(sheet.height) if sheet.getpixel((600, y)) == (0xAA, 0xC8, 0xEB)]

    original = rule_rows((docx_writer.ASSETS / "ruled_a4.png").read_bytes())
    for printer, lift in docx_writer.RULE_LIFT_PT.items():
        moved = rule_rows(docx_writer.ruled_png(lift))
        assert len(moved) == len(original)
        shift = round(lift * 1753 * 20 / 16838)
        assert moved == [y - shift for y in original], printer
    assert docx_writer.RULE_LIFT_PT["word"] < docx_writer.RULE_LIFT_PT["google"]
    out, _, doc = _build(tmp_path)
    header = doc.sections[0].header
    ruled = header._element.findall(".//wp:anchor", NS)[0]
    rid = ruled.find(".//a:blip", {**NS, "a": "http://schemas.openxmlformats.org/drawingml/2006/main"}).get(qn("r:embed"))
    assert header.part.related_parts[rid].blob == docx_writer.ruled_png(docx_writer.RULE_LIFT_PT["word"])


def test_footer_has_the_page_field(built):
    _, _, doc = built
    footer = doc.sections[0].footer._element
    kinds = [f.get(qn("w:fldCharType")) for f in footer.iter(qn("w:fldChar"))]
    assert kinds == ["begin", "separate", "end"]
    assert [t.text for t in footer.iter(qn("w:instrText"))] == [" PAGE "]
    text = "".join(t.text for t in footer.iter(qn("w:t")))
    assert text == "– 1 –"
    assert doc.sections[0].footer.paragraphs[0].alignment == 1


# --------------------------------------------------------------------------- the rules and line kinds
def test_every_body_line_sits_on_the_rules(built):
    _, _, doc = built
    paragraphs = list(doc.element.body.iter(qn("w:p")))
    assert paragraphs
    for p in paragraphs:
        rule, line = _line(p)
        # a line of plain text is exact; tall maths and pictures are at least whole lines (Word cut
        # off what did not fit in an exact line: the user, 12 Dec 2026)
        tall = bool(p.xpath(".//m:f | .//m:rad | .//m:sSubSup | .//wp:inline"))
        assert rule == ("atLeast" if tall else "exact") and line % 440 == 0 and line > 0
        spacing = p.find("w:pPr/w:spacing", NS)
        assert int(spacing.get(qn("w:before"))) % 440 == 0 and spacing.get(qn("w:after")) == "0"
        assert p.find("w:pPr/w:widowControl", NS).get(qn("w:val")) == "0"


def test_title_lines_and_section_heading(built):
    _, _, doc = built
    title, subtitle, meta, blank1, blank2 = doc.paragraphs[:5]
    assert title.text == model.SAMPLE_COPY["title"] and title.alignment == 1
    assert title.runs[0].bold and title.runs[0].font.size.pt == 15 and title.runs[0].font.color.rgb == BLACK
    assert subtitle.text == "Solved Answer Copy" and subtitle.runs[0].font.color.rgb == NAVY
    assert subtitle.runs[0].bold is False and subtitle.alignment == 1
    assert meta.text == model.SAMPLE_COPY["meta"] and meta.runs[0].font.color.rgb == NAVY
    assert blank1.text == blank2.text == ""
    heading = _find(doc, "SECTION — A")
    run = heading.runs[0]
    assert run.bold and run.underline is True and run.font.size.pt == 14 and run.font.color.rgb == BLACK
    assert heading.alignment == 1 and heading.paragraph_format.keep_with_next is True


def test_no_meta_line_when_it_is_empty(tmp_path):
    copy = copying.deepcopy(model.SAMPLE_COPY)
    copy["meta"] = ""
    _, _, doc = _build(tmp_path, copy)
    assert doc.paragraphs[2].text == "" and doc.paragraphs[3].text == "" and doc.paragraphs[4].text == "SECTION — A"


def test_question_and_answer_lines(built):
    _, _, doc = built
    q1 = _find(doc, "Q.1")
    assert q1.text == "Q.1" and q1.paragraph_format.keep_with_next is True and q1.alignment == 1
    number, = q1.runs
    assert number.bold and number.font.size.pt == 13 and number.font.color.rgb == BLACK
    assert _find(doc, "Q.2").text == "Q.2"

    ans = _find(doc, "Ans.\t(b)")
    fmt = ans.paragraph_format
    assert fmt.left_indent.twips == 560 and fmt.first_line_indent.twips == -560
    assert [stop.position.twips for stop in fmt.tab_stops] == [560]
    label, text = ans.runs
    assert label.text == "Ans.\t" and label.bold and label.font.color.rgb == BLACK and label.font.size.pt == 12
    assert text.bold and text.font.color.rgb == NAVY and text.font.size.pt == 12
    assert fmt.keep_with_next is True                  # a single Ans line keeps with the next

    main = _find(doc, "Ans.\tMain:")
    more = _find(doc, "OR: Cu")
    assert main.paragraph_format.keep_with_next is False and more.paragraph_format.keep_with_next is True
    assert more.paragraph_format.left_indent.twips == 560 and more.paragraph_format.first_line_indent is None
    assert all(r.bold and r.font.color.rgb == NAVY for r in more.runs)


def test_bullet_step_subhead_final_text_and_or_lines(built):
    _, _, doc = built
    bullet = _find(doc, "•\tReason: ")
    fmt = bullet.paragraph_format
    assert fmt.left_indent.twips == 480 and fmt.first_line_indent.twips == -240
    dot, label, body = bullet.runs[:3]
    assert dot.text == "•\t" and dot.bold is False and dot.font.color.rgb == NAVY
    assert label.text == "Reason: " and label.bold and label.font.color.rgb == NAVY
    assert body.bold is False and body.font.color.rgb == NAVY
    assert any(r.text == "more reactive" and r.bold for r in bullet.runs)

    step = _find(doc, "1.\tGiven: ")
    assert step.paragraph_format.left_indent.twips == 480 and step.paragraph_format.first_line_indent.twips == -360
    marker, label = step.runs[:2]
    assert marker.text == "1.\t" and marker.bold is False and label.text == "Given: " and label.bold

    subhead = _find(doc, "Main Question — Sulphate Ion:")
    assert subhead.paragraph_format.left_indent.twips == 120 and subhead.paragraph_format.first_line_indent is None
    assert all(r.bold and r.font.color.rgb == NAVY for r in subhead.runs)

    final = _find(doc, "∴ v = −37.5 cm")
    assert final.paragraph_format.left_indent.twips == 480 and final.runs[0].bold and final.runs[0].font.color.rgb == NAVY

    text = _find(doc, "Both conduct electricity")
    assert text.paragraph_format.left_indent.twips == 480 and text.runs[0].bold is False

    equation = _find(doc, "Zn(s) + CuSO")
    assert equation.alignment == 1 and equation.runs[0].bold is False and equation.runs[0].font.color.rgb == NAVY

    or_line = _find(doc, "— OR —")
    assert or_line.text == "— OR —" and or_line.alignment == 1
    assert or_line.runs[0].bold and or_line.runs[0].font.color.rgb == BLACK


def test_gaps_are_space_before_and_nothing_trails(built):
    _, _, doc = built
    before = {start: _find(doc, start).paragraph_format.space_before.pt
              for start in ("Q.1", "Q.2", "SECTION — B", "Q.3", "Q.4", "SECTION — A")}
    assert before == {"Q.1": 0, "Q.2": 22, "SECTION — B": 22, "Q.3": 0, "Q.4": 22, "SECTION — A": 0}
    empty = [p for p in doc.paragraphs[5:] if not p.text.strip() and not p._p.xpath(".//w:drawing | .//m:oMath")]
    assert empty == []                                # no empty lines after the title's two
    last = doc.element.body[-2]
    assert last.tag == qn("w:p") and "".join(last.itertext()).strip()


# --------------------------------------------------------------------------- scripts and maths
def test_scripts_are_real_and_follow_the_bold_of_their_run(built):
    _, stats, doc = built
    body = doc.element.body
    assert stats["sub_runs"] == len(body.xpath('.//w:vertAlign[@w:val="subscript"]')) == 5
    assert stats["sup_runs"] == len(body.xpath('.//w:vertAlign[@w:val="superscript"]')) == 7
    main = _find(doc, "Ans.\tMain:")
    scripts = [r for r in main.runs if r.font.subscript or r.font.superscript]
    assert [r.text for r in scripts] == ["4", "2−"] and all(r.bold for r in scripts)
    assert not re.search("[₀-₉⁰-⁹]", "\n".join(p.text for p in doc.paragraphs))


def test_scripts_inside_a_bold_label_stay_bold(tmp_path):
    copy = copying.deepcopy(model.SAMPLE_COPY)
    copy["sections"][0]["questions"][0]["blocks"][0] = {"type": "bullet", "label": "Formula of CO_2:",
                                                        "text": "it has no H_2 in it."}
    _, _, doc = _build(tmp_path, copy)
    bullet = _find(doc, "•\tFormula of CO")
    label_script = next(r for r in bullet.runs if r.font.subscript)
    body_script = [r for r in bullet.runs if r.font.subscript][1]
    assert label_script.text == "2" and label_script.bold is True
    assert body_script.text == "2" and body_script.bold is False
    assert any(r.text == ": " and r.bold for r in bullet.runs)     # the colon and its space are bold


def test_maths_are_native_equations_and_tall_maths_take_two_lines(built):
    _, stats, doc = built
    body = doc.element.body
    assert stats["equations"] == len(body.xpath(".//m:oMath")) == 3
    display = body.xpath(".//m:oMathPara")
    assert len(display) == 1
    holder = display[0].getparent()
    assert _line(holder) == ("atLeast", 880)
    assert holder.find("w:pPr/w:jc", NS).get(qn("w:val")) == "center"
    formula = _find(doc, "2.\tFormula: ")
    assert formula._p.xpath("./m:oMath") and _line(formula._p) == ("atLeast", 880)
    assert _line(_find(doc, "1.\tGiven: ")._p) == ("exact", 440)
    colours = {c.get(qn("w:val")) for c in body.xpath(".//m:oMath//w:color")}
    assert colours == {"1F3A93"}


def test_simple_maths_stays_one_line_and_bad_latex_falls_back_to_text(tmp_path):
    copy = copying.deepcopy(model.SAMPLE_COPY)
    blocks = copy["sections"][1]["questions"][0]["blocks"]
    blocks[0] = {"type": "step", "marker": "1.", "label": "Area:", "text": "[[MATH_INLINE: A = \\pi r^2]]"}
    blocks.append({"type": "text", "text": "Stacked: [[MATH_INLINE: x_1^2]]"})
    _, _, doc = _build(tmp_path, copy)
    assert _line(_find(doc, "1.\tArea: ")._p) == ("exact", 440)
    assert _line(_find(doc, "Stacked: ")._p) == ("atLeast", 880)


def test_symbols_the_equation_kit_does_not_know_are_symbols_not_words(tmp_path):
    """Run 29 (9 Dec 2026): "△ADB sim △ABC" in the copy; equation_kit wrote \\sim as the word."""
    assert docx_writer.kit_symbols(r"\triangle ADB \sim \triangle ABC") == r"\triangle ADB ∼ \triangle ABC"
    assert docx_writer.kit_symbols(r"a \not= b,\ x \not\in A,\ \lfloor x \rfloor") == r"a ≠ b,\ x ∉ A,\ ⌊ x ⌋"
    assert docx_writer.kit_symbols(r"\sin x + \log y + \simeq + \similar") == r"\sin x + \log y + ≃ + \similar"
    copy = copying.deepcopy(model.SAMPLE_COPY)
    copy["sections"][1]["questions"][0]["blocks"].append(
        {"type": "text", "text": "Therefore, [[MATH_INLINE: \\triangle ADB \\sim \\triangle ABC]] and "
                                 "[[MATH_INLINE: p \\wedge q \\ne r]]."})
    _, _, doc = _build(tmp_path, copy)
    paragraph = _find(doc, "Therefore, ")._p
    maths = "".join(t.text or "" for t in paragraph.xpath(".//m:oMath//m:t"))
    assert "∼" in maths and "∧" in maths and "sim" not in maths and "wedge" not in maths


def test_words_in_maths_are_upright_degrees_are_signs_and_latex_spaces_go(tmp_path):
    """The user, 9 Dec 2026 ("equations correction"): \\text{Mode} printed as slanted M·o·d·e, and
    every space in the LaTeX doubled Word's own space round = and −."""
    latex, words = docx_writer.prepare_latex(r"\text{Mode} = 3(\text{Median}) - 2(\text{Mean})")
    assert " " not in latex and [w for w, _ in words] == ["Mode", "Median", "Mean"]
    assert docx_writer.prepare_latex(r"\angle OTP = 90^\circ")[0] == r"\angle OTP=90°"     # the space ends \angle
    assert docx_writer.prepare_latex(r"x \cdot y")[0] == r"x\cdot y"
    latex, words = docx_writer.prepare_latex(r"OR = 7\text{ cm}, HCF(6, 4), Area = 5 cm^2, \mathbf{F}")
    assert sorted(w for w, _ in words) == sorted([" cm", " cm", "HCF", "Area", "F"])
    assert [bold for w, bold in words if w == "F"] == [True]                  # \mathbf stays bold
    copy = copying.deepcopy(model.SAMPLE_COPY)
    blocks = copy["sections"][1]["questions"][0]["blocks"]
    blocks.append({"type": "equation", "text": "[[MATH_BLOCK: \\text{Mode} = 3(\\text{Median}) - 2(\\text{Mean})]]"})
    blocks.append({"type": "final", "text": "[[MATH_BLOCK: \\text{Mean} = \\frac{49}{2} = 24.5]]"})
    blocks.append({"type": "text", "text": "Since [[MATH_INLINE: \\sin \\theta = 1]], the angle is right."})
    _, _, doc = _build(tmp_path, copy)
    body = doc.element.body

    def runs_of(text):
        return [r for r in body.iter(qn("m:r")) if (r.find(qn("m:t")).text or "") == text]

    for word in ("Mode", "Median", "Mean"):
        found = runs_of(word)
        assert found and all(r.find("m:rPr/m:sty", NS).get(qn("m:val")) in ("p", "b") for r in found)
    assert all(r.find("m:rPr/m:sty", NS).get(qn("m:val")) == "p" for r in runs_of("sin"))      # a function, upright
    assert not any(" " == (t.text or "") for t in body.iter(qn("m:t")))                     # no doubled spaces
    final = next(p for p in body.iter(qn("w:p")) if "Mean" in "".join(t.text or "" for t in p.iter(qn("m:t")))
                 and p.find("w:pPr/w:ind", NS) is not None and p.find("w:pPr/w:ind", NS).get(qn("w:left")) == "480")
    holder = final.find("m:oMathPara", NS)                       # one formula on the line: full-size fractions
    assert holder is not None and holder.find("m:oMathParaPr/m:jc", NS).get(qn("m:val")) == "left"
    styles = {r.find("m:rPr/m:sty", NS).get(qn("m:val")) for r in holder.iter(qn("m:r"))}
    assert styles <= {"b", "bi"}                                  # the final answer's maths is bold
    centred = [p for p in body.iter(qn("w:p")) if p.find("m:oMathPara", NS) is not None
               and p.find("m:oMathPara/m:oMathParaPr/m:jc", NS).get(qn("m:val")) == "center"]
    assert centred and all(p.find("w:pPr/w:jc", NS).get(qn("w:val")) == "center" for p in centred)


def test_the_copy_google_prints_keeps_every_line_on_its_rule(tmp_path):
    """Google Docs prints a set line height 1.73 % taller, makes a line taller to hold a picture or
    one of its equations, prints a line of Cambria Math alone lower and each table border 0.75 pt
    into the rows (measured 9 Dec 2026). Its copy allows for each, and draws whole-line formulas
    as pictures (Google prints fractions small and words slanted)."""
    copy = copying.deepcopy(model.SAMPLE_COPY)
    blocks = copy["sections"][1]["questions"][0]["blocks"]
    blocks.append({"type": "final", "text": "[[MATH_BLOCK: \\text{Mean} = \\frac{49}{2} \\implies x = 24.5]]"})
    blocks.append({"type": "text", "text": "So [[MATH_INLINE: \\angle OTP = 90^\\circ]] and [[MATH_INLINE: "
                                           "\\frac{p - 5q}{2q}]] is rational."})
    blocks.append({"type": "table", "rows": [["x", "1"], ["y", "[[MATH_INLINE: -2]]"]], "header": True})
    out = tmp_path / "google.docx"
    docx_writer.build(copy, {"f1": _figure(_png(tmp_path / "f1.png"))}, out, printer="google")
    doc = Document(str(out))
    body = doc.element.body
    assert not body.xpath(".//m:oMath")                                          # no Google equations
    spacings = [s for s in body.iter(qn("w:spacing"))]
    lines = {int(s.get(qn("w:line"))) for s in spacings if s.getparent().getparent().getparent().tag == qn("w:body")}
    assert lines <= {433 * n for n in range(1, 20)}
    befores = {int(s.get(qn("w:before"))) for s in spacings}
    assert befores <= {0, 440, 880}                                               # gaps stay whole 22 pt lines
    floats = {d.get("name") for d in body.iter(qn("wp:docPr"))}
    assert floats == {"formula", "diagram"} and not body.xpath(".//wp:inline")
    for anchor in body.iter(qn("wp:anchor")):
        assert anchor.find("wp:positionV", NS).get("relativeFrom") == "paragraph"
        assert anchor.find("wp:wrapNone", NS) is not None
        holder = anchor.getparent().getparent().getparent()
        assert holder.tag == qn("w:p")
        if "".join(t.text or "" for t in holder.iter(qn("w:t"))).strip("​\t "):
            assert holder.xpath("w:pPr/w:tabs")                  # a formula inside a line: at its tab stop
    # the fraction stays in its sentence (the user, 14 Dec 2026: lines that held only "." or ",")
    line = next(p for p in doc.paragraphs if p.text.lstrip("​").startswith("So "))
    assert "∠ OTP = 90°" in line.text and line.text.rstrip().endswith("is rational.")
    assert len(line._p.xpath(".//wp:anchor")) == 1 and line.text.count("\t") == 2
    stops = [stop.position.pt for stop in line.paragraph_format.tab_stops]
    offset = int(line._p.xpath(".//wp:anchor/wp:positionH/wp:posOffset")[0].text) / 12700
    assert stops[0] == pytest.approx(offset, abs=0.05)              # the picture floats at its stop
    runs = line.runs                         # a line of Cambria Math alone prints lower: Calibri leads it
    assert runs[0].text == "​" and runs[0].font.name is None
    maths = [r.text for r in runs if r.font.name == "Cambria Math"]
    assert maths and not any(re.search(r"[A-Za-z0-9]", text) for text in maths)   # only what Calibri lacks
    assert not [p for p in doc.paragraphs if p.text.strip("​\t ") in {".", ",", ":", ";"}]
    table = next(t for t in doc.tables if t.rows[0].cells[0].text == "x")
    first, second =(row.cells[0].paragraphs[0].paragraph_format.line_spacing.twips for row in table.rows)
    assert (first, second) == (433 - 30, 433 - 15)                                # its border lines
    header = doc.sections[0].header
    ruled = header._element.findall(".//wp:anchor", NS)[0]
    rid = ruled.find(".//a:blip", {**NS, "a": "http://schemas.openxmlformats.org/drawingml/2006/main"}).get(qn("r:embed"))
    assert header.part.related_parts[rid].blob == docx_writer.ruled_png(docx_writer.RULE_LIFT_PT["google"])
    assert docx_writer.maths_as_text(r"\text{Mean} = \frac{49}{2}") == "Mean = 49/2"
    assert docx_writer.maths_as_text(r"5 + 2\sqrt{3} - x") == "5 + 2√3 − x"
    assert docx_writer.for_mathtext(r"a \implies b, \cosec A") == r"a \;\Longrightarrow\; b, \mathrm{cosec}\, A"


# --------------------------------------------------------------------------- pictures and boxes
def test_picture_slot_size_and_numbered_caption(built, tmp_path):
    _, stats, doc = built
    assert stats["figures_placed"] == 1 and stats["boxes"] == 0
    holder = next(p for p in doc.paragraphs if p._p.xpath(".//wp:inline"))
    extent = holder._p.xpath(".//wp:inline/wp:extent")[0]
    assert int(extent.get("cx")) == Cm(12.6).emu                    # 1.4 times the 9 cm asked for
    height_pt = int(extent.get("cy")) / 12700
    rule, line = _line(holder._p)
    room = height_pt + docx_writer.TEXT_EXTENT[1] * 12 + docx_writer.PICTURE_ROOM_PT
    assert rule == "atLeast" and line % 440 == 0 and line == math.ceil(room / 22) * 440
    assert line / 20 * 0.8 < height_pt                  # an exact slot this size would cut its top off
    assert holder.alignment == 1 and holder.paragraph_format.keep_with_next is True
    paragraphs = doc.paragraphs
    caption = paragraphs[[p._p for p in paragraphs].index(holder._p) + 1]      # right under the picture
    assert caption.text == "Fig. 1: Image formed by a concave mirror"
    assert caption.alignment == 1 and caption.runs[0].bold and caption.runs[0].font.size.pt == 11
    assert caption.runs[0].font.color.rgb == NAVY


def test_picture_width_is_kept_within_limits(tmp_path):
    """The user, 9 Dec 2026: "diagram enlarge": 1.4 times the asked width, 6-15 cm, at most 12 cm tall."""
    wide = _png(tmp_path / "wide.png")
    _, _, doc = _build(tmp_path, figures={"f1": _figure(wide, width_cm=20)})
    assert int(doc.element.body.xpath(".//wp:inline/wp:extent")[0].get("cx")) == Cm(15).emu
    tall = _png(tmp_path / "tall.png", size=(300, 900))
    _, _, doc = _build(tmp_path, figures={"f1": _figure(tall, width_cm=10)})
    extent = doc.element.body.xpath(".//wp:inline/wp:extent")[0]
    assert int(extent.get("cy")) == Cm(12).emu and int(extent.get("cx")) == Cm(4).emu
    assert docx_writer.picture_size(800, 400, 5.0) == (7.0, 3.5)
    assert docx_writer.picture_size(800, 400, 3.0) == (6.0, 3.0)


def test_a_framed_picture_with_empty_margins_is_trimmed_before_it_is_sized(tmp_path):
    """Run 29's graph sat in the middle third of a framed 1391 × 191 strip, so it printed tiny."""
    framed = Image.new("RGB", (1400, 200), "white")
    draw = ImageDraw.Draw(framed)
    draw.rectangle((12, 12, 1420, 186), outline=(203, 213, 225), width=2)       # its right side off the edge
    draw.line((500, 60, 900, 140), fill=(31, 58, 147), width=4)
    draw.line((500, 140, 900, 60), fill=(31, 58, 147), width=4)
    path = tmp_path / "framed.png"
    framed.save(path)
    data, width, height = docx_writer.trimmed_picture(path)
    assert 400 < width < 480 and 80 < height < 120
    with Image.open(__import__("io").BytesIO(data)) as kept:
        assert kept.size == (width, height)
    _, _, doc = _build(tmp_path, figures={"f1": _figure(path)})
    extent = doc.element.body.xpath(".//wp:inline/wp:extent")[0]
    assert int(extent.get("cx")) == Cm(12.6).emu and int(extent.get("cy")) > Cm(2).emu
    for printer in docx_writer.PRINTERS:
        _, _, original = _build(tmp_path, figures={"f1": _figure(path, source="file")}, printer=printer)
        pictures = [node for node in original.element.body.iter(qn("wp:docPr"))
                    if node.get("name") in ("diagram", "Picture 1")]
        holder, = (node.getparent() for node in pictures)
        rid = next(holder.iter(qn("a:blip"))).get(qn("r:embed"))
        assert original.part.related_parts[rid].blob == path.read_bytes()
    graph = Image.new("RGB", (600, 400), "white")                # axes along two edges are not a frame
    draw = ImageDraw.Draw(graph)
    draw.line((5, 395, 595, 395), fill="black", width=3)
    draw.line((5, 5, 5, 395), fill="black", width=3)
    draw.line((5, 395, 400, 100), fill="red", width=3)
    graph.save(tmp_path / "graph.png")
    assert docx_writer.trimmed_picture(tmp_path / "graph.png") is None
    assert docx_writer.trimmed_picture(_png(tmp_path / "full.png")) is None


def test_captions_are_numbered_in_order_and_old_numbers_replaced():
    assert docx_writer.caption_text("Fig. 7: Image formed by a concave mirror", 1) == \
        "Fig. 1: Image formed by a concave mirror"
    assert docx_writer.caption_text("Figure x. Human heart", 2) == "Fig. 2: Human heart"
    assert docx_writer.caption_text("Human eye", 3) == "Fig. 3: Human eye"
    assert docx_writer.caption_text("Figure showing the heart", 4) == "Fig. 4: Figure showing the heart"
    assert docx_writer.caption_text("", 5) == "Fig. 5"


@pytest.mark.parametrize("case", ["missing", "box", "no_file"])
def test_a_missing_picture_becomes_a_labelled_box(tmp_path, case):
    figures = {"missing": {}, "box": {"f1": _figure(_png(tmp_path / "f1.png"), source="box")},
               "no_file": {"f1": _figure(tmp_path / "gone.png")}}[case]
    _, stats, doc = _build(tmp_path, figures=figures)
    assert stats["boxes"] == 1 and stats["figures_placed"] == 0
    box = next(t for t in doc.tables if "Diagram to add" in t.cell(0, 0).text)
    lines = [p.text for p in box.cell(0, 0).paragraphs]
    assert lines == ["Diagram to add: Concave mirror, object between F and C, image beyond C, real and inverted.",
                     "Labels: P, F, C, Object, Image."]
    runs = [r for p in box.cell(0, 0).paragraphs for r in p.runs]
    assert all(r.font.color.rgb == NAVY and r.font.size.pt == 11 for r in runs)
    borders = box._tbl.tblPr.find(qn("w:tblBorders"))
    assert {b.get(qn("w:color")) for b in borders} == {"1F3A93"}
    height = box._tbl.xpath(".//w:trHeight")[0]
    assert int(height.get(qn("w:val"))) % 440 == 0 and int(height.get(qn("w:val"))) >= 2200
    width = box._tbl.tblPr.find(qn("w:tblW"))
    assert width.get(qn("w:w")) == str(docx_writer.TEXT_WIDTH)
    assert any(p.text == "Fig. 1: Image formed by a concave mirror" for p in doc.paragraphs)


# --------------------------------------------------------------------------- tables
def test_table_has_navy_text_thin_navy_borders_and_a_bold_header(built):
    _, stats, doc = built
    assert stats["tables"] == 1
    table = next(t for t in doc.tables if t.cell(0, 0).text == "Basis")
    assert [[c.text for c in row.cells] for row in table.rows] == model.SAMPLE_COPY["sections"][1]["questions"][1][
        "blocks"][0]["rows"]
    header = [r for c in table.rows[0].cells for p in c.paragraphs for r in p.runs]
    body = [r for row in table.rows[1:] for c in row.cells for p in c.paragraphs for r in p.runs]
    assert all(r.bold and r.font.color.rgb == NAVY for r in header)
    assert all(r.bold is False and r.font.color.rgb == NAVY and r.font.size.pt in (11, 12) for r in body)
    properties = table._tbl.tblPr
    borders = properties.find(qn("w:tblBorders"))
    assert {b.get(qn("w:color")) for b in borders} == {"1F3A93"} and {b.get(qn("w:sz")) for b in borders} == {"4"}
    margins = properties.find(qn("w:tblCellMar"))
    assert margins.find(qn("w:top")).get(qn("w:w")) == "0" and margins.find(qn("w:bottom")).get(qn("w:w")) == "0"
    indent = int(properties.find(qn("w:tblInd")).get(qn("w:w")))
    left_margin = int(margins.find(qn("w:left")).get(qn("w:w")))
    assert indent - left_margin == 480                # the border starts at the block indent
    width = int(properties.find(qn("w:tblW")).get(qn("w:w")))
    assert 480 + width == docx_writer.TEXT_WIDTH
    assert table.rows[0]._tr.xpath("./w:trPr/w:tblHeader")


# --------------------------------------------------------------------------- the package
def test_thumbnail_removed_metadata_set_and_picture_ids_unique(built):
    out, stats, doc = built
    with zipfile.ZipFile(out) as package:
        names = package.namelist()
        assert "docProps/thumbnail.jpeg" not in names
        assert b"thumbnail" not in package.read("_rels/.rels")
        assert b"thumbnail" not in package.read("[Content_Types].xml")
    props = doc.core_properties
    assert props.title == model.SAMPLE_COPY["title"] and props.subject == model.SAMPLE_COPY["header"]
    assert props.author == "PW" and props.comments == "" and props.created.year >= 2026
    ids = [d.get("id") for d in doc.element.body.iter(qn("wp:docPr"))]
    ids += [d.get("id") for d in doc.sections[0].header._element.iter(qn("wp:docPr"))]
    assert len(ids) == len(set(ids)) == 4                # the picture; the ruled sheet, watermark, logo
    assert set(stats) == {"questions", "paragraphs", "sub_runs", "sup_runs", "equations", "figures_placed", "boxes",
                          "tables", "est_pages"}
    assert stats["questions"] == 4 and stats["paragraphs"] == len(doc.paragraphs)
    assert 1 <= stats["est_pages"] <= 3


def test_a_copy_with_problems_is_refused_in_plain_words(tmp_path):
    copy = copying.deepcopy(model.SAMPLE_COPY)
    copy["sections"][0]["questions"][0]["ans"] = []
    with pytest.raises(model.AnswerError, match="Question 1 has no answer line"):
        docx_writer.build(copy, {}, tmp_path / "bad.docx")
    assert not (tmp_path / "bad.docx").exists()
    with pytest.raises(model.AnswerError):
        docx_writer.build(None, {}, tmp_path / "bad.docx")


@pytest.mark.parametrize("printer", docx_writer.PRINTERS)
def test_hindi_uses_bare_numbers_and_writes_along_the_headline(tmp_path, printer):
    copy = copying.deepcopy(model.SAMPLE_COPY)
    copy["language"] = "hindi"
    question = copy["sections"][0]["questions"][0]
    question.update(number="Q.1 (i)", ans=["Ans. (क) प्रकाश", "(ख) उत्तर: विस्थापन अभिक्रिया"])
    _, _, doc = _build(tmp_path, copy, printer=printer)
    assert _find(doc, "1(i)").text == "1(i)"
    assert _find(doc, "(क) प्रकाश").paragraph_format.left_indent.twips == 0
    ans = _find(doc, "(ख)")
    assert ans.text == "(ख) विस्थापन अभिक्रिया"
    assert ans.paragraph_format.space_before.pt == 22
    hindi = next(r for r in ans.runs if "विस्थापन" in r.text)
    fonts = hindi._r.rPr.rFonts
    assert {fonts.get(qn(k)) for k in ("w:ascii", "w:hAnsi", "w:cs")} == {"Nirmala UI"}
    assert hindi._r.rPr.find(qn("w:cs")) is not None and hindi._r.rPr.find(qn("w:szCs")).get(qn("w:val")) == "24"
    assert hindi._r.rPr.find(qn("w:bCs")) is not None
    header = doc.sections[0].header
    ruled = header._element.findall(".//wp:anchor", NS)[0]
    rid = next(ruled.iter(qn("a:blip"))).get(qn("r:embed"))
    lift = docx_writer.RULE_LIFT_PT[printer] + docx_writer.HINDI_HEADLINE_PT
    assert header.part.related_parts[rid].blob == docx_writer.ruled_png(lift)


def test_saved_untagged_fractions_limits_and_powers_remain_editable(tmp_path):
    copy = copying.deepcopy(model.SAMPLE_COPY)
    question = copy["sections"][0]["questions"][0]
    question["ans"] = [r"\frac {16} {5} \text{ (or } 3.2\text{)}"]
    question["blocks"] = [{"type": "equation", "text": r"\lim_{x\to0}\frac{\sin x}{x} = 1"},
                          {"type": "equation", "text": r"y = x²/3"},
                          {"type": "text", "text": r"A value of \(\frac{1}{3}\) follows."}]
    _, _, doc = _build(tmp_path, copy)
    ans = _find(doc, "Ans.\t")
    assert ans.text.endswith(" (or 3.2)") and ans._p.xpath(".//m:f")
    limit = doc.element.body.xpath(".//m:limLow")[0]
    assert "".join(node.text for node in limit.findall("m:lim//m:t", NS)) == "x→0"
    assert limit.getparent().getparent().find(".//m:f", NS) is not None
    assert doc.element.body.xpath(".//m:f/m:num/m:sSup")
    assert _find(doc, "A value of ")._p.xpath(".//m:f")
    assert model.plain("O^2-") == "O²⁻"
    assert model.runs("O^2- and 3 / 4 / 2026", plain_math=True) == [
        model.Run("O"), model.Run("2−", script="sup"), model.Run(" and 3 / 4 / 2026")]


def test_one_blank_rule_between_subpart_explanations(tmp_path):
    copy = copying.deepcopy(model.SAMPLE_COPY)
    question = copy["sections"][0]["questions"][0]
    question["ans"] = ["(i) One", "(ii) Two"]
    question["blocks"] = [{"type": "subhead", "text": "(i) First:"},
                          {"type": "text", "text": "Working"},
                          {"type": "subhead", "text": "(ii) Second:"},
                          {"type": "text", "text": "More working"}]
    _, _, doc = _build(tmp_path, copy)
    assert _find(doc, "(ii) Two").paragraph_format.space_before.pt == 22
    assert _find(doc, "(ii) Second").paragraph_format.space_before.pt == 22
    # an answer of two lines or more has a blank rule after it (the user, 14 Dec 2026); one line does not
    assert _find(doc, "(i) First").paragraph_format.space_before.pt == 22
    question["ans"] = ["(i) One"]
    _, _, doc = _build(tmp_path, copy)
    assert _find(doc, "(i) First").paragraph_format.space_before.pt == 0
    question["blocks"].insert(0, {"type": "or"})
    question["ans"] = ["(i) One", "(ii) Two"]
    _, _, doc = _build(tmp_path, copy)
    assert _find(doc, "— OR —").paragraph_format.keep_with_next          # never alone at a page's end


MATRIX_PRODUCT = (r"AB = \begin{bmatrix} 1 & -1 & 0 \\ 2 & 3 & 4 \\ 0 & 1 & 2 \end{bmatrix}"
                  r"\begin{bmatrix} 2 & 2 & -4 \\ -4 & 2 & -4 \\ 2 & -1 & 5 \end{bmatrix} = "
                  r"\begin{bmatrix} 2 + 4 + 0 & 2 - 2 + 0 & -4 + 4 + 0 \\ 4 - 12 + 8 & 4 + 6 - 4 & -8 - 12 + 20 \\"
                  r" 0 - 4 + 4 & 0 + 2 - 2 & 0 - 4 + 10 \end{bmatrix} = "
                  r"\begin{bmatrix} 6 & 0 & 0 \\ 0 & 6 & 0 \\ 0 & 0 & 6 \end{bmatrix} = 6I")
DETERMINANT = r"\Delta = \begin{vmatrix} b-c & c-a & a-b \\ c-a & a-b & b-c \\ a-b & b-c & c-a \end{vmatrix} = 0"


def test_matrices_and_determinants_print_as_grids(tmp_path):
    """The user, 14 Dec 2026: Q.2's determinant and Q.7's matrices printed as "b−c & c−a \\ …"."""
    omath, _ = docx_writer.build_omath(DETERMINANT, size=12, color=NAVY)
    grid = omath.find(".//m:m", NS)
    assert grid is not None and len(grid.findall("m:mr", NS)) == 3
    assert all(len(row.findall("m:e", NS)) == 3 for row in grid.findall("m:mr", NS))
    assert omath.find(".//m:dPr/m:begChr", NS).get(qn("m:val")) == "|"
    omath, _ = docx_writer.build_omath(r"A^T = \begin{pmatrix} 1 & 2 \\ 3 & 4 \end{pmatrix}^T", size=12, color=NAVY)
    assert omath.xpath(".//m:sSup[.//m:m]", namespaces=NS)
    assert docx_writer.maths_as_text(r"\begin{bmatrix} 2 & 3 \\ 1 & 2 \end{bmatrix}") == "[2, 3; 1, 2]"
    assert docx_writer.maths_as_text(r"x \in \mathbb{R}") == "x ∈ ℝ"
    from note_studio.typeset import formulas
    made = formulas.render(DETERMINANT, 12, display=True)
    assert made.height > 3 * 12 and made.width > 100                   # three rows, drawn as a grid
    copy = copying.deepcopy(model.SAMPLE_COPY)
    blocks = copy["sections"][1]["questions"][0]["blocks"]
    blocks += [{"type": "equation", "text": f"[[MATH_BLOCK: {DETERMINANT}]]"}]
    _, _, doc = _build(tmp_path, copy)
    assert doc.element.body.xpath(".//m:oMathPara//m:m")
    _, _, google = _build(tmp_path, copy, printer="google")
    assert not [p for p in google.paragraphs if "&" in p.text or "\\\\" in p.text]


def test_a_formula_wider_than_the_line_is_cut_at_its_equals_signs(tmp_path):
    """The user, 14 Dec 2026: Q.7's step 4 ran off the page (Google never wraps an equation)."""
    assert docx_writer.split_at_relations(r"A = \left(\frac{a=b}{2}\right) \Rightarrow x \leq 3") == [
        "A ", r"= \left(\frac{a=b}{2}\right) ", r"\Rightarrow x ", r"\leq 3"]
    assert docx_writer.split_at_relations(MATRIX_PRODUCT)[0] == "AB "
    copy = copying.deepcopy(model.SAMPLE_COPY)
    copy["sections"][1]["questions"][0]["blocks"] += [{"type": "equation", "text": f"[[MATH_BLOCK: {MATRIX_PRODUCT}]]"}]
    _, _, google = _build(tmp_path, copy, printer="google")
    body = google.element.body
    room = docx_writer.TEXT_WIDTH * 635                                  # twips to EMU
    held = [p for p in body.iter(qn("w:p")) if p.xpath(".//wp:docPr[@name='formula']")]
    assert len(held) >= 2
    for paragraph in held:
        indent = paragraph.find("w:pPr/w:ind", NS)
        left = int(indent.get(qn("w:left")) or 0) * 635 if indent is not None else 0
        for anchor in paragraph.xpath(".//wp:anchor"):
            x = int(anchor.find("wp:positionH/wp:posOffset", NS).text)
            assert x + int(anchor.find("wp:extent", NS).get("cx")) <= room + left + 1


def test_a_whole_line_formula_sits_on_a_rule():
    """The user, 14 Dec 2026: a ruled line ran through the middle of each formula. Its baseline sits
    on a rule; the rule passes between a fraction's bar and its denominator."""
    rule = docx_writer.LINE_PT - docx_writer.RULE_LIFT_PT["google"]
    assert docx_writer.display_slot(14.0, 10.0, 4.0) == (1, rule - docx_writer.GOOGLE_SITS)
    for height, ascent in ((25.2, 16.49), (44.0, 22.0), (70.0, 40.0), (40.0, 33.0)):
        lines, base = docx_writer.display_slot(height, ascent, height - ascent)
        on = (base - rule + docx_writer.DISPLAY_SITS_PT) / docx_writer.LINE_PT
        assert on == pytest.approx(round(on), abs=1e-6)                 # on one of its rules
        assert base - ascent >= -docx_writer.DISPLAY_REACH_PT[0]
        assert base + height - ascent <= lines * docx_writer.LINE_PT + docx_writer.DISPLAY_REACH_PT[1]


def test_vectors_and_hats_are_drawn_over_their_letter_in_the_google_copy(tmp_path):
    """The user, 14 Dec 2026: Google drew → and ^ beside the letter, over the space after it."""
    writer = docx_writer._Writer
    assert writer.picture_maths(model.Run(r"\vec{a} \cdot \hat{k}", math="inline"))
    assert writer.picture_maths(model.Run("k̂ and x̄"))
    assert not writer.picture_maths(model.Run("naïve î"))                # letters Calibri has
    copy = copying.deepcopy(model.SAMPLE_COPY)
    copy["sections"][1]["questions"][0]["blocks"] += [
        {"type": "text", "text": "Here [[MATH_INLINE: \\vec{r} = 2\\hat{i} - \\hat{k}]] and the mean x̄ of the data."}]
    _, _, google = _build(tmp_path, copy, printer="google")
    line = next(p for p in google.paragraphs if p.text.lstrip("​").startswith("Here"))
    assert len(line._p.xpath(".//wp:anchor")) == 2
    assert "⃗" not in line.text and "̄" not in line.text and "of the data." in line.text


def test_a_table_column_is_as_wide_as_its_longest_word():
    """The user, 14 Dec 2026: the header "Total" broke as "Tota/l"."""
    rows = [["Class interval of the marks", "f", "Total"], ["0 - 10 marks in the test of the year", "5", "5"]]
    widths = docx_writer.column_widths(rows, 6000, header=True)
    assert sum(widths) == 6000
    need = docx_writer.text_width.width("Total", docx_writer.TABLE_SIZE, bold=True) * 20 + 2 * docx_writer.CELL_MARGIN
    assert widths[2] >= need


def test_google_text_keeps_calibri_and_takes_cambria_math_only_for_what_calibri_lacks(tmp_path):
    """The user, 14 Dec 2026: three maths styles and mixed fonts in one line (Google prints a sign
    its Calibri lacks in Arial or a Japanese font)."""
    copy = copying.deepcopy(model.SAMPLE_COPY)
    copy["sections"][1]["questions"][0]["blocks"] += [
        {"type": "text", "text": "Since [[MATH_INLINE: x \\neq -2]], the value is 5 − 3 = 2."}]
    _, _, google = _build(tmp_path, copy, printer="google")
    line = next(p for p in google.paragraphs if p.text.lstrip("​").startswith("Since"))
    cambria = "".join(r.text for r in line.runs if r.font.name == "Cambria Math")
    assert set(cambria) <= {"≠", "−", " "} and "≠" in cambria and "−" in cambria


def test_maths_that_reaches_far_below_its_line_gets_more_lines_and_is_never_cut(tmp_path):
    """The user, 12 Dec 2026: the bottoms of fractions were cut off. Word sets an exact line's baseline
    80 % of the way down, so two lines (44 pt) keep 8.8 pt below it; these reach further. Word's tall
    lines are "at least" whole lines, as many as the maths needs."""
    nested = (r"R_A = \frac{G\left(\frac{I_g G}{I_0 - I_g}\right)}{\frac{I_g G}{I_0 - I_g} + G} = "
              r"\frac{G I_g}{I_0}")
    subscripts = r"\frac{1}{C_2} = \frac{1}{C_a} + \frac{1}{C_b}"
    for latex in (nested, subscripts):
        assert docx_writer.maths_extent(latex, 12, display=True)[1] > 0.2 * 44
    assert docx_writer.maths_extent(r"\frac{1}{v} + \frac{1}{u}", 12, display=False)[1] < 0.2 * 44
    copy = copying.deepcopy(model.SAMPLE_COPY)
    blocks = copy["sections"][1]["questions"][0]["blocks"]
    blocks += [{"type": "equation", "text": f"[[MATH_BLOCK: {nested}]]"},
               {"type": "equation", "text": f"[[MATH_BLOCK: {subscripts}]]"}]
    _, _, doc = _build(tmp_path, copy)
    held = [p.getparent() for p in doc.element.body.xpath(".//m:oMathPara")]
    heights = {"".join(t.text for t in p.iter(qn("m:t")))[:3]: _line(p) for p in held}
    assert heights["RA="] == ("atLeast", 3 * 440)
    assert heights["1C2"] == ("atLeast", 2 * 440)
    _, _, google = _build(tmp_path, copy, printer="google")
    formulas = [p for p in google.element.body.iter(qn("w:p")) if p.xpath(".//wp:docPr[@name='formula']")]
    lines = sorted(_line(p)[1] // 433 for p in formulas)
    assert all(_line(p)[0] == "exact" for p in formulas) and lines[-1] >= 3       # the nested one, unshrunk


def test_text_mode_symbols_print_as_symbols():
    """Run 141 (15 Dec 2026): "\\text{\\textpi} R^2 H" printed "extpi" (and "textpi" once mended)."""
    latex, words = docx_writer.prepare_latex(r"\frac{\text{\textpi} R^2 H}{\text{\textpi} r^2 h}")
    assert [w for w, _ in words] == ["π", "π"]
    assert docx_writer.kit_symbols(r"\textsum f_i + \textsurd 3") == "∑ f_i + √ 3"


def test_a_typed_root_sign_is_drawn_as_a_root_and_stays_in_its_line():
    """Row 38 (15 Dec 2026): "x = 50/√3 m" drawn with the typed √ was too deep for its line, so the copy
    Google prints set it large on a line of its own; drawn as \\sqrt it sits in the line."""
    assert docx_writer.for_mathtext(r"\frac{50}{√3}") == r"\frac{50}{\sqrt{3}}"
    assert docx_writer.for_mathtext(r"√(7^2 − 3^2) = √40.5") == r"\sqrt{7^2 − 3^2} = \sqrt{40.5}"
    assert docx_writer.for_mathtext(r"\frac{√x}{√\pi}") == r"\frac{\sqrt{x}}{\sqrt{\pi}}"
    assert docx_writer.prepare_latex(r"\frac{50}{√3}")[0] == r"\frac{50}{\sqrt{3}}"
    from note_studio.typeset import formulas

    made = formulas.render(docx_writer.for_mathtext(r"\frac{50}{√3}"), 11, display=False)
    assert docx_writer._inline_base(made) is not None


def test_a_line_with_formula_pictures_has_its_space_above_as_empty_lines(tmp_path):
    """Row 35 (15 Dec 2026): an "OR:" answer line at the top of a page printed its fractions a line below its
    text: Google drops a paragraph's space above for the text there, not for its floating pictures."""
    copy = copying.deepcopy(model.SAMPLE_COPY)
    question = copy["sections"][0]["questions"][0]
    question["ans"] = ["Main: tan^{−1}([[MATH_INLINE: \\frac{y}{x}]]) = log|x| + C",
                       "OR: [[MATH_INLINE: \\frac{4}{7}]] tan^{−1}([[MATH_INLINE: \\frac{x}{4}]]) + C"]
    out = tmp_path / "or.docx"
    docx_writer.build(copy, {}, out, printer="google")
    doc = Document(str(out))
    for paragraph in doc.paragraphs:
        if paragraph._p.xpath(".//wp:anchor") and paragraph.text.strip("​\t "):
            spacing = paragraph._p.find(qn("w:pPr") + "/" + qn("w:spacing"))
            assert spacing is None or int(spacing.get(qn("w:before")) or 0) == 0, paragraph.text
    line = next(p for p in doc.paragraphs if "OR:" in p.text)
    before = line._p.getprevious()
    assert not "".join(t.text or "" for t in before.iter(qn("w:t"))).strip("​\t ")   # the empty line above it
    assert before.find(qn("w:pPr") + "/" + qn("w:keepNext")) is not None


def test_text_mode_symbols_in_a_formula_picture_are_drawn_as_symbols():
    """Row 41 (15 Dec 2026): the copy Google prints drew \\text{\\textpi} as a tab box and "extpi"."""
    assert docx_writer.for_mathtext(r"\frac{\text{\textpi} R^2 H}{\text{\textpi} r^2 h}") == \
        r"\frac{\text{π} R^2 H}{\text{π} r^2 h}"
    assert docx_writer.for_mathtext(r"\frac{\text{\textsum} f_i x_i}{\text{\textsum} f_i}") == \
        r"\frac{\text{∑} f_i x_i}{\text{∑} f_i}"
    assert docx_writer.for_mathtext(r"x_1 = \frac{1}{\text{\textsurd}3}") == r"x_1 = \frac{1}{\sqrt{3}}"


def _float_x(paragraph) -> float:
    """The first formula picture's left edge in pt (EMU / 12700)."""
    return int(paragraph._p.xpath(".//wp:anchor/wp:positionH/wp:posOffset")[0].text) / 12700


def test_text_before_a_formula_picture_has_room_for_a_width_a_little_off(tmp_path):
    """Row 47 (15 Dec 2026): ∫ printed wider than its table width, the text ran past its tab stop, the tab
    jumped to the next one and every fraction after it printed over the wrong words."""
    assert docx_writer.text_width.width("∫", 12) == pytest.approx(0.587 * 12)
    assert docx_writer.text_width.width("√", 12) == pytest.approx(0.658 * 12)
    extra = "and here are many more words of the same line "
    copy = copying.deepcopy(model.SAMPLE_COPY)
    copy["sections"][1]["questions"][0]["blocks"] += [
        {"type": "text", "text": "Short [[MATH_INLINE: \\frac{1}{3}]] is the value."},
        {"type": "text", "text": f"Short {extra}[[MATH_INLINE: \\frac{{1}}{{3}}]] is the value."}]
    _, _, google = _build(tmp_path, copy, printer="google")
    short, long_ = [p for p in google.paragraphs if p.text.lstrip("​").startswith("Short")]
    words = docx_writer.text_width.width(extra, 12)
    assert _float_x(long_) - _float_x(short) >= words * (1 + docx_writer.TAB_SLACK) - 0.1


def test_a_fraction_a_little_too_tall_for_its_line_is_drawn_smaller_in_it(tmp_path):
    """Row 47 (15 Dec 2026): d²y/dx² went onto lines of its own and the sentence ran on under it."""
    copy = copying.deepcopy(model.SAMPLE_COPY)
    copy["sections"][1]["questions"][0]["blocks"] += [
        {"type": "text", "text": "Highest-order derivative is [[MATH_INLINE: \\frac{d^2y}{dx^2}]] (order = 2)."}]
    _, _, google = _build(tmp_path, copy, printer="google")
    line = next(p for p in google.paragraphs if p.text.lstrip("​").startswith("Highest"))
    assert line._p.xpath(".//wp:anchor") and "(order = 2)." in line.text


def test_a_formula_in_the_line_under_a_whole_line_formula_never_runs_into_it(tmp_path):
    """Row 47's Q.6 (15 Dec 2026): a whole-line fraction's bottom and the next line's fraction overlapped."""
    tall = r"\frac{(1+\sin x)^2}{1-\sin^2 x}"
    copy = copying.deepcopy(model.SAMPLE_COPY)
    copy["sections"][1]["questions"][0]["blocks"] += [
        {"type": "equation", "text": f"[[MATH_BLOCK: {tall}]]"},
        {"type": "text", "text": "Simplifying [[MATH_INLINE: \\frac{d^2y}{dx^2}]] holds."}]
    out = tmp_path / "under.docx"
    writer_below = []
    real = docx_writer._Writer.google_text_line

    def watched(self, atoms, **kw):
        text = "".join(a.text for a in atoms if a.kind == "text")
        writer_below.append((text, self.below, self.lines, [a.base - a.made.ascent for a in atoms if a.kind == "box"]))
        return real(self, atoms, **kw)

    docx_writer._Writer.google_text_line = watched
    try:
        docx_writer.build(copy, {}, out, printer="google")
    finally:
        docx_writer._Writer.google_text_line = real
    _, below, lines, tops = next(w for w in writer_below if w[0].startswith("Simplifying"))
    assert below[0] == lines                                              # right under the formula
    assert below[1] > min(tops) - docx_writer.CLEAR_PT                    # it would have run into it
    doc = Document(str(out))
    line = next(p for p in doc.paragraphs if p.text.lstrip("​").startswith("Simplifying"))
    before = line._p.getprevious()
    assert not "".join(t.text or "" for t in before.iter(qn("w:t"))).strip("​\t ")
    assert not before.xpath(".//wp:anchor")                                # an empty ruled line between


def test_an_arrow_over_a_greek_letter_is_drawn_over_it_in_the_google_copy(tmp_path):
    """Row 33 (16 Dec 2026): "τ⃗ = p⃗ × E⃗" printed τ's arrow beside it, and the pictures after it moved."""
    assert docx_writer._Writer.picture_maths(model.Run("τ⃗ = p⃗ × E⃗"))
    copy = copying.deepcopy(model.SAMPLE_COPY)
    copy["sections"][1]["questions"][0]["blocks"] += [{"type": "text", "text": "Torque τ⃗ = p⃗ × E⃗ = 0."}]
    _, _, google = _build(tmp_path, copy, printer="google")
    line = next(p for p in google.paragraphs if p.text.lstrip("​").startswith("Torque"))
    assert len(line._p.xpath(".//wp:anchor")) == 3 and "⃗" not in line.text


def test_subscript_letters_print_as_small_letters_in_the_google_copy(tmp_path):
    """Rows 83 and 89 (16 Dec 2026): "Cₚ" and "aₙ" printed an empty box: Google's fonts lack those letters."""
    copy = copying.deepcopy(model.SAMPLE_COPY)
    copy["sections"][1]["questions"][0]["blocks"] += [{"type": "text", "text": "Ratio of Cₚ to Cₛ, and aₙ = xⁿ."}]
    _, _, google = _build(tmp_path, copy, printer="google")
    line = next(p for p in google.paragraphs if p.text.lstrip("​").startswith("Ratio"))
    assert not docx_writer._SCRIPT_LETTER.search(line.text)
    small = {(r.text, bool(r.font.subscript), bool(r.font.superscript)) for r in line.runs if r.text in "psn"}
    assert {("p", True, False), ("s", True, False), ("n", True, False), ("n", False, True)} <= small
