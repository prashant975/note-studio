"""COPY + pictures -> the Word "Solved Answer Copy", in the reference format (SPEC.md §1).

The steps of build():

1. Check the copy (model.validate_copy). A copy with problems is refused in plain words.
2. Page: A4 portrait with the reference margins and header/footer distances. Normal is
   Calibri 12 (§1.1, §1.5).
3. Header: the ruled A4 sheet as a full-page picture behind the text, the PW logo at the
   top left, and the bold 10 pt header line (§1.2, §1.3). python-docx makes inline
   pictures only, so each picture is added inline and then swapped for a ``wp:anchor``
   built like assets/reference_header1.xml.
4. Footer: "– PAGE –", centred, 10 pt (§1.4), with a cached "1" for viewers that do not
   update fields.
5. Body: the title lines, then each section and question, block by block (§1.7). Every
   line is exactly 22 pt, or a whole number of 22 pt lines, so the text sits on the rules.
   Black is for structure, navy for answer content. Question numbers are centred, with
   one blank rule between answers and sub-parts. Hindi uses bare numbers and answer text.
6. The fixes of §3:
   - a TAB after "Ans.", "•" and a step's marker, so wrapped lines line up with the text;
   - sub/superscripts are real ``vertAlign`` runs that keep the bold of their run;
   - spacing before the next answer, so a page never starts with blank lines;
   - captions numbered in order of appearance ("Fig. 1: …");
   - pictures 4-14 cm wide and at most 9 cm tall, in a slot of whole ruled lines;
   - native Word equations (equation_kit); a line holding tall maths is two lines high;
   - tables and the labelled box for a missing picture, with thin navy borders;
   - a Devanagari font for Hindi and Sanskrit text.
7. Metadata (title, subject, author, dates). python-docx's blank thumbnail is removed.
8. Save to a temporary file, move it into place, and return the counts.

The user's points of 9 December 2026 (run 29: "header paper code water mark, logo, fractions,
equations correction, diagram enlarge", and the letters stood in the middle of the ruled lines):
- The ruled lines are lifted so each line's text sits on its rule. Word puts a 22 pt line's
  baseline about 4.4 pt above the rule and Google Docs (which prints the PDF) about 8 pt, so each
  gets its own lift (``printer``).
- The logo is the PW logo the NEET-JEE notes print, and a faded copy of it is the watermark in the
  middle of every page, under the text (render.pw_logos: the same picture and strength).
- Maths: words (\\text{Mean}, \\mathrm, \\operatorname, a capitalised word, HCF, units after a number)
  are upright words, not slanted letters; ^\\circ is a degree sign; the spaces LaTeX ignores in maths
  are dropped, so Word's own spacing around = and + is not doubled; maths on a bold line is bold.
- A line that is one formula is a display equation, so its fractions are full size.
- Diagrams print 1.4 times the width they were asked for (6-15 cm, at most 12 cm tall).
"""
from __future__ import annotations

import functools
import io
import math
import os
import re
import unicodedata
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from docx import Document
from docx.enum.table import WD_ROW_HEIGHT_RULE
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.image.image import Image as DocxImage
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Emu, Pt, RGBColor, Twips

from ..typeset import latex_blocks
from . import model, text_width
from .answer import split_choice
from .paper import question_number

NAVY = RGBColor.from_string(model.NAVY_HEX)
BLACK = RGBColor.from_string(model.BLACK_HEX)
CENTER, JUSTIFY = WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.JUSTIFY
LINE = 440                       # twips: one ruled line (22 pt)
LINE_PT = 22.0
LINES_PER_PAGE = 32              # the text block is exactly 32 ruled lines
GAP_LINES = 1                    # one blank rule between answers
PAGE = {"width": 11906, "height": 16838, "top": 1440, "bottom": 1318, "left": 1760, "right": 720,
        "header": 200, "footer": 160}
TEXT_WIDTH = PAGE["width"] - PAGE["left"] - PAGE["right"]       # 9426 twips
ASSETS = Path(__file__).with_name("assets")
# The two header pictures, placed exactly as in the reference header (§1.2, §1.3).
RULED = {"file": "ruled_a4.png", "id": 99, "name": "ruled", "x": 0, "y": 0, "cx": 7560309, "cy": 10692130,
         "behind": 1, "height": 0}
LOGO = {"file": "pw_logo.png", "id": 100, "name": "logo", "x": 1117600, "y": 76200, "cx": 533400, "cy": 533400,
        "behind": 0, "height": 5}
# The faded PW logo in the middle of the page, under the text and over the ruled sheet (124 mm,
# as the NEET-JEE notes print it).
WATERMARK_MM = 124.0
WATERMARK = {"id": 101, "name": "watermark", "behind": 1, "height": 1}
EMU_PER_MM = 36000
# How far the ruled lines are lifted (pt) so that a line's text sits on its rule, for each program
# that shows the file: Word (the download) and Google Docs (which prints the PDF).
PRINTERS = ("word", "google")
RULE_LIFT_PT = {"word": 3.4, "google": 8.5}
# At 12 pt the Devanagari headline sits about 7.5 pt above the alphabetic baseline.
HINDI_HEADLINE_PT = 7.5
# Google Docs prints a set line height 1.73 % taller (440 twips print as 22.38 pt, measured
# 9 Dec 2026), so its copy asks for 433 twips to print 22.02 pt, on the rules all down the page.
# It also makes a line taller to hold a picture or one of its own equations, so in its copy the
# maths inside a line of text is text, and pictures float over empty lines.
BAND = {"word": LINE, "google": 433}
GOOGLE_BORDER = 15               # twips: Google prints each table row's border line 0.75 pt into the rows
# (left, hanging) in twips for each line kind (§1.7).
INDENT = {"ans": (560, 560), "ans_more": (560, 0), "subhead": (120, 0), "bullet": (480, 240), "step": (480, 360),
          "final": (480, 0), "text": (480, 0), "table": (480, 0)}
ENLARGE = 1.4                    # diagrams print this many times the width they were asked for
PICTURE_WIDTH_CM = (6.0, 15.0)
PICTURE_HEIGHT_CM = 12.0
DEFAULT_WIDTH_CM = 9.0
PICTURE_ROOM_PT = 8.0            # Word: at least this much room above a picture in its slot
BOX_LINES = 5                    # a labelled box is at least this many ruled lines tall
CELL_MARGIN = 100                # twips, left and right inside a table cell (top and bottom are 0)
BORDER = 4                       # eighths of a point: a thin line
TABLE_SIZE = 11
WORD_ROOM = 40                   # twips a table column keeps beside its longest word
DEVANAGARI = re.compile(r"[ऀ-ॿ꣠-ꣿ᳐-᳿]")
DEVANAGARI_FONT = "Nirmala UI"
# Exact 22 pt clips tall maths: these get two ruled lines.
_TALL = re.compile(r"\\(?:[dtc]?frac|sqrt|sum|prod|i{1,3}nt|oint|over|binom)(?![A-Za-z])|"
                   r"\\lim\s*(?:\\limits\s*)?_|\\begin\s*\{")      # \begin{vmatrix}: a matrix, cases
_GROUP = r"(?:\{[^{}]*\}|\\[A-Za-z]+|[^\s{}\\])"
_STACKED = re.compile(r"_\s*" + _GROUP + r"\s*\^|\^\s*" + _GROUP + r"\s*_")
_PART = re.compile(r"^\s*(?:\*\*)?\(([\w]{1,4})\)(?=\s|\*\*|$|[:.])")
_HINDI_ANSWER_PREFIX = re.compile(r"^(\([\w]{1,4}\)\s+)?(?:\*\*)?"
                                  r"(?:ans(?:wer)?\s*[.:：]|उत्तर\s*[.:：–—-])(?:\*\*)?\s*", re.I)
_EQUATION_SYNTAX = re.compile(r"(?:\b[A-Za-z]\b|\b(?:sin|cos|tan|log|ln)\b|[\s\d.+−\-*/=<>()\[\]{}|×÷≈≤≥→∴,])+")
# "Fig. 3:", "Figure x.", "Fig 2.1 -", "Fig:" at the start of a caption (replaced by the real number).
_FIG_PREFIX = re.compile(
    r"^\s*(?:fig(?:ure)?s?|चित्र)"
    r"(?:\.?\s*(?:no\.?\s*)?(?:\d+(?:[.\-]\d+)*[a-z]?(?:\s*\([a-z0-9]+\))?|(?:[ivx]+|[a-z])\b)\s*[:.\-–—)]?"
    r"|\s*[.:\-–—])\s*", re.I)
_SZCS_BEFORE = ("w:highlight", "w:u", "w:effect", "w:bdr", "w:shd", "w:fitText", "w:vertAlign", "w:rtl", "w:cs",
                "w:em", "w:lang", "w:eastAsianLayout", "w:specVanish", "w:oMath")
_ANCHOR = (
    '<wp:anchor {ns} distT="0" distB="0" distL="0" distR="0" simplePos="0" relativeHeight="{height}" '
    'behindDoc="{behind}" locked="1" layoutInCell="1" allowOverlap="1">'
    '<wp:simplePos x="0" y="0"/>'
    '<wp:positionH relativeFrom="page"><wp:posOffset>{x}</wp:posOffset></wp:positionH>'
    '<wp:positionV relativeFrom="page"><wp:posOffset>{y}</wp:posOffset></wp:positionV>'
    '<wp:extent cx="{cx}" cy="{cy}"/><wp:effectExtent l="0" t="0" r="0" b="0"/><wp:wrapNone/>'
    '<wp:docPr id="{id}" name="{name}"/><wp:cNvGraphicFramePr/>'
    '<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
    '<pic:pic><pic:nvPicPr><pic:cNvPr id="0" name="{name}.png"/><pic:cNvPicPr/></pic:nvPicPr>'
    '<pic:blipFill><a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
    '<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm><a:prstGeom prst="rect"/></pic:spPr>'
    '</pic:pic></a:graphicData></a:graphic></wp:anchor>')
# A formula picture floating over its empty line (Google copy): placed from the text's left edge and
# the line's top, in front of the ruled sheet, the text never moved by it.
_FLOAT = (
    '<wp:anchor {ns} distT="0" distB="0" distL="0" distR="0" simplePos="0" relativeHeight="10" '
    'behindDoc="0" locked="0" layoutInCell="1" allowOverlap="1">'
    '<wp:simplePos x="0" y="0"/>'
    '<wp:positionH relativeFrom="column"><wp:posOffset>{x}</wp:posOffset></wp:positionH>'
    '<wp:positionV relativeFrom="paragraph"><wp:posOffset>{y}</wp:posOffset></wp:positionV>'
    '<wp:extent cx="{cx}" cy="{cy}"/><wp:effectExtent l="0" t="0" r="0" b="0"/><wp:wrapNone/>'
    '<wp:docPr id="1" name="{name}"/><wp:cNvGraphicFramePr/>'
    '<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
    '<pic:pic><pic:nvPicPr><pic:cNvPr id="0" name="{name}.png"/><pic:cNvPicPr/></pic:nvPicPr>'
    '<pic:blipFill><a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
    '<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm><a:prstGeom prst="rect"/></pic:spPr>'
    '</pic:pic></a:graphicData></a:graphic></wp:anchor>')
GOOGLE_SITS = 1.0                # pt between a floating formula's baseline and its rule

# ---- the copy Google prints: lines of text with formulas in them (the user, 14 Dec 2026: fractions
# were cut onto lines of their own). Distances in pt from a one-line paragraph's top: Google sets
# its text's baseline about 2 pt above the rule (measured on a printed copy).
RULE_IN_LINE_PT = LINE_PT - RULE_LIFT_PT["google"]   # 13.5: the line's rule
TEXT_BASELINE_PT = 11.5
INLINE_RAISE_PT = 4.0            # a formula inside a line sits at most this much above the text's baseline,
INLINE_REACH_PT = (6.0, 2.0)     # reaching at most 6 pt above the line's top and 2 pt below its rule
INLINE_WIDE = 0.55               # wider than this share of the line: a line of its own
LINE_ROOM_PT = 6.0               # kept free at a laid-out line's end (the widths are estimates)
TAB_ROOM_PT = 1.5                # between text and the formula after it
TAB_SLACK = 0.015                # and this share of the text since the last stop: a width a little off then
#                                  never runs the text past its stop (its tab would jump to the next one and
#                                  every formula after it would print over the wrong words: row 47, 15 Dec 2026)
AFTER_FORMULA_PT = 1.5           # between a formula and the text after it (0.6 put a bracket against a
#                                  small fraction's last figure: "π/4)" in row 47, 16 Dec 2026)
INLINE_SHRINK = 0.9              # a formula a little too tall for a line of text (d²y/dx²) is drawn this much
#                                  smaller in the line, not on lines of its own
CLEAR_PT = 1.0                   # kept between a whole-line formula's bottom and a formula in the line below
DISPLAY_SITS_PT = 0.3            # a whole-line formula's baseline above its rule: the rule passes
#                                  between a fraction's bar and its denominator
DISPLAY_REACH_PT = (5.0, 2.0)    # how far it may reach above its lines' top and below their bottom
CONTINUED_INDENT = 360           # twips: the next lines of a formula cut at its = signs
_PUNCTUATION_AFTER = re.compile(r"[.,;:!?]+")
# Accents Google draws beside the letter (over the space after it), and the formula that draws them.
_ACCENTS = {"̂": r"\hat", "̄": r"\bar", "̅": r"\overline", "⃗": r"\vec", "⃑": r"\vec",
            "̇": r"\dot", "̃": r"\tilde", "̈": r"\ddot", "̌": r"\check", "̆": r"\breve"}
_LOOSE_MARK = re.compile("[" + "".join(_ACCENTS) + "]")
# a Greek letter too: "τ⃗" printed its arrow beside the τ, wider than counted, and the line's pictures moved
# onto the wrong words (row 33, 16 Dec 2026)
# Subscript and superscript letters Google's Calibri and Cambria Math lack: "Cₚ", "aₙ" printed an empty box
# (rows 83 and 89, 16 Dec 2026). The copy Google prints sets them as small letters, as it does "x_1".
_SUB_LETTER = str.maketrans("ₐₑₒₓₔₕₖₗₘₙₚₛₜᵢⱼᵣᵤᵥᵦᵧᵨᵩᵪ", "aeoxəhklmnpstijruvβγρφχ")
_SUP_LETTER = str.maketrans("ⁿⁱᵃᵇᶜᵈᵉᶠᵍʰʲᵏˡᵐᵒᵖʳˢᵗᵘᵛʷˣʸᶻ", "niabcdefghjklmoprstuvwxyz")
_SCRIPT_LETTER = re.compile("[" + "".join(map(chr, _SUB_LETTER)) + "".join(map(chr, _SUP_LETTER)) + "]")
_SCRIPT_LETTERS = re.compile("([" + "".join(map(chr, _SUB_LETTER)) + "]+|[" + "".join(map(chr, _SUP_LETTER)) + "]+)")
_MARKED_LETTER = re.compile("([A-Za-z0-9\u0391-\u03a9\u03b1-\u03c9\u03d1\u03d5])([" + "".join(_ACCENTS) + "]+)")
_RELATION = re.compile(r"\\(?:Rightarrow|Longrightarrow|implies|iff|Leftrightarrow|Longleftrightarrow|approx|"
                       r"leq?|geq?|neq?|equiv)(?![A-Za-z])|[=<>≤≥≠≈⇒⟹⇔]")


@dataclass
class _Atom:
    """A piece of a Google line: "text", "space", "tab" (the marker's), "box" (a formula inside the
    line) or "display" (a formula that needs a line of its own)."""
    kind: str
    text: str
    bold: bool
    script: str
    color: RGBColor
    size: float
    made: object = None
    width: float = 0.0
    base: float = 0.0
    suffix: str = ""


def _inline_base(made) -> float | None:
    """Where a formula inside a line of text has its baseline (pt below the line's top): the text's,
    lifted a little when its bottom would cross the rule. None when it does not fit in the line."""
    base = max(TEXT_BASELINE_PT - INLINE_RAISE_PT, min(TEXT_BASELINE_PT, RULE_IN_LINE_PT - 0.4 - made.depth))
    if base - made.ascent < -INLINE_REACH_PT[0] or base + made.depth > RULE_IN_LINE_PT + INLINE_REACH_PT[1]:
        return None
    return base


def display_slot(height: float, ascent: float, depth: float) -> tuple[int, float]:
    """(ruled lines, baseline in pt below the first line's top) for a whole-line formula: the fewest
    lines whose rule it can sit on (the user, 14 Dec 2026: a rule ran through each formula's middle)."""
    if height + 2 <= LINE_PT:
        return 1, RULE_IN_LINE_PT - GOOGLE_SITS
    for lines in range(1, 16):
        for rule in range(lines):
            base = RULE_IN_LINE_PT + rule * LINE_PT - DISPLAY_SITS_PT
            if base - ascent >= -DISPLAY_REACH_PT[0] and base + depth <= lines * LINE_PT + DISPLAY_REACH_PT[1]:
                return lines, base
    lines = max(1, math.ceil((height + 2) / LINE_PT - 1e-6))
    return lines, lines * LINE_PT / 2 - RULE_LIFT_PT["google"] - height / 2 + ascent


def split_at_relations(latex: str) -> list[str]:
    """``latex`` cut before each = (⇒, ≤ …) that is not inside braces, \\left…\\right or an
    environment: "A = B = C" is ["A ", "= B ", "= C"]."""
    text = str(latex or "")
    chunks, depth, start, i = [], 0, 0, 0
    while i < len(text):
        char = text[i]
        if char == "\\":
            command = re.match(r"\\([A-Za-z]+|.)", text[i:])
            name = command.group(1) if command else ""
            if name in ("left", "begin"):
                depth += 1
            elif name in ("right", "end"):
                depth -= 1
            elif depth == 0 and _RELATION.match(text, i) and text[start:i].strip():
                chunks.append(text[start:i])
                start = i
            i += command.end() if command else 1
            continue
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
        elif depth == 0 and _RELATION.match(text, i) and text[start:i].strip() and text[i - 1] not in "<>!":
            chunks.append(text[start:i])
            start = i
            while i + 1 < len(text) and text[i + 1] in "=<>":
                i += 1
        i += 1
    chunks.append(text[start:])
    return [chunk for chunk in chunks if chunk.strip()]


def build(copy: dict, figures: dict[str, dict], out_path: Path, *, logo: bool = True, printer: str = "word") -> dict:
    """Write the answer copy to ``out_path`` and return what it holds:
    {"questions", "paragraphs", "sub_runs", "sup_runs", "equations", "figures_placed",
    "boxes", "tables", "est_pages"}. A copy with shape problems raises model.AnswerError.
    ``printer`` is the program that will show it: "word" (the download) or "google" (the copy
    Google Docs prints as the PDF); only where the ruled lines sit differs."""
    if not isinstance(copy, dict):
        raise model.AnswerError("The Word file was not made: the answer copy is not readable.")
    copy = model.printable_all(copy)                 # a character Word cannot hold never stops the file
    problems = model.validate_copy(copy)
    if problems:
        raise model.AnswerError(f"The Word file was not made: {problems[0]}")
    if printer not in PRINTERS:
        raise ValueError(f"unknown printer {printer!r}")
    writer = _Writer(copy, figures if isinstance(figures, dict) else {})
    writer.printer = printer
    writer.page()
    writer.header(logo)
    writer.footer()
    writer.body()
    return writer.finish(Path(out_path))


# --------------------------------------------------------------------------- small helpers
@functools.lru_cache(maxsize=1)
def _maths():
    """equation_kit.math_renderer from the hand-drawn notes engine (imported once)."""
    from note_studio import engine_catalog

    engine_catalog.put_shortnotes_on_path()
    from equation_kit import math_renderer

    return math_renderer


# LaTeX symbols the engine copy's equation_kit does not know: it writes their names as words
# ("△ADB sim △ABC"). They become the symbol before it builds the equation. Function names
# (sin, log, gcd …) are words on purpose and stay.
KIT_SYMBOLS = {
    "sim": "∼", "simeq": "≃", "nsim": "≁", "ncong": "≇", "triangleq": "≜", "doteq": "≐",
    "square": "□", "Box": "□", "blacksquare": "■", "diamond": "⋄", "Diamond": "◇", "bigtriangleup": "△",
    "vartriangle": "△", "measuredangle": "∡", "sphericalangle": "∢", "odot": "⊙", "oplus": "⊕",
    "otimes": "⊗", "ominus": "⊖", "star": "⋆", "bullet": "•", "dots": "…", "dotsc": "…", "dotsb": "⋯",
    "hbar": "ℏ", "hslash": "ℏ", "ell": "ℓ", "Re": "ℜ", "Im": "ℑ", "aleph": "ℵ", "wp": "℘",
    "lfloor": "⌊", "rfloor": "⌋", "lceil": "⌈", "rceil": "⌉", "lvert": "|", "rvert": "|", "vert": "|",
    "lVert": "‖", "rVert": "‖", "Vert": "‖", "neg": "¬", "lnot": "¬", "wedge": "∧", "land": "∧", "vee": "∨",
    "lor": "∨", "colon": ":", "cdotp": "·", "gets": "←", "leqslant": "≤", "geqslant": "≥", "nleq": "≰",
    "ngeq": "≱", "nless": "≮", "ngtr": "≯", "ll": "≪", "gg": "≫", "nmid": "∤", "nparallel": "∦", "top": "⊤",
    "bot": "⊥", "models": "⊨", "vdash": "⊢", "Uparrow": "⇑", "Downarrow": "⇓", "updownarrow": "↕",
    "nearrow": "↗", "searrow": "↘", "nwarrow": "↖", "swarrow": "↙", "hookrightarrow": "↪",
    "hookleftarrow": "↩", "circledcirc": "⊚", "checkmark": "✓", "dagger": "†", "ddagger": "‡",
    "varpi": "ϖ", "varsigma": "ς", "digamma": "ϝ", "complement": "∁", "surd": "√", "backslash": "\\",
    "lessdot": "⋖", "gtrdot": "⋗", "therefore": "∴", "because": "∵",
    # text-mode symbols PW AI writes inside \text{…} (run 141, 15 Dec 2026: "\text{\textpi} R^2 H")
    "textpi": "π", "textsum": "∑", "textsurd": "√", "textdegree": "°", "texttimes": "×", "textdiv": "÷",
    "textpm": "±", "textmu": "μ", "textminus": "−",
}
_TEXT_SYMBOL = re.compile(r"\\(" + "|".join(sorted((k for k in KIT_SYMBOLS if k.startswith("text")), key=len,
                                                    reverse=True)) + r")(?![A-Za-z])")
_KIT_NOT = {"=": "≠", "equiv": "≢", "in": "∉", "subset": "⊄", "supset": "⊅", "sim": "≁", "cong": "≇",
            "parallel": "∦", "mid": "∤", "<": "≮", ">": "≯", "leq": "≰", "geq": "≱", "exists": "∄"}
_COMMAND = re.compile(r"\\([A-Za-z]+)(?![A-Za-z])")
_NOT = re.compile(r"\\not\s*(?:\\([A-Za-z]+)(?![A-Za-z])|([=<>]))")
# \mathbb{R} … as the double-struck letter (the kit wrote "mathbbR": the user, 14 Dec 2026).
_MATHBB = re.compile(r"\\mathbb\s*(?:\{\s*([A-Za-z0-9])\s*\}|([A-Za-z0-9]))")
_DOUBLE_STRUCK = {"C": "ℂ", "H": "ℍ", "N": "ℕ", "P": "ℙ", "Q": "ℚ", "R": "ℝ", "Z": "ℤ"}


def double_struck(letter: str) -> str:
    if letter in _DOUBLE_STRUCK:
        return _DOUBLE_STRUCK[letter]
    if letter.isdigit():
        return chr(0x1D7D8 + int(letter))
    base = 0x1D538 if letter.isupper() else 0x1D552
    return chr(base + ord(letter.upper()) - ord("A"))


def kit_symbols(latex: str) -> str:
    """LaTeX with the symbols equation_kit would write as words turned into the symbols."""
    def negated(match: re.Match) -> str:
        found = _KIT_NOT.get(match.group(1) or match.group(2))
        return found if found else match.group(0)

    latex = _NOT.sub(negated, str(latex or ""))
    latex = _MATHBB.sub(lambda m: double_struck(m.group(1) or m.group(2)), latex)
    return _COMMAND.sub(lambda m: KIT_SYMBOLS.get(m.group(1), m.group(0)), latex)


# Words inside maths. equation_kit writes \text{Mean} as four slanted letters (M·e·a·n) and keeps
# every space as a space, which Word's own spacing around = and + then doubles. Each word becomes
# one private-use character for the kit, and is put back afterwards as an upright word.
_TEXT_WRAP = re.compile(r"\\(text|textrm|textnormal|textup|textbf|textit|textsf|mathrm|mathbf|mathsf|mathup|"
                        r"operatorname|mbox)\s*\{")
_BOLD_WRAPS = {"textbf", "mathbf"}
_DEGREE = re.compile(r"\^\s*(?:\{\s*\\circ\s*\}|\\circ(?![A-Za-z]))|\\degree(?![A-Za-z])")
# A root typed as "√" inside an equation: Google prints that whole equation large on a line of its own (row 38,
# 15 Dec 2026: x = 50/√3 m); written as \sqrt it stays in the line. The root's own number, letter or group.
_ROOT_SIGN = re.compile(r"√\s*(?:\{((?:[^{}]|\{[^{}]*\})*)\}|\(([^()]*)\)|(\d+(?:\.\d+)?)|(\\[A-Za-z]+)|([A-Za-z]))")
_WORD = re.compile(r"(?<![\\A-Za-z])(?:[A-Z][a-z]{2,}|HCF|LCM|LHS|RHS|CSA|TSA)(?![A-Za-z])")
_UNIT = re.compile(r"(?<=[\d}])\s*(cm|mm|km|kg|mg|mL|ml|min|hrs|hr|sec)(?![A-Za-z])")
_PIECE = re.compile(r"\\[A-Za-z]+|\\.|\s+|.", re.S)
_PLACE = 0xE000


def _plain_words(inner: str) -> str:
    """The text of a \\text{…} group as it reads."""
    inner = kit_symbols(inner)
    inner = re.sub(r"\\([,;: ]|quad|qquad)", " ", inner).replace("~", " ")
    inner = re.sub(r"\\([%&_$#{}])", r"\1", inner)
    inner = re.sub(r"\\([A-Za-z]+)", r"\1", inner)
    return inner.replace("{", "").replace("}", "").replace("$", "")


def prepare_latex(latex: str) -> tuple[str, list[tuple[str, bool]]]:
    """(LaTeX for equation_kit, the words it holds): each word is one private-use character in the
    LaTeX, and the list says its text and whether it is bold. ^\\circ becomes °, a ~ a space, and the
    spaces LaTeX ignores in maths are dropped (one stays where a command name needs its end)."""
    words: list[tuple[str, bool]] = []

    def hold(text: str, bold: bool = False) -> str:
        words.append((text, bold))
        return chr(_PLACE + len(words) - 1)

    text, pieces, pos = str(latex or ""), [], 0
    while True:
        found = _TEXT_WRAP.search(text, pos)
        if not found:
            pieces.append(text[pos:])
            break
        pieces.append(text[pos:found.start()])
        depth, end = 1, found.end()
        while end < len(text) and depth:
            if text[end] == "\\":
                end += 2
                continue
            depth += {"{": 1, "}": -1}.get(text[end], 0)
            end += 1
        inner = _plain_words(text[found.end():end - 1] if depth == 0 else text[found.end():])
        if inner:
            pieces.append(hold(inner, found.group(1) in _BOLD_WRAPS))
        pos = min(end, len(text))
    text = _DEGREE.sub("°", "".join(pieces))
    text = _ROOT_SIGN.sub(lambda m: r"\sqrt{" + next(g for g in m.groups() if g is not None) + "}", text)
    text = _UNIT.sub(lambda m: hold(" " + m.group(1)), text)
    text = _WORD.sub(lambda m: hold(m.group(0)), text)
    text = kit_symbols(text).replace("~", " ")
    out = []
    tokens = _PIECE.findall(text)
    for index, token in enumerate(tokens):
        if token.isspace():
            before = tokens[index - 1] if index else ""
            after = tokens[index + 1] if index + 1 < len(tokens) else ""
            if re.fullmatch(r"\\[A-Za-z]+", before) and after[:1].isascii() and after[:1].isalpha():
                out.append(" ")
            continue
        out.append(token)
    return "".join(out), words


def _sty(run, value: str) -> None:
    """The maths style of an ``m:r``: p (upright), b (bold), i, bi (bold italic)."""
    old = run.find(qn("m:rPr"))
    if old is not None:
        run.remove(old)
    properties = OxmlElement("m:rPr")
    properties.append(OxmlElement("m:sty", attrs={qn("m:val"): value}))
    run.insert(0, properties)
    if value in ("b", "bi"):
        text_properties = run.find(qn("w:rPr"))
        if text_properties is not None and text_properties.find(qn("w:b")) is None:
            text_properties.insert(1 if text_properties.find(qn("w:rFonts")) is not None else 0,
                                   OxmlElement("w:b"))


def finish_math(omath, words: list[tuple[str, bool]], *, bold: bool = False) -> None:
    """Put the held words back as upright words, make function names upright (equation_kit marks
    them not italic, which Word ignores in maths) and the whole formula bold on a bold line."""
    end = _PLACE + len(words)
    for run in omath.iter(qn("m:r")):
        holder = run.find(qn("m:t"))
        text = holder.text or "" if holder is not None else ""
        held = [ord(c) - _PLACE for c in text if _PLACE <= ord(c) < end]
        upright = run.find(f"{qn('w:rPr')}/{qn('w:i')}")
        if held:
            holder.text = "".join(words[ord(c) - _PLACE][0] if _PLACE <= ord(c) < end else c for c in text)
            _sty(run, "b" if bold or any(words[n][1] for n in held) else "p")
        elif upright is not None and upright.get(qn("w:val")) in ("0", "false"):
            _sty(run, "b" if bold else "p")
        elif bold:
            _sty(run, "bi" if any(c.isalpha() for c in text) else "b")


_COLUMN_JUSTIFY = {"l": "left", "c": "center", "r": "right"}
_ALIGNED_ENVS = {"aligned", "align", "align*", "alignedat", "split", "eqnarray", "eqnarray*"}


def _control(size: float, color: RGBColor):
    """An ``m:ctrlPr``: the size and colour of a delimiter or a matrix in an equation."""
    control = OxmlElement("m:ctrlPr")
    properties = OxmlElement("w:rPr")
    properties.append(OxmlElement("w:rFonts", attrs={qn("w:ascii"): MATH_TEXT_FONT, qn("w:hAnsi"): MATH_TEXT_FONT}))
    properties.append(OxmlElement("w:color", attrs={qn("w:val"): str(color)}))
    properties.append(OxmlElement("w:sz", attrs={qn("w:val"): str(int(round(size * 2)))}))
    control.append(properties)
    return control


def _matrix_omml(kit, block: latex_blocks.Block, size: float, color: RGBColor):
    """A matrix, determinant or cases block as Word draws one: an ``m:m`` grid, inside an ``m:d``
    with the block's delimiters. None when a cell cannot be built."""
    grid = OxmlElement("m:m")
    properties = OxmlElement("m:mPr")
    columns = OxmlElement("m:mcs")
    for index in range(block.columns):
        align = ("r" if index % 2 == 0 else "l") if block.env in _ALIGNED_ENVS else block.align(index)
        column = OxmlElement("m:mc")
        column_properties = OxmlElement("m:mcPr")
        column_properties.append(OxmlElement("m:count", attrs={qn("m:val"): "1"}))
        column_properties.append(OxmlElement("m:mcJc", attrs={qn("m:val"): _COLUMN_JUSTIFY.get(align, "center")}))
        column.append(column_properties)
        columns.append(column)
    properties.append(columns)
    properties.append(_control(size, color))
    grid.append(properties)
    for row in block.rows:
        line = OxmlElement("m:mr")
        for index in range(block.columns):
            cell = OxmlElement("m:e")
            latex = row[index] if index < len(row) else ""
            if latex.strip():
                built = kit.build_omath(latex, size=Pt(size), color=color)
                if built is None:
                    return None
                cell.extend(list(built))
            line.append(cell)
        grid.append(line)
    if not block.opening and not block.closing:
        return grid
    delimited = OxmlElement("m:d")
    delimiter = OxmlElement("m:dPr")
    delimiter.append(OxmlElement("m:begChr", attrs={qn("m:val"): block.opening}))
    delimiter.append(OxmlElement("m:endChr", attrs={qn("m:val"): block.closing}))
    delimiter.append(_control(size, color))
    delimited.append(delimiter)
    holder = OxmlElement("m:e")
    holder.append(grid)
    delimited.append(holder)
    return delimited


_SCRIPT_AFTER = re.compile(r"^\s*([\^_])\s*(\{(?:[^{}]|\{[^{}]*\})*\}|\\[A-Za-z]+|[^\s{}\\])")


def build_omath(latex: str, *, size: float, color: RGBColor):
    """(the ``m:oMath``, the words held out of it) for ``latex``: equation_kit's equation, with each
    matrix, determinant or cases block built as a real Word matrix (the kit flattens them to
    "b−c & c−a \\ …"). The equation is None when the kit cannot build it."""
    kit = _maths()
    prepared, words = prepare_latex(latex)
    if not latex_blocks.has_blocks(prepared):
        return kit.build_omath(prepared, size=Pt(size), color=color), words
    omath = OxmlElement("m:oMath")
    last = None
    for piece in latex_blocks.split(prepared):
        if isinstance(piece, latex_blocks.Block):
            last = _matrix_omml(kit, piece, size, color)
            if last is None:
                return None, words
            omath.append(last)
            continue
        script = _SCRIPT_AFTER.match(piece) if last is not None else None
        if script:                                       # a transpose or inverse: the block's script
            mark = script.group(2)
            built = kit.build_omath(mark[1:-1] if mark.startswith("{") else mark, size=Pt(size), color=color)
            if built is None:
                return None, words
            name = "m:sSup" if script.group(1) == "^" else "m:sSub"
            scripted = OxmlElement(name)
            base = OxmlElement("m:e")
            omath.remove(last)
            base.append(last)
            power = OxmlElement("m:sup" if script.group(1) == "^" else "m:sub")
            power.extend(list(built))
            scripted.extend((base, power))
            omath.append(scripted)
            piece = piece[script.end():]
        last = None
        if piece.strip():
            built = kit.build_omath(piece, size=Pt(size), color=color)
            if built is None:
                return None, words
            omath.extend(list(built))
    return omath, words


MATH_TEXT_FONT = "Cambria Math"
_SIMPLE = r"\d+(?:\.\d+)?|[A-Za-z]"           # one number or one letter: no brackets needed
# Commands matplotlib's mathtext (the formula pictures) does not know, and what it draws instead.
_MATHTEXT = {"implies": r"\;\Longrightarrow\;", "impliedby": r"\;\Longleftarrow\;", "iff": r"\;\Longleftrightarrow\;",
             "cosec": r"\mathrm{cosec}\,", "dfrac": r"\dfrac", "tfrac": r"\frac", "boxed": "", "cancel": "",
             "displaystyle": "", "textstyle": "", "limits": "", "nolimits": ""}


def for_mathtext(latex: str) -> str:
    """LaTeX as the formula pictures can draw it (\\implies is ⟹, \\cosec a word, no box, a typed √ a root)."""
    # \textpi inside \text{…} is read as a tab and "extpi" by the formula pictures (row 41, 15 Dec 2026)
    latex = _TEXT_SYMBOL.sub(lambda m: KIT_SYMBOLS[m.group(1)], str(latex or ""))
    latex = re.sub(r"\\text\s*\{\s*√\s*\}", "√", latex)            # \text{\textsurd}3: a root of 3
    latex = _ROOT_SIGN.sub(lambda m: r"\sqrt{" + next(g for g in m.groups() if g is not None) + "}", latex)
    return _COMMAND.sub(lambda m: _MATHTEXT.get(m.group(1), m.group(0)), latex)


def maths_as_text(latex: str) -> str:
    """LaTeX read as text (the Google copy's maths inside a line): equation_kit's Unicode reading
    with a degree sign, true minus signs, and no brackets round a number or a letter in a
    fraction or root ("49/2", "√3"). ^ and _ that are left are made real scripts by model.runs."""
    latex = str(latex or "")
    if latex_blocks.has_blocks(latex):
        latex = latex_blocks.as_text(latex)
    text = _maths().latex_to_unicode(kit_symbols(_DEGREE.sub("°", latex)))
    text = re.sub(rf"√\(({_SIMPLE})\)", r"√\1", text)
    text = re.sub(rf"(?<![\w)])\(({_SIMPLE})\)/", r"\1/", text)
    text = re.sub(rf"/\(({_SIMPLE})\)", r"/\1", text)
    return re.sub(r"(?<=[\w)\s])-(?=[\w(\s])|^-(?=\w)", model.MINUS, text)


def _float(paragraph, picture: bytes, x: float, top: float, width: float, height: float, *, name: str) -> None:
    """A picture floating over ``paragraph`` (the Google copy): ``x`` from the text's left edge and
    ``top`` from the top of the paragraph's first line, in points. Google measures from the top of
    the space before the paragraph, so that is added (the user, 14 Dec 2026: a formula printed a
    line too high in an answer line with a blank rule before it)."""
    before = paragraph.paragraph_format.space_before
    top += before.pt if before is not None else 0.0
    inline = paragraph.add_run().add_picture(io.BytesIO(picture), width=Pt(width), height=Pt(height))._inline
    rid = inline.xpath(".//a:blip/@r:embed")[0]
    anchor = parse_xml(_FLOAT.format(ns=nsdecls("wp", "a", "pic", "r"), rid=rid, name=name, x=int(Pt(x).emu),
                                     y=int(Pt(top).emu), cx=int(Pt(width).emu), cy=int(Pt(height).emu)))
    inline.getparent().replace(inline, anchor)


TRIM_KEEP = 0.9                  # a trim is used when it leaves at most this share of the picture


def trimmed_picture(path: Path) -> tuple[bytes, int, int] | None:
    """The picture without its empty margins and without a thin frame round its edge (run 29's
    graph sat in the middle third of a framed strip), as PNG with its pixel size; None when
    there is nothing to take away or it cannot be read."""
    try:
        import numpy as np
        from PIL import Image

        with Image.open(path) as opened:
            image = opened.convert("RGBA")
        flat = Image.new("RGB", image.size, "white")
        flat.paste(image, mask=image.getchannel("A"))
        pixels = np.asarray(flat, dtype=np.int16)
        height, width = pixels.shape[:2]
        border = np.concatenate([pixels[0], pixels[-1], pixels[:, 0], pixels[:, -1]])
        colours, counts = np.unique(border, axis=0, return_counts=True)
        background = colours[counts.argmax()]                          # the edge's commonest colour
        ink = np.abs(pixels - background).max(axis=2) > 40
        # A frame: long lines near three or four edges (a screenshot's frame can lose a side; one or
        # two long lines may be a graph's axes, which stay).
        edge = max(3, round(0.1 * min(width, height)))
        rows, columns = ink.sum(axis=1), ink.sum(axis=0)
        sides = ([y for y in range(edge) if rows[y] > 0.8 * width],
                 [y for y in range(height - edge, height) if rows[y] > 0.8 * width],
                 [x for x in range(edge) if columns[x] > 0.8 * height],
                 [x for x in range(width - edge, width) if columns[x] > 0.8 * height])
        if sum(1 for side in sides if side) >= 3:
            for y in sides[0] + sides[1]:
                ink[y, :] = False
            for x in sides[2] + sides[3]:
                ink[:, x] = False
        found_y, found_x = np.nonzero(ink.any(axis=1))[0], np.nonzero(ink.any(axis=0))[0]
        if not len(found_y) or not len(found_x):
            return None
        box = (int(found_x[0]), int(found_y[0]), int(found_x[-1]) + 1, int(found_y[-1]) + 1)
        pad = max(8, round(0.04 * max(box[2] - box[0], box[3] - box[1])))
        box = (max(0, box[0] - pad), max(0, box[1] - pad), min(width, box[2] + pad), min(height, box[3] + pad))
        if (box[2] - box[0]) * (box[3] - box[1]) > TRIM_KEEP * width * height:
            return None
        kept = image.crop(box)
        out = io.BytesIO()
        kept.save(out, "PNG", optimize=True)
        return out.getvalue(), kept.width, kept.height
    except Exception:                    # noqa: BLE001 - the picture is used as it is
        return None


def _tinted(png: bytes, color: RGBColor) -> bytes:
    """A black formula picture (transparent around it) in ``color``."""
    from PIL import Image

    with Image.open(io.BytesIO(png)) as image:
        alpha = image.convert("RGBA").getchannel("A")
    tinted = Image.new("RGBA", alpha.size, (color[0], color[1], color[2], 0))
    tinted.putalpha(alpha)
    out = io.BytesIO()
    tinted.save(out, "PNG", optimize=True)
    return out.getvalue()


@functools.lru_cache(maxsize=4)
def ruled_png(lift_pt: float) -> bytes:
    """The ruled A4 sheet with its lines ``lift_pt`` higher (the margin lines stay full height)."""
    from PIL import Image

    with Image.open(ASSETS / RULED["file"]) as opened:
        sheet = opened.convert("RGB")
    lift = round(lift_pt * sheet.height * 20 / PAGE["height"])
    if lift > 0:
        moved = Image.new("RGB", sheet.size, "white")
        moved.paste(sheet.crop((0, lift, sheet.width, sheet.height)), (0, 0))
        moved.paste(sheet.crop((0, sheet.height - 1, sheet.width, sheet.height)).resize((sheet.width, lift)),
                    (0, sheet.height - lift))
        sheet = moved
    out = io.BytesIO()
    sheet.save(out, "PNG", optimize=True)
    return out.getvalue()


def pw_pictures() -> tuple[bytes, bytes | None]:
    """(corner logo, faded watermark): the PW logo of the NEET-JEE notes, made by the hand-drawn
    engine's own branding code at its watermark strength. Without that engine: the answer copy's
    own logo file, and no watermark."""
    try:
        from ..typeset import render

        corner, faded = render.pw_logos()
    except Exception:                    # noqa: BLE001 - the copy's own logo still prints
        corner = faded = None
    return corner or (ASSETS / LOGO["file"]).read_bytes(), faded


def _tall(latex: str) -> bool:
    """A fraction, root, sum/integral or stacked script: taller than one 22 pt line."""
    return bool(_TALL.search(latex) or _STACKED.search(latex))


# How far maths reaches above and below its baseline in Word, in em (Cambria Math's layout
# constants, rounded up). A line of fixed height cuts off what does not fit: Word sets a line's
# baseline 80 % of the way down, so a two-line (44 pt) line keeps only 8.8 pt below it, and a
# display fraction with a subscript in its denominator reaches 14 pt down (the user, 12 Dec 2026:
# the bottoms of fractions were cut off).
_GLYPH = (0.76, 0.26)               # a letter, digit or bracket
_LARGE = (0.95, 0.45)               # ∫ ∑ ∏
_LARGE_SIGNS = set("∫∬∭∮∑∏")
_SCRIPT_SIZE = 0.71                 # a script's size / the text's
_AXIS = 0.25                        # the fraction bar above the baseline
_FRACTION_LAYOUT = {True: (0.68, 0.69, 0.20), False: (0.40, 0.35, 0.07)}   # display?: numerator up, denominator down, gap
TEXT_EXTENT = (0.952, 0.269)        # Calibri's ascent and descent
MATH_ROOM_PT = 3.0                  # room Word may add round a formula


def _extent(nodes: list, display: bool, scale: float) -> tuple[float, float]:
    ascent = descent = 0.0
    for node in nodes:
        up, down = _node_extent(node, display, scale)
        ascent, descent = max(ascent, up), max(descent, down)
    return ascent, descent


def _node_extent(node, display: bool, scale: float) -> tuple[float, float]:
    """(ascent, descent) in em of one equation_kit node, in display or text style."""
    kind = node[0]
    if kind in ("txt", "fn"):
        text = str(node[1] or "").strip()
        if not text:
            return 0.0, 0.0
        up, down = _LARGE if any(c in _LARGE_SIGNS for c in text) else _GLYPH
        return up * scale, down * scale
    if kind == "grp":
        return _extent(node[1], display, scale)
    if kind == "acc":
        up, down = _node_extent(node[2], display, scale)
        return up + 0.25 * scale, down
    if kind == "rad":
        up, down = _node_extent(node[2], display, scale)
        return up + 0.18 * scale, down + 0.08 * scale
    if kind == "frac":                  # numerator and denominator one style smaller
        inner = scale if display else max(0.5, scale * _SCRIPT_SIZE)
        top_up, top_down = _node_extent(node[1], False, inner)
        low_up, low_down = _node_extent(node[2], False, inner)
        shift_up, shift_down, gap = _FRACTION_LAYOUT[display]
        numerator = max(shift_up * scale, (_AXIS + 0.04 + gap) * scale + top_down)
        denominator = max(shift_down * scale, (gap - _AXIS + 0.04) * scale + low_up)
        return numerator + top_up, denominator + low_down
    if kind in ("sup", "sub", "subsup"):
        base = node[1]
        up, down = _node_extent(base, display, scale)
        small = max(0.5, scale * _SCRIPT_SIZE)
        if kind == "sub" and base[0] == "fn" and base[1] == "lim":       # the approach under "lim"
            low_up, low_down = _node_extent(node[2], False, small)
            return up, down + 0.1 * scale + low_up + low_down
        sup = node[3] if kind == "subsup" else node[2] if kind == "sup" else None
        sub = node[2] if kind in ("sub", "subsup") else None
        if sup is not None:
            sup_up, _ = _node_extent(sup, False, small)
            up = max(up, max(0.36 * scale, up - 0.3 * scale) + sup_up)
        if sub is not None:
            _, sub_down = _node_extent(sub, False, small)
            down = max(down, max(0.25 * scale, down + 0.05 * scale) + sub_down)
        return up, down
    return 0.0, 0.0


def _latex_extent(latex: str, display: bool) -> tuple[float, float]:
    """(above, below) the baseline in em, a matrix or cases block measured row by row."""
    up = down = 0.0
    for piece in latex_blocks.split(latex):
        if isinstance(piece, str):
            if piece.strip():
                reach_up, reach_down = _extent(_maths().parse_latex(piece), display, 1.0)
                up, down = max(up, reach_up), max(down, reach_down)
            continue
        height = 0.0
        for row in piece.rows:
            row_up, row_down = 0.80, 0.36
            for cell in row:
                if cell.strip():
                    cell_up, cell_down = _extent(_maths().parse_latex(cell), False, 1.0)
                    row_up, row_down = max(row_up, cell_up), max(row_down, cell_down)
            height += row_up + row_down
        height += 0.12 * max(0, len(piece.rows) - 1) + 0.2
        up, down = max(up, height / 2 + _AXIS), max(down, height / 2 - _AXIS)
    return up, down


def maths_extent(latex: str, size: float, *, display: bool) -> tuple[float, float]:
    """(above, below) the baseline in points: how far the formula reaches in Word."""
    try:
        up, down = _latex_extent(prepare_latex(latex)[0], display)
    except Exception:                    # noqa: BLE001 - a formula the kit cannot read is text
        return TEXT_EXTENT[0] * size, TEXT_EXTENT[1] * size
    return up * size, down * size


def ruled_lines(height_pt: float) -> int:
    """Whole ruled lines that hold ``height_pt``."""
    return max(1, math.ceil(height_pt / LINE_PT - 1e-6))


FIGURE_WORD = {"hindi": "चित्र", "sanskrit": "चित्र"}       # other copies say "Fig."


def caption_text(caption: str, number: int, language: str = "english") -> str:
    """"Fig. <number>: <caption>" ("चित्र <number>: …" in a Hindi or Sanskrit copy), replacing any
    figure number the caption already has."""
    rest = _FIG_PREFIX.sub("", str(caption or "").strip(), count=1).strip()
    word = FIGURE_WORD.get(str(language or ""), "Fig.")
    return f"{word} {number}: {rest}" if rest else f"{word} {number}"


def picture_size(px_width: int, px_height: int, width_cm) -> tuple[float, float]:
    """(width, height) in cm: 1.4 times the asked width, kept within 6-15 cm, the shape kept, and
    the height at most 12 cm (the width shrinks to fit)."""
    try:
        width = float(width_cm)
    except (TypeError, ValueError):
        width = DEFAULT_WIDTH_CM
    if not width > 0:
        width = DEFAULT_WIDTH_CM
    width = min(max(width * ENLARGE, PICTURE_WIDTH_CM[0]), PICTURE_WIDTH_CM[1])
    ratio = px_height / px_width if px_width and px_height else 1.0
    height = width * ratio
    if height > PICTURE_HEIGHT_CM:
        height, width = PICTURE_HEIGHT_CM, PICTURE_HEIGHT_CM / ratio
    return round(width, 3), round(height, 3)


def _format(paragraph, *, left: int = 0, hanging: int = 0, align=None, keep: bool | None = None,
            lines: int = 1, before: int = 0, tab: int = 0, band: int = LINE, least: bool = False) -> None:
    """The rule every line follows (§1.6): exact whole ruled lines (``band`` twips each), no
    spacing after, widow control off, direct indents. The space before is always whole 22 pt
    lines: Google Docs does not stretch it as it does a line's height. ``least``: at least that
    many lines (Word's tall maths and pictures), so Word never cuts off what does not fit."""
    fmt = paragraph.paragraph_format
    if keep is not None:
        fmt.keep_with_next = keep
    fmt.widow_control = False
    fmt.space_before = Twips(before * LINE)
    fmt.space_after = Twips(0)
    fmt.line_spacing = Twips(lines * band)
    fmt.line_spacing_rule = WD_LINE_SPACING.AT_LEAST if least else WD_LINE_SPACING.EXACTLY
    fmt.left_indent = Twips(left)
    if hanging:
        fmt.first_line_indent = Twips(-hanging)
    if tab:
        fmt.tab_stops.add_tab_stop(Twips(tab))
    if align is not None:
        paragraph.alignment = align


def _text_run(paragraph, text: str, *, bold: bool = False, color: RGBColor = NAVY, size: float = 12,
              script: str = "", underline: bool = False, lang: str = "hi-IN"):
    run = paragraph.add_run(text)
    run.bold = bool(bold)
    run.font.color.rgb = color
    run.font.size = Pt(size)
    run.font.underline = bool(underline)
    if script == "sub":
        run.font.subscript = True
    elif script == "sup":
        run.font.superscript = True
    if DEVANAGARI.search(text):
        _devanagari(run, bold=bold, size=size, lang=lang)
    return run


def _devanagari(run, *, bold: bool, size: float, lang: str) -> None:
    """Hindi / Sanskrit text: a Devanagari font, marked as complex script (Word on a Mac
    substitutes a Devanagari font when Nirmala UI is missing)."""
    rpr = run._r.get_or_add_rPr()
    fonts = rpr.get_or_add_rFonts()
    for key in ("w:ascii", "w:hAnsi", "w:cs"):
        fonts.set(qn(key), DEVANAGARI_FONT)
    if bold:
        rpr.get_or_add_bCs()
    rpr.insert_element_before(OxmlElement("w:szCs", attrs={qn("w:val"): str(int(round(size * 2)))}), *_SZCS_BEFORE)
    rpr.get_or_add_cs()
    rpr.insert_element_before(OxmlElement("w:lang", attrs={qn("w:bidi"): lang}),
                              "w:eastAsianLayout", "w:specVanish", "w:oMath")


def _tidy_math(omath) -> None:
    """equation_kit writes sz before color inside maths runs; Word's order is color, sz."""
    for rpr in omath.iter(qn("w:rPr")):
        color, size = rpr.find(qn("w:color")), rpr.find(qn("w:sz"))
        if color is not None and size is not None and list(rpr).index(size) < list(rpr).index(color):
            size.addprevious(color)


def _display_limits(omath) -> None:
    """Move the approach expression under the upright limit operator in display equations."""
    for script in list(omath.iter(qn("m:sSub"))):
        base = script.find(qn("m:e"))
        lower = script.find(qn("m:sub"))
        if base is None or lower is None or len(base) != 1:
            continue
        name = base.find(f"{qn('m:r')}/{qn('m:t')}")
        if name is not None and name.text == "lim":
            limit = OxmlElement("m:limLow")
            lower.tag = qn("m:lim")
            limit.extend((base, lower))
            script.getparent().replace(script, limit)


def _float_picture(run, spec: dict, picture: bytes | None = None) -> None:
    """Add a header picture inline, then swap it for the reference's ``wp:anchor``."""
    source = io.BytesIO(picture) if picture is not None else str(ASSETS / spec["file"])
    inline = run.add_picture(source, width=Emu(spec["cx"]), height=Emu(spec["cy"]))._inline
    rid = inline.xpath(".//a:blip/@r:embed")[0]
    anchor = parse_xml(_ANCHOR.format(ns=nsdecls("wp", "a", "pic", "r"), rid=rid, **spec))
    inline.getparent().replace(inline, anchor)


def _field_run(paragraph, *, kind: str = "", instruction: str = ""):
    run = paragraph.add_run()
    run.font.size = Pt(10)
    if kind:
        run._r.append(OxmlElement("w:fldChar", attrs={qn("w:fldCharType"): kind}))
    if instruction:
        text = OxmlElement("w:instrText", attrs={qn("xml:space"): "preserve"})
        text.text = instruction
        run._r.append(text)
    return run


def _frame(table, widths: list[int], indent: int) -> None:
    """Fixed column widths inside the text width from ``indent``, thin navy borders, cell
    margins 0 top and bottom so cell lines stay 22 pt apart. The compatibility mode of the
    template (Word 2010) puts the border one cell margin left of tblInd, so it is added."""
    sides = "".join(f'<w:{side} w:val="single" w:sz="{BORDER}" w:space="0" w:color="{model.NAVY_HEX}"/>'
                    for side in ("top", "left", "bottom", "right", "insideH", "insideV"))
    margins = "".join(f'<w:{side} w:w="{value}" w:type="dxa"/>'
                      for side, value in (("top", 0), ("left", CELL_MARGIN), ("bottom", 0), ("right", CELL_MARGIN)))
    properties = parse_xml(
        f'<w:tblPr {nsdecls("w")}><w:tblW w:w="{sum(widths)}" w:type="dxa"/>'
        f'<w:tblInd w:w="{indent + CELL_MARGIN}" w:type="dxa"/><w:tblBorders>{sides}</w:tblBorders>'
        f'<w:tblLayout w:type="fixed"/><w:tblCellMar>{margins}</w:tblCellMar></w:tblPr>')
    tbl = table._tbl
    tbl.replace(tbl.tblPr, properties)
    for column, width in zip(tbl.tblGrid.gridCol_lst, widths):
        column.w = Twips(width)
    for row in table.rows:
        for cell, width in zip(row.cells, widths):
            cell.width = Twips(width)


def _row_flags(row, *, header: bool = False) -> None:
    """A row never splits across pages; a header row repeats on each page."""
    properties = row._tr.get_or_add_trPr()
    properties.append(OxmlElement("w:cantSplit"))
    if header:
        properties.append(OxmlElement("w:tblHeader"))


def column_widths(rows: list[list[str]], total: int, *, header: bool = False) -> list[int]:
    """Widths that follow how long each column's text is (within limits), summing to total, each
    column at least as wide as its longest word (the user, 14 Dec 2026: "Total" broke as "Tota/l").
    ``header``: the first row prints bold."""
    columns = len(rows[0])
    weights = [min(max(max(len(model.plain(row[c])) for row in rows), 6), 40) for c in range(columns)]
    least = []
    for c in range(columns):
        widest = max((text_width.width(word, TABLE_SIZE, bold=header and r == 0)
                      for r, row in enumerate(rows) for word in model.plain(row[c]).split()), default=0.0)
        least.append(math.ceil(widest * 20) + 2 * CELL_MARGIN + WORD_ROOM)
    if sum(least) >= total:                  # cannot all fit: shared as their words need
        shares = [float(value) for value in least]
    else:
        shares, fixed = [total * weight / sum(weights) for weight in weights], set()
        while True:
            short = {c for c in range(columns) if c not in fixed and shares[c] < least[c]}
            free = sum(weights[c] for c in range(columns) if c not in fixed | short)
            if not short or not free:
                break
            fixed |= short
            rest = total - sum(least[c] for c in fixed)
            shares = [least[c] if c in fixed else rest * weights[c] / free for c in range(columns)]
    widths = [int(total * share / sum(shares)) for share in shares]
    widths[-1] = total - sum(widths[:-1])
    return widths


def _wrapped(runs: list[model.Run], width: int, size: float) -> int:
    """About how many lines the text takes in ``width`` twips (for the page estimate)."""
    chars = sum(max(1, len(r.text) // 2) if r.math else len(r.text) for r in runs)
    per_line = max(8, int(width / 20 / (size * 0.5)))
    return max(1, math.ceil(chars / per_line))


def _renumber_pictures(doc) -> None:
    """Picture ids are unique across the file: the body counts from 1, skipping the header's."""
    reserved, ident = {RULED["id"], LOGO["id"], WATERMARK["id"]}, 0
    for properties in doc.element.body.iter(qn("wp:docPr")):
        ident += 1
        while ident in reserved:
            ident += 1
        properties.set("id", str(ident))


def _metadata(doc, copy: dict) -> None:
    props = doc.core_properties
    now = datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)
    props.title = model.plain(copy["title"]).strip()[:255]
    props.subject = model.plain(copy["header"]).strip()[:255]
    props.author = props.last_modified_by = "PW"
    props.comments = ""
    props.created = props.modified = now
    props.revision = 1


def _drop_thumbnail(doc) -> None:
    """python-docx's template carries a blank thumbnail; without its relationship the part
    is not written."""
    rels = doc.part.package.rels
    for rid in [rid for rid, rel in rels.items() if rel.reltype == RT.THUMBNAIL]:
        del rels[rid]


# --------------------------------------------------------------------------- the writer
class _Writer:
    def __init__(self, copy: dict, figures: dict):
        self.copy = copy
        self.figures = figures
        self.doc = Document()
        self.lines = 0               # ruled lines used, for the page estimate
        self.figure_number = 0
        self.placed = self.boxes = self.tables = 0
        self.after_table = False
        self.printer = "word"
        self.inline_formulas = 0         # formulas laid inside lines of text (the Google copy)
        self.gap = 0                     # ruled lines the next paragraph leaves blank before it
        self.below = (-1, 0.0)           # (line after a whole-line formula, how far it reaches into it)
        self.hindi = copy.get("language") == "hindi"
        self.lang = "sa-IN" if copy.get("language") == "sanskrit" else "hi-IN"
        self.kinds = {"subhead": self.subhead, "bullet": self.bullet, "step": self.step, "equation": self.equation,
                      "final": self.final, "text": self.text, "table": self.table, "figure": self.figure,
                      "or": self.or_line}

    # ---- page, header, footer
    def page(self) -> None:
        section = self.doc.sections[0]
        section.page_width, section.page_height = Twips(PAGE["width"]), Twips(PAGE["height"])
        section.top_margin, section.bottom_margin = Twips(PAGE["top"]), Twips(PAGE["bottom"])
        section.left_margin, section.right_margin = Twips(PAGE["left"]), Twips(PAGE["right"])
        section.header_distance, section.footer_distance = Twips(PAGE["header"]), Twips(PAGE["footer"])
        section.gutter = Twips(0)
        normal = self.doc.styles["Normal"]
        normal.font.name = "Calibri"
        normal.font.size = Pt(12)
        normal.element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), "Calibri")

    def header(self, logo: bool) -> None:
        """The ruled sheet (its lines lifted for the printer), the faded PW watermark over it and
        under the text, the header line, and the PW logo at the top left."""
        header = self.doc.sections[0].header
        header.is_linked_to_previous = False
        ruled = header.paragraphs[0]                     # the template's paragraph, style Header
        ruled.style = self.doc.styles["Header"]
        lift = RULE_LIFT_PT[self.printer] + (HINDI_HEADLINE_PT if self.hindi else 0)
        _float_picture(ruled.add_run(), RULED, ruled_png(lift))
        corner, faded = pw_pictures() if logo else (None, None)
        if faded:
            _float_picture(ruled.add_run(), self.watermark_spec(faded), faded)
        line = header.add_paragraph()
        line.alignment = CENTER
        self.write(line, model.runs(self.copy["header"], bold=True), color=BLACK, size=10)
        if corner:
            _float_picture(line.add_run(), LOGO, corner)

    @staticmethod
    def watermark_spec(picture: bytes) -> dict:
        """124 mm wide (the shape kept), in the middle of the page."""
        from PIL import Image

        with Image.open(io.BytesIO(picture)) as image:
            ratio = image.height / max(1, image.width)
        cx = int(WATERMARK_MM * EMU_PER_MM)
        cy = int(cx * ratio)
        page_cx, page_cy = RULED["cx"], RULED["cy"]
        return {**WATERMARK, "x": (page_cx - cx) // 2, "y": (page_cy - cy) // 2, "cx": cx, "cy": cy}

    def footer(self) -> None:
        footer = self.doc.sections[0].footer
        footer.is_linked_to_previous = False
        line = footer.paragraphs[0]
        line.style = self.doc.styles["Footer"]
        line.alignment = CENTER
        _text_run(line, "– ", color=BLACK, size=10)
        _field_run(line, kind="begin")
        _field_run(line, instruction=" PAGE ")
        _field_run(line, kind="separate")
        _text_run(line, "1", color=BLACK, size=10)
        _field_run(line, kind="end")
        _text_run(line, " –", color=BLACK, size=10)

    # ---- body
    def body(self) -> None:
        copy = self.copy
        for text, size, bold, color in ((copy.get("title"), 15, True, BLACK), (copy.get("subtitle"), 12, False, NAVY),
                                        (copy.get("meta"), 12, False, NAVY)):
            if str(text or "").strip():
                self.line([(model.runs(str(text).strip(), bold=bold), color, size)], align=CENTER)
        self.blank()
        self.blank()
        previous = "title"
        for section in copy["sections"]:
            heading = str(section.get("heading") or "").strip()
            if heading:
                self.line([(model.runs(heading, bold=True), BLACK, 14)], align=CENTER, keep=True, underline=True,
                          before=GAP_LINES if previous == "question" else 0)
                previous = "heading"
            for question in section.get("questions") or []:
                self.question(question, before=GAP_LINES if previous == "question" else 0)
                previous = "question"

    def question(self, question: dict, *, before: int) -> None:
        number = question_number(question["number"]) or str(question["number"]).strip()
        if self.hindi:
            number = re.sub(r"(?<=\d)\s+(?=\()", "", number)
        head = number if self.hindi else f"Q.{number}"
        self.line([(model.runs(head, bold=True), BLACK, 13)], align=CENTER, keep=True, before=before)
        start = self.lines
        self.answer(question.get("ans") or [])
        # An answer of two lines or more has a blank rule after it (the user, 14 Dec 2026: the
        # working ran straight on from a long answer).
        gap = self.lines - start >= 2
        previous_part = ""
        for block in question.get("blocks") or []:
            kind = block["type"]
            if gap and kind not in ("or", "table"):          # a table's border sets it apart
                self.gap = GAP_LINES                 # the block's first line takes it as space before
                self.lines += GAP_LINES
            gap = False
            if kind == "or":
                previous_part = ""
            if kind == "subhead":
                part = _PART.match(str(block.get("text") or ""))
                if part:
                    label = part[1].casefold()
                    self.subhead(block, before=GAP_LINES if previous_part and previous_part != label else 0)
                    previous_part = label
                    self.gap = 0
                    continue
            self.kinds[kind](block)
            self.gap = 0

    def answer(self, ans: list) -> None:
        """Bold navy answers, with a blank rule between separately labelled sub-parts."""
        lines = [str(a).strip() for a in ans if str(a).strip()]
        if self.hindi:
            lines = [text for line in lines if (text := _HINDI_ANSWER_PREFIX.sub(r"\1", line).strip())]
        previous_part = ""
        for index, text in enumerate(lines):
            keep = index == len(lines) - 1
            runs = model.runs(text, bold=True, plain_math=True)
            part = _PART.match(text)
            label = part[1].casefold() if part else split_choice(text)[0]
            before = GAP_LINES if previous_part and label and previous_part != label else 0
            previous_part = label
            if index == 0 and not self.hindi:
                left, hanging = INDENT["ans"]
                self.line([([model.Run("Ans.\t", True)], BLACK, 12), (runs, NAVY, 12)],
                          left=left, hanging=hanging, tab=left, keep=keep)
            else:
                left = 0 if self.hindi else INDENT["ans_more"][0]
                self.line([(runs, NAVY, 12)], left=left, keep=keep, before=before)

    # ---- blocks
    def subhead(self, block: dict, *, before: int = 0) -> None:
        self.line([(model.runs(str(block.get("text") or "").strip(), bold=True), NAVY, 12)],
                  left=INDENT["subhead"][0], before=before, keep=True)

    def bullet(self, block: dict) -> None:
        left, hanging = INDENT["bullet"]
        self.line([([model.Run("•\t")], NAVY, 12), *self.label_and_text(block)], left=left, hanging=hanging, tab=left)

    def step(self, block: dict) -> None:
        marker = str(block.get("marker") or "").strip()
        left, hanging = INDENT["step"]
        if not marker:
            self.line(self.label_and_text(block), left=left)
            return
        self.line([([model.Run(marker + "\t")], NAVY, 12), *self.label_and_text(block)],
                  left=left, hanging=hanging, tab=left)

    @staticmethod
    def label_and_text(block: dict) -> list:
        """The bold label (its colon and the space after it inside the bold run), then the
        regular body."""
        label, text = str(block.get("label") or "").strip(), str(block.get("text") or "").strip()
        pieces = []
        if label:
            pieces.append((model.runs(label + (" " if text else ""), bold=True), NAVY, 12))
        if text:
            pieces.append((model.runs(text), NAVY, 12))
        return pieces

    def equation(self, block: dict) -> None:
        runs = model.runs(str(block.get("text") or "").strip(), plain_math=True)
        if len(runs) > 1 and any(run.math for run in runs) and all(
                run.math or (not run.script and _EQUATION_SYNTAX.fullmatch(run.text)) for run in runs):
            runs = [model.Run(" ".join(run.text for run in runs), math="block")]
        self.line([(runs, NAVY, 12)], align=CENTER)

    def final(self, block: dict) -> None:
        self.line([(model.runs(str(block.get("text") or "").strip(), bold=True, plain_math=True), NAVY, 12)],
                  left=INDENT["final"][0])

    def text(self, block: dict) -> None:
        self.line([(model.runs(str(block.get("text") or "").strip()), NAVY, 12)], left=INDENT["text"][0],
                  align=JUSTIFY)

    def or_line(self, block: dict) -> None:
        """"— OR —" between two ways: kept with the way after it (never alone at a page's end)."""
        self.line([([model.Run("— OR —", True)], BLACK, 12)], align=CENTER, keep=True)

    def table(self, block: dict) -> None:
        rows = [["" if cell is None else str(cell) for cell in row] for row in block.get("rows") or []]
        columns = max(len(row) for row in rows)
        rows = [row + [""] * (columns - len(row)) for row in rows]
        indent = INDENT["table"][0]
        widths = column_widths(rows, TEXT_WIDTH - indent, header=bool(block.get("header")))
        table = self.new_table(len(rows), widths, indent)
        header = bool(block.get("header"))
        for number, (row, cells) in enumerate(zip(table.rows, rows)):
            bold = header and number == 0
            _row_flags(row, header=bold)
            tallest = 1
            for cell, text, width in zip(row.cells, cells, widths):
                used = 0
                for index, piece in enumerate(text.split("\n")):
                    paragraph = cell.paragraphs[0] if index == 0 else cell.add_paragraph()
                    used += self.cell_line(paragraph, [(model.runs(piece.strip(), bold=bold), NAVY, TABLE_SIZE)],
                                           width - 2 * CELL_MARGIN)
                tallest = max(tallest, used)
            self.lines += tallest
        if self.printer == "google":                     # its border lines: the table's top one too
            for number, row in enumerate(table.rows):
                for cell in row.cells:
                    spacing = cell.paragraphs[0].paragraph_format
                    spacing.line_spacing = Twips(spacing.line_spacing.twips - GOOGLE_BORDER * (2 if number == 0 else 1))
        self.tables += 1

    def figure(self, block: dict) -> None:
        """The picture (or a labelled box when there is none), then its numbered caption."""
        figure = self.copy["figures"].get(block.get("id")) or {}
        result = self.figures.get(block.get("id"))
        self.figure_number += 1
        if not self.picture(result if isinstance(result, dict) else {}):
            self.box(figure)
        caption = caption_text(figure.get("caption"), self.figure_number, self.copy.get("language", "english"))
        self.line([(model.runs(caption, bold=True), NAVY, 11)], align=CENTER)

    def picture(self, result: dict) -> bool:
        """A centred picture in a slot of whole ruled lines. Word: at least ceil((height + room) /
        22 pt) lines: in a line of fixed height Word sets the picture on a baseline 80 % of the way
        down and cuts off its top (the user, 12 Dec 2026: a circuit's top label was cut). The Google
        copy: ceil(height / 22 pt) + 1 lines, the picture floating in their middle.
        False when there is no usable picture file."""
        path = Path(str(result.get("path"))) if result.get("path") else None
        if result.get("source") == "box" or path is None or not path.is_file():
            return False
        try:
            image = DocxImage.from_file(str(path))
        except Exception:                # not a picture Word can show: the box takes its place
            return False
        trimmed = trimmed_picture(path) if result.get("source") == "ai" else None
        picture, px_width, px_height = trimmed or (path.read_bytes(), image.px_width, image.px_height)
        width, height = picture_size(px_width, px_height, result.get("width_cm"))
        if self.printer == "google":
            slot, least = math.ceil(Cm(height).pt / LINE_PT) + 1, False
        else:
            slot, least = ruled_lines(Cm(height).pt + TEXT_EXTENT[1] * 12 + PICTURE_ROOM_PT), True
        paragraph = self.paragraph(align=CENTER, keep=True, lines=slot, least=least)
        if self.printer == "google":                     # over its empty lines, in their middle
            x = (TEXT_WIDTH / 20 - Cm(width).pt) / 2
            top = slot * LINE_PT / 2 - RULE_LIFT_PT["google"] - Cm(height).pt / 2
            _float(paragraph, picture, x, top, Cm(width).pt, Cm(height).pt, name="diagram")
        else:
            paragraph.add_run().add_picture(io.BytesIO(picture), width=Cm(width), height=Cm(height))
        self.lines += slot
        self.placed += 1
        return True

    def box(self, figure: dict) -> None:
        """Where a picture is missing: a navy-bordered box in the text width, at least five
        ruled lines tall, saying what to draw and its labels."""
        description = str(figure.get("description") or "").strip() or "the diagram for this answer"
        labels = [str(label).strip() for label in figure.get("labels") or [] if str(label).strip()]
        texts = [("Diagram to add:", description)] + ([("Labels:", ", ".join(labels))] if labels else [])
        table = self.new_table(1, [TEXT_WIDTH], 0)
        row = table.rows[0]
        borders = 2 * GOOGLE_BORDER if self.printer == "google" else 0
        row.height, row.height_rule = Twips(BOX_LINES * BAND[self.printer] - borders), WD_ROW_HEIGHT_RULE.AT_LEAST
        _row_flags(row)
        cell, used = row.cells[0], 0
        for index, (label, text) in enumerate(texts):
            if not text.endswith((".", "!", "?", "।")):
                text += "."
            paragraph = cell.paragraphs[0] if index == 0 else cell.add_paragraph()
            used += self.cell_line(paragraph, [(model.runs(label + " ", bold=True), NAVY, 11),
                                               (model.runs(text), NAVY, 11)], TEXT_WIDTH - 2 * CELL_MARGIN, keep=True)
        self.lines += max(BOX_LINES, used)
        self.boxes += 1

    # ---- lines and runs
    def paragraph(self, **layout):
        """A new body paragraph on the rules."""
        paragraph = self.doc.add_paragraph()
        if self.gap:
            layout["before"] = max(layout.get("before") or 0, self.gap)
            self.gap = 0
        _format(paragraph, band=BAND[self.printer], **layout)
        self.after_table = False
        return paragraph

    def height(self, runs: list[model.Run], display: bool, size: float) -> tuple[int, bool]:
        """(ruled lines, at least?) for a line of these runs. Word: enough whole lines for its
        tallest maths (at least two for a fraction, root or stacked script), set "at least" so Word
        never cuts the maths off. The Google copy: two for a tall whole-line formula, else one (its
        maths inside a line is text; line() sizes a formula picture itself)."""
        maths = [run for run in runs if run.math]
        tall = any(_tall(run.text) for run in maths)
        if self.printer == "google":
            return (2 if display and tall else 1), False
        if not maths:
            return 1, False
        up, down = TEXT_EXTENT[0] * size, TEXT_EXTENT[1] * size
        for run in maths:
            reach_up, reach_down = maths_extent(run.text, size, display=display)
            up, down = max(up, reach_up), max(down, reach_down)
        lines = max(ruled_lines(up + down + MATH_ROOM_PT), 2 if tall else 1)
        return lines, lines > 1

    def blank(self) -> None:
        self.paragraph()
        self.lines += 1

    def lines_above(self, before: int) -> int:
        """The space above a line whose formulas float as pictures, written as empty ruled lines; returns 0,
        the space left to set. At the top of a page Google drops a paragraph's space above for its text but
        not for its pictures, so they printed a line below their text (row 35, 15 Dec 2026: an "OR:" answer
        line at the top of page 7)."""
        spare = int(before or 0) + int(self.gap or 0)
        self.gap = 0
        for _ in range(spare):
            self.paragraph(keep=True)                      # kept with the line it is above
            self.lines += 1
        return 0

    def line(self, pieces: list, *, left: int = 0, hanging: int = 0, align=None, keep: bool | None = None,
             before: int = 0, tab: int = 0, underline: bool = False):
        """One body line from pieces of (runs, colour, size): two ruled lines high when it
        holds tall maths. A line that is one formula is a display equation (full-size
        fractions), centred or at the line's left as the line is. In the copy Google prints, a
        line with a fraction, root or vector inside its text is laid out by google_line."""
        every = [run for runs, _, _ in pieces for run in runs]
        display = ("center" if align == CENTER else "left") if len(every) == 1 and every[0].math else ""
        if self.printer == "google" and not display:
            if any(DEVANAGARI.search(run.text) for run in every if not run.math):
                if any(run.math and self.picture_maths(run) for run in every):
                    self.print_mixed_line(pieces, left=left, hanging=hanging, align=align, keep=keep,
                                          before=before, tab=tab, underline=underline)
                    return
            elif any(self.picture_maths(run) for run in every):
                self.google_line(pieces, left=left, hanging=hanging, align=align, keep=keep, before=before,
                                 tab=tab, underline=underline)
                return
        size = max((size for runs, _, size in pieces if runs), default=12)
        if display and self.printer == "google":
            before = self.lines_above(before)
            _, color, _ = next(piece for piece in pieces if piece[0])
            if self.google_display(every[0], color=color, size=size, left=left, hanging=hanging, align=align,
                                   keep=keep, before=before, tab=tab):
                return None
        lines, least = self.height(every, bool(display), size)
        paragraph = self.paragraph(left=left, hanging=hanging, align=align, keep=keep, lines=lines, before=before,
                                   tab=tab, least=least)
        for runs, color, size in pieces:
            self.write(paragraph, runs, color=color, size=size, underline=underline, display=display)
        self.lines += before + lines * _wrapped(every, TEXT_WIDTH - left, size)
        return paragraph

    def print_mixed_line(self, pieces: list, *, left: int, hanging: int, align, keep: bool | None,
                         before: int, tab: int, underline: bool) -> None:
        """A Hindi or Sanskrit line with tall maths, in the copy Google prints: each tall formula on
        a display line of its own, its full stop or comma with it (Devanagari widths are not measured,
        so the line cannot be laid out by google_line)."""
        groups, text = [], []
        for runs, color, size in pieces:
            for run in runs:
                piece = ([run], color, size)
                if run.math and self.picture_maths(run):
                    if text:
                        groups.append(text)
                        text = []
                    groups.append([piece])
                    continue
                if groups and not text and len(groups[-1]) == 1 and groups[-1][0][0][0].math and not run.math:
                    mark = _PUNCTUATION_AFTER.match(run.text)
                    if mark:                                 # "." after a formula prints with it
                        formula = groups[-1][0][0][0]
                        groups[-1] = [([model.Run(formula.text + r"\," + mark[0], formula.bold, "", formula.math)],
                                       groups[-1][0][1], groups[-1][0][2])]
                        run = model.Run(run.text[mark.end():].lstrip(), run.bold, run.script)
                        piece = ([run], color, size)
                if run.text.strip() or text:
                    text.append(piece)
        if text:
            groups.append(text)
        for i, group in enumerate(groups):
            self.line(group, left=left, hanging=hanging if i == 0 else 0, align=align,
                      keep=keep if i == len(groups) - 1 else None, before=before if i == 0 else 0,
                      tab=tab if i == 0 else 0, underline=underline)

    # ---- the Google copy: formulas inside a line of text
    @staticmethod
    def picture_maths(run: model.Run) -> bool:
        """Maths the copy Google prints as a picture: a fraction, root, matrix … (taller than a line
        of text), or a letter with an accent Google cannot draw over it (a⃗, k̂, x̄: Google draws the
        mark beside the letter, over the space after it)."""
        if run.math:
            return _tall(run.text) or bool(_LOOSE_MARK.search(unicodedata.normalize("NFC", maths_as_text(run.text))))
        return bool(_LOOSE_MARK.search(unicodedata.normalize("NFC", run.text)))

    def google_atoms(self, pieces: list, room: float) -> list[_Atom]:
        """The line as text pieces, spaces, the marker's tab, inline formulas and display formulas."""
        atoms: list[_Atom] = []

        def add_text(text: str, bold: bool, script: str, color, size):
            if not script and _SCRIPT_LETTER.search(text):         # "Cₚ", "aₙ": letters Google's fonts lack
                for piece in _SCRIPT_LETTERS.split(text):
                    if piece and ord(piece[0]) in _SUB_LETTER:
                        add_text(piece.translate(_SUB_LETTER), bold, "sub", color, size)
                    elif piece and ord(piece[0]) in _SUP_LETTER:
                        add_text(piece.translate(_SUP_LETTER), bold, "sup", color, size)
                    elif piece:
                        add_text(piece, bold, script, color, size)
                return
            for part in re.split(r"(\t| +)", text):
                if not part:
                    continue
                if part == "\t":
                    atoms.append(_Atom("tab", "\t", bold, "", color, size))
                    continue
                if atoms and atoms[-1].kind == "display" and part.strip():
                    mark = _PUNCTUATION_AFTER.match(part)
                    if mark:                                 # "." after a formula prints with it
                        atoms[-1].suffix += mark[0]
                        part = part[mark.end():]
                        if not part:
                            continue
                if atoms and atoms[-1].kind == "display" and not part.strip():
                    continue
                kind = "space" if not part.strip() else "text"
                atoms.append(_Atom(kind, part, bold, script, color, size,
                                   width=text_width.width(part, size, bold=bold, script=script)))

        def add_formula(latex: str, bold: bool, color, size):
            made = self.formula_picture(model.Run(latex, bold), size, display=False)
            if made is not None:
                base = _inline_base(made)
                if base is None:                             # a little too tall: a size smaller may fit
                    smaller = self.formula_picture(model.Run(latex, bold), size * INLINE_SHRINK, display=False)
                    if smaller is not None and _inline_base(smaller) is not None:
                        made, base = smaller, _inline_base(smaller)
                if base is not None and made.width <= INLINE_WIDE * room:
                    atoms.append(_Atom("box", latex, bold, "", color, size, made=made, width=made.width, base=base))
                    return
            atoms.append(_Atom("display", latex, bold, "", color, size))

        for runs, color, size in pieces:
            for run in runs:
                if run.math:
                    if self.picture_maths(run):
                        add_formula(run.text, run.bold, color, size)
                        continue
                    for piece in model.runs(maths_as_text(run.text), bold=run.bold):
                        add_text(piece.text, piece.bold, piece.script, color, size)
                    continue
                text = unicodedata.normalize("NFC", run.text)
                pos = 0
                for found in _MARKED_LETTER.finditer(text):
                    if len(unicodedata.normalize("NFC", found[0])) == 1:
                        continue                             # a letter with its own accented form (î)
                    add_text(text[pos:found.start()], run.bold, run.script, color, size)
                    latex = found[1]
                    for mark in found[2]:
                        latex = f"{_ACCENTS.get(mark, '')}{{{latex}}}" if mark in _ACCENTS else latex
                    add_formula(latex, run.bold, color, size)
                    pos = found.end()
                add_text(text[pos:], run.bold, run.script, color, size)
        return atoms

    def google_line(self, pieces: list, *, left: int, hanging: int, align, keep: bool | None, before: int,
                    tab: int, underline: bool) -> None:
        """A line of text with formulas in it, laid out for Google Docs (the user, 14 Dec 2026:
        fractions were cut onto lines of their own, leaving lines that held only "." or ","). The
        writer breaks the lines itself from Calibri's widths; each small formula floats at a tab stop
        in its place, and a formula too tall or too wide for a line of text gets a line of its own,
        with the full stop or comma after it."""
        before = self.lines_above(before)
        start = left / 20
        right = TEXT_WIDTH / 20 - LINE_ROOM_PT
        atoms = self.google_atoms(pieces, right - start)
        units: list = []                                     # words (lists of atoms), spaces, tabs, displays
        word: list[_Atom] = []
        for atom in atoms:
            if atom.kind in ("text", "box"):
                word.append(atom)
                continue
            if word:
                units.append(word)
                word = []
            units.append(atom)
        if word:
            units.append(word)
        lines: list = []                                     # [atoms, first?] or a display atom
        current: list[_Atom] = []
        x = (left - hanging) / 20
        space = None
        first = True
        since = 0.0                                          # text since the last tab stop

        def content(atoms_: list[_Atom]) -> bool:
            return any(a.kind != "tab" for a in atoms_)

        def width_of(unit_: list[_Atom], run: float) -> tuple[float, float]:
            """(how wide the word prints with its formulas' stops, text since the last stop after it)."""
            need = 0.0
            for a in unit_:
                if a.kind == "box":
                    need += a.width + TAB_ROOM_PT + AFTER_FORMULA_PT + TAB_SLACK * run
                    run = 0.0
                else:
                    need += a.width
                    run += a.width
            return need, run

        def flush():
            nonlocal current, x, first, space, since
            if current:
                lines.append([current, first])
                first = False
            current, x, space, since = [], start, None, 0.0

        for unit in units:
            if isinstance(unit, _Atom) and unit.kind == "tab":
                current.append(unit)
                x = max(x, (tab or left) / 20)
                since = 0.0
                continue
            if isinstance(unit, _Atom) and unit.kind == "display":
                if current and current[-1].kind == "tab":    # only the marker ("Ans.", "1.") before it
                    lines.append((unit, current, first))
                else:
                    flush()
                    lines.append(unit)
                current, x, space, first, since = [], start, None, False, 0.0
                continue
            if isinstance(unit, _Atom):                      # a space
                space = unit
                continue
            gap = space.width if (space is not None and content(current)) else 0.0
            need, after = width_of(unit, since + gap)
            if content(current) and x + gap + need > right:
                flush()
                gap = 0.0
                need, after = width_of(unit, 0.0)
            elif gap:
                current.append(space)
            current.extend(unit)
            x += gap + need
            since = after
            space = None
        flush()
        for index, item in enumerate(lines):
            last = index == len(lines) - 1
            if isinstance(item, _Atom) or isinstance(item, tuple):
                atom, lead, lead_first = (item, None, False) if isinstance(item, _Atom) else item
                shown = model.Run(atom.text + (r"\," + atom.suffix if atom.suffix else ""), atom.bold, "", "block")
                done = self.google_display(shown, color=atom.color, size=atom.size, left=left,
                                           hanging=hanging if lead else 0, align=align,
                                           keep=keep if last else None, before=before if index == 0 else 0,
                                           tab=tab if lead else 0, lead=lead)
                if not done:                                 # no picture: the formula as text on its line
                    paragraph = self.paragraph(left=left, hanging=hanging if lead else 0, align=align,
                                               keep=keep if last else None, before=before if index == 0 else 0,
                                               tab=tab if lead else 0)
                    for part in lead or []:
                        self.google_text(paragraph, part.text, bold=part.bold, script=part.script,
                                         color=part.color, size=part.size)
                    self.maths_text(paragraph, shown, color=atom.color, size=atom.size)
                    self.lines += (before if index == 0 else 0) + 1
                continue
            atoms_, is_first = item
            self.google_text_line(atoms_, left=left, hanging=hanging if is_first else 0, align=align,
                                  keep=keep if last else None, before=before if index == 0 else 0,
                                  tab=tab if is_first else 0, underline=underline)

    def google_text_line(self, atoms: list[_Atom], *, left: int, hanging: int, align, keep: bool | None,
                         before: int, tab: int, underline: bool) -> None:
        """One laid-out line: its text runs, a tab to a stop before each formula and one after it, and
        each formula's picture floating at its stop on the text's baseline. A formula that would reach up
        into the whole-line formula just above starts the line one ruled line lower (row 47's Q.6)."""
        tops = [a.base - a.made.ascent for a in atoms if a.kind == "box"]
        if tops and not before and not self.gap and self.below[0] == self.lines and self.below[1] > min(tops) - CLEAR_PT:
            self.paragraph(keep=True)
            self.lines += 1
        paragraph = self.paragraph(left=left, hanging=hanging, keep=keep, before=before, tab=tab)
        stops: list[int] = []
        x = (left - hanging) / 20
        line_start = x
        since = 0.0                                        # text since the last stop
        color, size = atoms[0].color, atoms[0].size
        _text_run(paragraph, "\u200b", color=color, size=size)        # Calibri leads: the line stays on its rule
        if align == CENTER:
            used = sum(a.width + (TAB_ROOM_PT + AFTER_FORMULA_PT if a.kind == "box" else 0) for a in atoms)
            offset = (TEXT_WIDTH / 20 - left / 20 - used) / 2
            if offset > 1:
                stop = math.ceil((x + offset) * 20)
                stops.append(stop)
                _text_run(paragraph, "\t", color=color, size=size)
                x = line_start = stop / 20
        for index, atom in enumerate(atoms):
            if atom.kind == "tab":
                _text_run(paragraph, "\t", bold=atom.bold, color=atom.color, size=atom.size)
                x = max(x, (tab or left) / 20)
                line_start = x
                since = 0.0
                continue
            if atom.kind != "box":
                self.google_text(paragraph, atom.text, bold=atom.bold, script=atom.script, color=atom.color,
                                 size=atom.size, underline=underline)
                x += atom.width
                since += atom.width
                continue
            if x > line_start + 0.01:
                stop = math.ceil((x + TAB_ROOM_PT + TAB_SLACK * since) * 20)
                stops.append(stop)
                _text_run(paragraph, "\t", color=atom.color, size=atom.size)
                x = stop / 20
            made = atom.made
            _float(paragraph, _tinted(made.png, atom.color), x, atom.base - made.ascent, made.width, made.height,
                   name="formula")
            x += made.width + AFTER_FORMULA_PT
            since = 0.0
            if index + 1 < len(atoms):
                stop = math.ceil(x * 20)
                stops.append(stop)
                _text_run(paragraph, "\t", color=atom.color, size=atom.size)
                x = stop / 20
            line_start = -1.0                              # the next formula always tabs to its stop
        for stop in sorted(set(stops)):
            paragraph.paragraph_format.tab_stops.add_tab_stop(Twips(stop))
        self.lines += before + 1
        self.inline_formulas += sum(1 for a in atoms if a.kind == "box")

    def google_text(self, paragraph, text: str, *, bold: bool, script: str, color: RGBColor, size: float,
                    underline: bool = False) -> None:
        """Text in the copy Google prints: Calibri, and Cambria Math for each character Google's Calibri
        does not have (−, Greek, ∴, ≠ …), so nothing falls back to Arial or a Japanese font. A subscript or
        superscript letter neither has ("Cₚ") is set as a small letter."""
        if not script and _SCRIPT_LETTER.search(text):
            for piece in _SCRIPT_LETTERS.split(text):
                small = "sub" if piece and ord(piece[0]) in _SUB_LETTER else \
                    "sup" if piece and ord(piece[0]) in _SUP_LETTER else ""
                if piece:
                    self.google_text(paragraph, piece.translate(_SUB_LETTER if small == "sub" else _SUP_LETTER)
                                     if small else piece, bold=bold, script=small, color=color, size=size,
                                     underline=underline)
            return
        for piece, cambria in text_width.font_runs(text):
            made = _text_run(paragraph, piece, bold=bold, color=color, size=size, script=script, underline=underline,
                             lang=self.lang)
            if cambria and not DEVANAGARI.search(piece):
                fonts = made._r.get_or_add_rPr().get_or_add_rFonts()
                fonts.set(qn("w:ascii"), MATH_TEXT_FONT)
                fonts.set(qn("w:hAnsi"), MATH_TEXT_FONT)

    def google_display(self, run: model.Run, *, color: RGBColor, size: float, left: int, hanging: int, align,
                       keep: bool | None, before: int, tab: int, lead: list[_Atom] | None = None) -> bool:
        """A whole-line formula in the copy Google prints: its picture floating over empty ruled lines,
        its baseline on a rule (the user, 14 Dec 2026: a rule ran through the middle of each formula).
        A formula wider than the line is cut at its = signs onto more lines (Q.7's matrices ran off the
        page). ``lead``: a step's number, printed on the formula's first line. False when no picture
        can be drawn."""
        room = (TEXT_WIDTH - left) / 20
        made = self.formula_picture(run, size)
        if made is None:
            return False
        groups = [made]
        if made.width > room:
            chunks = split_at_relations(run.text)
            if len(chunks) > 1:
                groups, text = [], ""
                for chunk in chunks:
                    trial = self.formula_picture(model.Run(text + chunk, run.bold), size) if text else None
                    if text and trial is not None and trial.width <= room:
                        text += chunk
                        continue
                    if text:
                        groups.append(self.formula_picture(model.Run(text, run.bold), size))
                    text = chunk
                groups.append(self.formula_picture(model.Run(text, run.bold), size))
                if any(group is None for group in groups):
                    groups = [made]
        for index, picture in enumerate(groups):
            indent = left if index == 0 or align == CENTER else left + CONTINUED_INDENT
            room_here = (TEXT_WIDTH - indent) / 20
            scale = min(1.0, room_here / picture.width)
            lines, base = display_slot(picture.height * scale, picture.ascent * scale, picture.depth * scale)
            # a marker ("Ans.", "1.") prints level with the formula: the lines above its baseline's
            # line are left as space before (Google sets a tall line's text on its first line)
            band = max(0, min(lines - 1, round((base - TEXT_BASELINE_PT) / LINE_PT))) if index == 0 and lead else 0
            space = max(before, self.gap) if index == 0 else 0             # a gap the block's first line owes
            self.gap = 0
            paragraph = self.paragraph(left=indent, hanging=hanging if index == 0 else 0, align=align,
                                       keep=keep if index == len(groups) - 1 else None, lines=lines - band,
                                       before=space + band, tab=tab if index == 0 else 0)
            base -= band * LINE_PT
            if index == 0 and lead:
                for atom in lead:
                    if atom.kind == "tab":
                        _text_run(paragraph, "\t", bold=atom.bold, color=atom.color, size=atom.size)
                    else:
                        self.google_text(paragraph, atom.text, bold=atom.bold, script=atom.script,
                                         color=atom.color, size=atom.size)
            self.float_formula(paragraph, picture, color=color, lines=lines, left=indent, center=align == CENTER,
                               base=base)
            self.lines += (before if index == 0 else 0) + lines
            # how far it reaches into the line after it (pt below that line's top), for google_text_line
            self.below = (self.lines, base + picture.depth * scale - (lines - band) * LINE_PT)
        return True

    def cell_line(self, paragraph, pieces: list, width: int, *, keep: bool | None = None) -> int:
        """One line inside a table cell; returns about how many ruled lines it takes."""
        every = [run for runs, _, _ in pieces for run in runs]
        lines, least = self.height(every, False, max(size for _, _, size in pieces))
        _format(paragraph, keep=keep, lines=lines, band=BAND[self.printer], least=least)
        for runs, color, size in pieces:
            self.write(paragraph, runs, color=color, size=size)
        return lines * _wrapped(every, width, max(size for _, _, size in pieces))

    def new_table(self, rows: int, widths: list[int], indent: int):
        if self.after_table:             # two tables in a row would join: one ruled line between
            self.blank()
        table = self.doc.add_table(rows=rows, cols=len(widths))
        _frame(table, widths, indent)
        self.after_table = True
        return table

    def write(self, paragraph, runs: list[model.Run], *, color: RGBColor, size: float, underline: bool = False,
              display: str = "") -> None:
        for run in runs:
            if run.math:
                self.maths(paragraph, run, color=color, size=size, display=display if len(runs) == 1 else "")
            elif self.printer == "google":
                self.google_text(paragraph, run.text, bold=run.bold, script=run.script, color=color, size=size,
                                 underline=underline)
            else:
                _text_run(paragraph, run.text, bold=run.bold, color=color, size=size, script=run.script,
                          underline=underline, lang=self.lang)

    def maths(self, paragraph, run: model.Run, *, color: RGBColor, size: float, display: str = "") -> None:
        """A native Word equation (an ``m:oMathPara`` set "center" or "left" when ``display``);
        text when equation_kit cannot build it. In the Google copy maths inside a line is text
        (Google makes a line taller to hold one of its equations)."""
        kit = _maths()
        if self.printer == "google" and not (display and _tall(run.text)):
            self.maths_text(paragraph, run, color=color, size=size)
            return
        omath, words = build_omath(run.text, size=size, color=color)
        if omath is None:
            text = kit.latex_to_unicode(kit_symbols(run.text))
            for piece in model.runs(text, bold=run.bold):
                _text_run(paragraph, piece.text, bold=piece.bold, color=color, size=size, script=piece.script,
                          lang=self.lang)
            return
        _tidy_math(omath)
        finish_math(omath, words, bold=run.bold)
        if r"\nolimits" not in run.text:
            _display_limits(omath)
        if display:
            holder = OxmlElement("m:oMathPara")
            properties = OxmlElement("m:oMathParaPr")
            properties.append(OxmlElement("m:jc", attrs={qn("m:val"): display}))
            holder.append(properties)
            holder.append(omath)
            omath = holder
        paragraph._p.append(omath)

    @staticmethod
    def formula_picture(run: model.Run, size: float, *, display: bool = True):
        """A formula for Google Docs, drawn the way LaTeX draws it (the B.Sc. notes' formula
        pictures): Google's own equations print fractions small, slant words and drop bold.
        ``display``: a whole-line formula (full-size fractions), else one inside a line of text.
        None when it cannot be drawn (it then stays an equation)."""
        try:
            from ..typeset import formulas

            latex = for_mathtext(run.text)
            tries = ([rf"\mathbf{{{latex}}}"] if run.bold else []) + [latex, kit_symbols(latex)]
            for source in tries:
                try:
                    made = formulas.render(source, size, display=display)
                except formulas.FormulaError:
                    continue
                return made if made.height > 0 and made.width > 0 else None
        except Exception:                # noqa: BLE001 - the formula is then written as text
            return None
        return None

    def float_formula(self, paragraph, made, *, color: RGBColor, lines: int, left: int, center: bool,
                      base: float | None = None) -> None:
        """Google makes a line taller than its set height to hold a picture, so the formula picture
        floats over its empty line(s) instead: its baseline ``base`` pt below the paragraph's top
        (display_slot: on a rule), else just above the rule (one ruled line) or its middle in the
        middle of its lines (more)."""
        room_w = (TEXT_WIDTH - left) / 20
        if base is not None:
            scale = min(1.0, room_w / made.width)
        else:
            scale = min(1.0, (lines * LINE_PT - 2) / made.height, room_w / made.width)
        width, height, depth = made.width * scale, made.height * scale, made.depth * scale
        if base is not None:
            top = base - (height - depth)
        elif lines == 1:
            top = LINE_PT - RULE_LIFT_PT["google"] - GOOGLE_SITS - (height - depth)   # on the first rule
        else:
            top = lines * LINE_PT / 2 - RULE_LIFT_PT["google"] - height / 2
        x = left / 20 + ((room_w - width) / 2 if center else 0)
        _float(paragraph, _tinted(made.png, color), x, top, width, height, name="formula")

    def maths_text(self, paragraph, run: model.Run, *, color: RGBColor, size: float) -> None:
        """Maths written as text (the Google copy): Unicode symbols, true minus signs, real
        sub/superscripts, a fraction as a/b; in Cambria Math, which has every symbol. A zero-width
        Calibri character goes first: Google sets a line of Cambria Math alone about 4 % lower than
        one with Calibri in it, and the lines would leave the rules."""
        text = maths_as_text(run.text)
        _text_run(paragraph, "​", bold=run.bold, color=color, size=size)
        for piece in model.runs(text, bold=run.bold):
            self.google_text(paragraph, piece.text, bold=piece.bold, script=piece.script, color=color, size=size)

    # ---- finish
    def finish(self, out_path: Path) -> dict:
        _renumber_pictures(self.doc)
        _metadata(self.doc, self.copy)
        _drop_thumbnail(self.doc)
        body = self.doc.element.body
        stats = {
            "questions": len(model.copy_questions(self.copy)),
            "paragraphs": len(body.findall(qn("w:p"))),
            "sub_runs": len(body.xpath('.//w:vertAlign[@w:val="subscript"]')),
            "sup_runs": len(body.xpath('.//w:vertAlign[@w:val="superscript"]')),
            "equations": len(body.xpath(".//m:oMath")),
            "figures_placed": self.placed,
            "boxes": self.boxes,
            "tables": self.tables,
            "est_pages": round(self.lines / LINES_PER_PAGE, 1),
        }
        out_path.parent.mkdir(parents=True, exist_ok=True)
        temporary = out_path.with_name(out_path.name + ".part")
        try:
            self.doc.save(str(temporary))
            os.replace(temporary, out_path)
        finally:
            temporary.unlink(missing_ok=True)
        return stats
