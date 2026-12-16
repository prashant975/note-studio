"""The shapes every part of the solved answer copy agrees on (the contract).

A question paper (PDF or Word), and optionally an answer key / marking scheme /
solutions file, become a Word "Solved Answer Copy" in the fixed format of the team's
reference (SPEC.md in this folder). The parts, each in its own module:

    sources.py      the uploads -> Source (PDF or Word: pages, text, pictures, AI parts)  free
    paper.py        Source(s) -> PAPER dict (+ KEY dict when answers were uploaded)        stage "paper"
    answer.py       PAPER (+ KEY) -> COPY dict: every question answered, section by section  stage "notes"
    checks.py       COPY against PAPER/KEY: local checks, then one AI re-check                stage "qc"
    chem.py         chemical equation balancing (atoms and charges), used by checks           free
    figures.py      each FIGURE request -> a picture: cut from the uploaded file, else drawn
                    by PW AI and label-checked, else a labelled box                          stage "figures" (+ "qc")
    docx_writer.py  COPY + pictures -> the .docx in the reference format                     free
    ../engines/answers.py   runs the steps, saves and reuses each step's work, the report
    ../answer_service.py    the New notes form, the run, Try again

Everything here is plain JSON-able dicts, so each step's work is saved to the run folder
and reused by Try again. Text inside the dicts uses the INLINE MARKUP below; runs()
turns it into Word runs, plain() into plain text for counting and checking.

---------------------------------------------------------------------------- PAPER
PAPER = {
  "board": "CBSE", "class": "10", "subject": "Science", "code": "31/1/1",
  "year": "2025",                    # "" when the paper does not say
  "set": "",                         # e.g. "Set 1", "" when none
  "time": "3 hours", "max_marks": 80,
  "language": "english",             # the language the answers are written in (see LANGUAGES)
  "sections": [{"id": "A", "title": "SECTION A", "note": "Questions 1-20 carry 1 mark each."}],
  "questions": [QUESTION, ...],      # in paper order
  "has_answers": False,              # the paper file itself holds solutions (a solved paper)
  "read_findings": [],               # findings from cleaning the read (repeated or unnumbered questions)
}
QUESTION = {
  "number": "5",                     # as printed: "5", "36", "12A" (string)
  "section": "A",
  "marks": 1,                        # number (int or float); a case question's total
  "marks_text": "1 Mark",            # how the copy prints it: "1 Mark", "1 × 4 = 4 Marks", "5 Marks"
  "kind": "mcq",                     # one of KINDS
  "text": "Which of the following ...",   # the question in the answer language, INLINE MARKUP allowed
  "options": [{"letter": "a", "text": "..."}],          # MCQ / assertion-reason; [] otherwise
  "parts": [{"label": "(a)", "text": "...", "marks": 1}],  # sub-parts; [] when none
  "choose": "",                      # e.g. "Attempt any four of (a) to (e)"; "" when all
  "choose_count": 0,                 # how many parts a student answers (0 when all)
  "or": None,                        # the internal choice: {"text", "options", "parts", "figure", "asks_diagram"} or None
  "figure": None,                    # the question's own figure: REF or None (helps answering only)
  "asks_diagram": False,             # "draw / label / show with a diagram"
  "page": 3,                         # 1-based page of the paper where it starts (0 when unknown)
}

---------------------------------------------------------------------------- KEY
An uploaded answer key, marking scheme or solutions file (or the answers inside a solved
paper). The copy FOLLOWS IT EXACTLY: the final answers (option letters, values, the
points) are the key's. Where PW AI thinks the key is wrong, the report says so; the key's
answer is still the one printed.
KEY = {
  "kind": "solutions",               # answer_key (final answers only) | marking_scheme | solutions
  "code": "31/1/1",                  # "" when it does not say; checked against PAPER["code"]
  "file": "key",                     # "key" (uploaded; replaces the paper's own answers) | "paper" (a solved paper)
  "answers": {"5": KEY_ANSWER, ...}, # by question number as printed
}
KEY_ANSWER = {
  "answer": "(b) Displacement reaction",   # the final answer, INLINE MARKUP allowed
  "points": ["...", "..."],                # value points / worked steps, in the key's words ([] when none)
  "or_answer": "", "or_points": [],        # the internal choice's answer, when the key has it
  "figures": [REF, ...],                   # diagrams the key itself draws for this answer
}

---------------------------------------------------------------------------- REF
Where a picture is in an uploaded file:
REF = {"file": "paper" | "key", "page": 4, "box": [x0, y0, x1, y1]}   # PDF: box in 0-1000 of the page
REF = {"file": "paper" | "key", "image": 3}                           # Word: Source.pictures[*].index (from 1)

---------------------------------------------------------------------------- COPY
Answer content and paper metadata for docx_writer.build().
COPY = {
  "header": "CBSE Class 10 · Science · Code No. 31/1/1",        # header line, bold 10 pt, centred
  "title": "SCIENCE — CBSE CLASS 10 · 2025 · Code No. 31/1/1",  # bold 15 pt, centred
  "subtitle": "Solved Answer Copy",                              # navy 12 pt, centred
  "meta": "Time: 3 hours · Max. Marks: 80",                     # navy 12 pt, centred; "" leaves it out
  "language": "english",
  "sections": [{"heading": "SECTION — A", "questions": [COPY_QUESTION, ...]}],
  "figures": {"f1": FIGURE, ...},                                 # every figure block's id is here
}
COPY_QUESTION = {
  "number": "5",
  "suffix": "",                      # "" | " (Main & OR)" | " (a) to (d)"
  "marks": "1 Mark",                 # marks metadata for quality checks
  "ans": ["(b) Displacement reaction"],   # the Ans block: final answer(s) only, one line per
                                     # sub-part; internal choice always ["Main: ...", "OR: ..."]
  "blocks": [BLOCK, ...],            # the explanation (adds reasons; never repeats the Ans text)
}
BLOCK is one of (INLINE MARKUP in every "text"/"label"/"cells"):
  {"type": "subhead", "text": "(a) Tyndall Effect:"}               # bold navy, ends with ":"
  {"type": "bullet", "label": "Definition:", "text": "..."}         # "• " + bold label + text
  {"type": "step", "marker": "1.", "label": "Given:", "text": "..."}  # numbered/lettered item
  {"type": "equation", "text": "Zn(s) + CuSO_4(aq) → ZnSO_4(aq) + Cu(s)"}   # centred line
  {"type": "final", "text": "∴ v = −37.5 cm; m = −1.5"}             # a numerical's bold final answer
  {"type": "text", "text": "..."}                                   # a plain paragraph (letters, essays)
  {"type": "table", "rows": [["Basis", "Acids", "Bases"], ["Taste", "Sour", "Bitter"]], "header": True}
  {"type": "figure", "id": "f1"}                                    # a picture from COPY["figures"]
  {"type": "or"}                                                    # the "— OR —" line
FIGURE = {
  "kind": "biology",                 # one of FIGURE_KINDS
  "description": "Human respiratory system, front view, NCERT style",   # what to draw (for PW AI)
  "labels": ["Nasal passage", "Trachea", "Bronchus", "Lungs", "Diaphragm"],
  "caption": "Fig. 1: Human respiratory system",   # printed under the picture
  "ref": None,                       # REF when the uploaded file already has this diagram
  "question": "27",                  # the question it belongs to
}
FIGURE_RESULT (figures.resolve) = {
  "id": "f1", "source": "file" | "ai" | "box",
  "path": "/run/figures/f1.png" | "",   # "" for a box
  "width_cm": 9.0,                   # how wide to print it (8-14 cm; small structures less)
  "problems": [],                    # plain words: what the label check found, why it is a box
  "cost_inr": 0.0,
}

---------------------------------------------------------------------------- INLINE MARKUP
  **bold**                    bold (sub/superscripts inside stay bold)
  H_2O, x_1, v_0, _{max}      subscript: "_" + digits, one letter, or {braces}
  x^2, Na^+, SO_4^{2-}, ^{235}U   superscript: "^" + digits (an optional sign after them), a sign, one letter, or {braces}
  [[MATH_INLINE: \\frac{a}{b}]]     inline maths, made a native Word equation (equation_kit)
  [[MATH_BLOCK: x = \\frac{-b \\pm \\sqrt{b^2-4ac}}{2a}]]   display maths (an equation block's whole text)
  "-" inside a sub/superscript prints as U+2212. "__" (two or more underscores) stays as written (a blank).
Use Unicode for arrows and symbols: → ⇌ ↑ ↓ ∴ × ÷ ° Ω Δ λ μ π √ ≤ ≥ ≠ ±. Reaction conditions: "—(Heat)→".
"""
from __future__ import annotations

import re
from dataclasses import dataclass

REVISION = "answer-copy-v1"
LANGUAGES = ("english", "hindi", "sanskrit")
KINDS = ("mcq", "assertion_reason", "very_short", "short", "long", "case", "numerical", "map", "other")
FIGURE_KINDS = ("biology", "apparatus", "ray", "circuit", "graph", "chemistry_structure", "maths", "map", "other")
BLOCK_TYPES = ("subhead", "bullet", "step", "equation", "final", "text", "table", "figure", "or")
NAVY_HEX, BLACK_HEX = "1F3A93", "000000"
MINUS = "−"


_UNPRINTABLE = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\ufffe\uffff\ud800-\udfff]")
# "\textpi" in PW AI's JSON with one backslash: JSON reads "\t" as a tab, and the copy printed "extpi"
# (run 141, 15 Dec 2026: "\text{\textpi} R^2 H", "\textsum", "\textsurd"). A reading saved so is
# mended before it prints; typeset.ai.latex_escapes keeps new readings whole.
_LOST_TEXT_COMMAND = re.compile(r"\t(?=ext(?:[a-z]*\{|pi|sum|surd|degree|times|div|pm|mu|minus)(?![a-z]))")


def printable(text) -> str:
    """The text without the characters that no page prints and no Word file can hold. A PDF glyph with
    no letter behind it reads as NUL (run 70, 15 Dec 2026: an ISC Maths file printed a box there, and the
    Word file could not be made). A formula tag the reading left open is closed (mended_tags)."""
    text = _LOST_TEXT_COMMAND.sub(r"\\t", str(text if text is not None else ""))
    return mended_tags(_UNPRINTABLE.sub("", text))


_TAG_OPEN = re.compile(r"\[\[\s*MATH_(?:INLINE|BLOCK)\s*:")


def mended_tags(text: str) -> str:
    """Every [[MATH_…: …]] tag closed. PW AI sometimes ends one with "}}]" for "}]]", a brace too many
    and a bracket too few (run 141, 15 Dec 2026: the copy printed "[[MATH_INLINE: \\frac{…}{…}}]." as
    raw text). The brace that closes nothing, before a single "]", is that missing "]". A tag still open
    after that loses its opening, so its LaTeX is read as bare LaTeX (math_markup), never printed raw."""
    if "[[" not in text or not _TAG_OPEN.search(text):
        return text
    opens = list(_TAG_OPEN.finditer(text))
    for index in range(len(opens) - 1, -1, -1):          # last first: a change never moves an earlier tag
        start, body = opens[index].start(), opens[index].end()
        limit = opens[index + 1].start() if index + 1 < len(opens) else len(text)
        close = text.find("]]", body)
        if 0 <= close < limit:
            continue
        depth, at, mended = 0, body, False
        while at < limit:
            char = text[at]
            if char == "\\":
                at += 2
                continue
            if char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
                if depth < 0 and text[at + 1:at + 2] == "]":
                    text = text[:at] + "]]" + text[at + 2:]
                    mended = True
                    break
            at += 1
        if not mended:
            text = text[:start] + text[body:].lstrip()
    return text


def printable_all(value):
    """``value`` with every string inside it made printable."""
    if isinstance(value, str):
        return printable(value)
    if isinstance(value, dict):
        return {key: printable_all(item) for key, item in value.items()}
    if isinstance(value, list):
        return [printable_all(item) for item in value]
    if isinstance(value, tuple):
        return tuple(printable_all(item) for item in value)
    return value


class AnswerError(RuntimeError):
    """A step that could not be done, in plain words for the run page. ``code``: failed |
    source (an upload that cannot be used) | sign_in | budget (from typeset.ai)."""

    def __init__(self, message: str, code: str = "failed"):
        super().__init__(message)
        self.code = code


# --------------------------------------------------------------------------- inline markup
@dataclass(frozen=True)
class Run:
    text: str
    bold: bool = False
    script: str = ""            # "" | "sub" | "sup"
    math: str = ""              # "" | "inline" | "block": text is LaTeX for equation_kit


# The tag ends at the last "]]" of a run of brackets: maths that ends in "]" (an interval
# "[0, \frac{3}{2}]", "\right]") keeps its bracket (the user, 14 Dec 2026: "x ∈ [0, 3/2" then "], |x| = x").
_MATH = re.compile(r"\[\[MATH_(INLINE|BLOCK)\s*:\s*(.*?)\]\](?!\])", re.S)
# Invisible maths characters (function application, invisible times, separator, plus) and the BOM:
# Google prints them as a box ("y − y₁ = m▯(x − x₁)").
_INVISIBLE = re.compile("[⁡-⁤﻿]")
_TEX_DELIMITED = re.compile(r"\\\((.+?)\\\)|\\\[(.+?)\\\]|(?<!\\)\$\$(.+?)(?<!\\)\$\$|"
                            r"(?<![\\$])\$(?![\s$])([^$\n]+?)(?<!\\)\$(?![\d$])", re.S)
_TEX_GROUP = r"\{(?:[^{}]|\{(?:[^{}]|\{[^{}]*\})*\})*\}"
_TEX_ARG = rf"(?:{_TEX_GROUP}|\\[A-Za-z]+|[A-Za-z0-9])"
_BARE_TEX_TEXT = re.compile(rf"\\text\s*({_TEX_GROUP})")
# LaTeX written without its tags (the user, 12 Dec 2026: "∴ K = \frac{…}{…} \quad \left(\text{or } …
# \right)" printed as raw text): the whole stretch of maths round the commands becomes one equation.
_BARE_TOKEN = re.compile(rf"(\\[A-Za-z]+|\\[^A-Za-z\s])|({_TEX_GROUP})|([^\W\d_]{{2,}})|(\s+)|(.)", re.S)
_MATH_WORDS = {"sin", "cos", "tan", "cot", "sec", "cosec", "csc", "log", "ln", "exp", "lim", "max", "min",
               "dx", "dy", "dz", "dt", "du", "dv", "dr", "ds", "dθ"}      # "d^2y/dx^2" is one stretch
_ENV_BEGIN = re.compile(r"\\begin\s*\{([A-Za-z]+\*?)\}")
_MATH_CHARS = set("0123456789=+-−*/^_<>≤≥≠≈≡∝×÷·∙().[]|,;:'′″!%°∞∴∵→⇒←⇐↔⇔⇌±∓√∑∏∫∂∇∆Δ∈∉⊂⊆∪∩∠⊥∥≅∼…⋯"
                  "₀₁₂₃₄₅₆₇₈₉₊₋₌₍₎ₐₑₒₓᵢⱼₖₗₘₙₚₛₜ⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾ⁿ")
_SPAN_LEAD = re.compile(r"^(?:\s*(?:\((?:[ivx]{1,4}|[a-z]|\d{1,2})\)|\d{1,2}\.(?=\s))\s*)+")
_FRACTIONS = {"½": (1, 2), "⅓": (1, 3), "⅔": (2, 3), "¼": (1, 4), "¾": (3, 4), "⅕": (1, 5),
              "⅖": (2, 5), "⅗": (3, 5), "⅘": (4, 5), "⅙": (1, 6), "⅚": (5, 6), "⅛": (1, 8),
              "⅜": (3, 8), "⅝": (5, 8), "⅞": (7, 8)}
# a number may be grouped by commas, Indian or western: "99,994 / 1,00,000" is one fraction (row 35, 15 Dec 2026)
_MATH_BASE = r"(?:\d{1,3}(?:,\d{2,3})+(?![\d,])(?:\.\d+)?|\d+(?:\.\d+)?|[A-Za-z])"
# A power: ^2, ^{-1}, ^(−1), x², or a sign-and-digits superscript.
_MATH_EXP = r"(?:\^(?:\{[-−+]?\w+\}|\([-−+]?[\w.]+\)|[-−+]?\d+|[A-Za-z])|[⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺]+)"
# A bracketed operand of a slash fraction, "(a + b)/2", "1/(ωCR)"; never a part label such as "(i)".
_MATH_GROUP = r"\((?!(?:[ivx]{1,4}|[a-z])\))[^()\n]{1,40}\)"
_SLASH_FRACTION = re.compile(rf"(?<![\w./^)])({_MATH_GROUP}|{_MATH_BASE}{_MATH_EXP}?)\s*[/⁄]\s*"
                             rf"({_MATH_GROUP}|{_MATH_BASE}{_MATH_EXP}?)(?![\w/^(]|\.\d|\s*[/⁄])")
_POWER = re.compile(rf"(?<![\w.^])({_MATH_BASE}|[A-Za-z]{{2,4}})({_MATH_EXP})(?![\w^])")
_ELEMENT = re.compile(r"[A-Z][a-z]?")
_CHARGE_END = re.compile(r"[+−-](?!\w)")
_EXPONENT = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺−", "0123456789-+-")
_SIGNS = "+-" + MINUS
# A script: braces, or digits with an optional trailing sign (superscripts only), a lone sign, one letter.
# The signs are escaped: "[+-−]" is a range from + to − that holds every letter and digit, so "d^2y"
# read as d to the power "2y" (the user, 14 Dec 2026: "x d²ʸ/dx²").
_SIGN_SET = "[" + re.escape(_SIGNS) + "]"
# a script's braces may hold one script of their own: E°_{Sn^{2+}/Sn} (row 36, 15 Dec 2026: printed as written)
_BRACED = r"\{((?:[^{}]|\{[^{}]*\})*)\}"
_SUB = re.compile(r"_(?:" + _BRACED + r"|(\d+)|([A-Za-z]))")
_SUP = re.compile(r"\^(?:" + _BRACED + r"|(\d+" + _SIGN_SET + r"?)|(" + _SIGN_SET + r")|([A-Za-z]))")
_BLANK = re.compile(r"_{2,}")
_INNER_SCRIPT = re.compile(r"[\^_]\{([^{}]*)\}|[\^_](?=[\w+\-−])|[{}]")     # E°_{Ag^+/Ag}: "Ag+/Ag" (row 34)
# "E_cell", "K_sp", "v_max": a one-letter quantity's subscript is its whole short word (row 34, 15 Dec 2026:
# "E_cell" printed E with a small c, then "ell")
_WORD_SUB = re.compile(r"_([a-z]{2,4})(?![A-Za-z0-9])")
_ONE_LETTER_BASE = re.compile(r"(?<![A-Za-z])[A-Za-zΑ-Ωα-ω]°?$")
# "3d^54s^1": an orbital's electrons, then the next shell's number (row 34: printed 3d⁵⁴s¹)
_ORBITAL_BEFORE = re.compile(r"\d[spdf]$")


def _script_text(value: str) -> str:
    """A script's characters; a script inside it is printed in it (a Word run holds one level)."""
    return _INNER_SCRIPT.sub(lambda m: m.group(1) or "", value).replace("-", MINUS)


def _plain_runs(text: str, bold: bool) -> list[Run]:
    """Scripts inside text that has no maths or bold markers."""
    out: list[Run] = []
    pos, buffer = 0, []
    while pos < len(text):
        blank = _BLANK.match(text, pos)
        if blank:
            buffer.append(blank.group(0))
            pos = blank.end()
            continue
        char = text[pos]
        found = None
        end = 0
        if char == "_":
            found = _SUB.match(text, pos)
            script = "sub"
            word = _WORD_SUB.match(text, pos)
            if word and _ONE_LETTER_BASE.search("".join(buffer) or text[:pos]):
                found = word
        elif char == "^":
            found = _SUP.match(text, pos)
            script = "sup"
        if found:
            value = next(g for g in found.groups() if g is not None)
            end = found.end()
            if (script == "sup" and found.lastindex == 2 and value.isdigit() and len(value) >= 2
                    and text[end:end + 1] in tuple("spdf") and _ORBITAL_BEFORE.search(text[:pos])):
                value, end = value[:-1], end - 1          # 3d^54s^1: 3d⁵ then 4s¹
            if buffer:
                out.append(Run("".join(buffer), bold))
                buffer = []
            if value:
                out.append(Run(_script_text(value), bold, script))
            pos = end
            continue
        buffer.append(char)
        pos += 1
    if buffer:
        out.append(Run("".join(buffer), bold))
    return out


def math_markup(text: str, *, plain_math: bool = False) -> str:
    """Recover omitted math tags. Read slash fractions and plain powers in mathematical lines."""
    def tag(latex, kind="INLINE"):
        return f"[[MATH_{kind}: {latex}]]"

    def delimited(match):
        index, latex = next((i, value) for i, value in enumerate(match.groups()) if value is not None)
        return tag(latex, "BLOCK" if index in (1, 2) else "INLINE")

    def power(base, exponent):
        inner = exponent.lstrip("^")
        if inner[:1] in "{(" and inner[-1:] in "})":
            inner = inner[1:-1]
        return f"{base}^{{{inner.translate(_EXPONENT)}}}"

    def term(source):
        if source.startswith("(") and source.endswith(")"):
            return source[1:-1].strip()     # the bracket of "(a + b)/2" is the fraction's bar
        matched = _POWER.fullmatch(source)
        return power(*matched.groups()) if matched else source

    def fraction(match):
        if match.string[:match.start()].rstrip().endswith(("/", "⁄")):
            return match[0]                 # a date or a chain of divisions
        if _in_script(match.string, match.start()):
            return match[0]                 # "(4 - x)^{1/3}": the power stays whole, a superscript "1/3"
        if (re.fullmatch(r"[A-Za-z]", match[1]) and re.search(r"(?:\d\s+|^\s+)$", match.string[:match.start()])
                and re.search(r"\s[/⁄]|[/⁄]\s", match[0])):
            return match[0]                 # "16⅔ m / 16.67 m": a quantity's unit, then another quantity (row 38)
        return tag(rf"\frac{{{term(match[1])}}}{{{term(match[2])}}}")

    def exponent(match):
        if _ELEMENT.fullmatch(match[1]) and _CHARGE_END.match(match.string, match.end()):
            return match[0]                 # retain the sign in ionic charges such as O^2-
        if _in_script(match.string, match.start()):
            return match[0]                 # "d_{x^2−y^2}": inside a script, the script prints it (row 34)
        return tag(power(*match.groups()))

    def tex_text(match):
        words = match[1][1:-1]
        if match.start() and match.string[match.start() - 1].isspace():
            words = words.lstrip()
        if match.end() < len(match.string) and match.string[match.end()].isspace():
            words = words.rstrip()
        return words

    text = _root_groups(text, tag)
    text = _outside_tags(text, lambda piece: _TEX_DELIMITED.sub(delimited, piece))
    text = _outside_tags(text, lambda piece: bare_latex(piece, tag))
    text = _outside_tags(text, lambda piece: _BARE_TEX_TEXT.sub(tex_text, piece))
    if plain_math:
        text = _outside_tags(text, lambda piece: _SLASH_FRACTION.sub(fraction, piece))
        text = _outside_tags(text, lambda piece: _POWER.sub(exponent, piece))
        text = _outside_tags(text, lambda piece: re.sub(f"[{''.join(_FRACTIONS)}]",
                             lambda m: tag(r"\frac{%d}{%d}" % _FRACTIONS[m[0]]), piece))
    return text


def _root_groups(text: str, tag) -> str:
    """"√{b_{xy} · b_{yx}}" written in the text (the maths in it may be tagged): one root drawn over
    all of it, as the file draws it (row 47, 15 Dec 2026: Q.12 printed the braces). A "√{" inside a
    maths tag is the tag's own LaTeX and is left to it."""
    out, pos = [], 0
    while True:
        start = text.find("√{", pos)
        if start < 0:
            break
        inside = next((m for m in _MATH.finditer(text) if m.start() < start < m.end()), None)
        if inside is not None:
            out.append(text[pos:inside.end()])
            pos = inside.end()
            continue
        depth, end = 0, start + 1
        while end < len(text):
            depth += {"{": 1, "}": -1}.get(text[end], 0)
            if depth == 0:
                break
            end += 1
        if depth:                                           # never closed: left as written
            break
        inner = _MATH.sub(lambda m: m.group(2).strip(), text[start + 2:end])
        out.append(text[pos:start] + tag(rf"\sqrt{{{inner.strip()}}}"))
        pos = end + 1
    return "".join(out) + text[pos:]


def _in_script(text: str, pos: int) -> bool:
    """Is ``pos`` inside a "^{…}" or "_{…}" that is still open there? (the user, 14 Dec 2026:
    "7 + (4 − x)^{1/3}" printed "(4 − x){", a fraction 1/3, then "}")."""
    depth = 0
    for index in range(pos - 1, -1, -1):
        char = text[index]
        if char == "}":
            depth += 1
        elif char == "{":
            if depth == 0:
                return index > 0 and text[index - 1] in "^_"
            depth -= 1
    return False


def _mathy(token: re.Match) -> bool:
    command, group, word, space, char = token.groups()
    if command or group or space:
        return True
    if word:
        return word.lower() in _MATH_WORDS
    return char in _MATH_CHARS or char.isalpha()            # a digit, an operator, one letter (x, ω)


_WORD_WRAPS = {r"\text", r"\textrm", r"\textbf", r"\textit", r"\mathrm", r"\mbox"}


def _command(token: re.Match) -> bool:
    """A maths command (\\frac, \\Delta, \\,): not a stray "\\n" before a word ("\\nThe"), and not
    \\text{…} alone (its words are text)."""
    command = token.group(1) or ""
    if not command or command in _WORD_WRAPS:
        return False
    return not command[1:2].isalpha() or re.fullmatch(r"\\[A-Za-z][a-z]*", command) is not None


_SIZED_OPENING = re.compile(r"\\(?:left|[bB]igg?l?)\s*[(\[]$")


def _trim_span(span: str) -> tuple[int, int]:
    """(cut from the start, cut from the end) so a stretch of maths keeps no part label, step number,
    edge punctuation or bracket that belongs to the sentence round it."""
    start, end = 0, len(span)
    while True:
        before = (start, end)
        while start < end and (span[start].isspace() or span[start] in ",;:."):
            start += 1
        lead = _SPAN_LEAD.match(span[start:end])         # "^" holds only at a string's real start
        if lead and lead.end() > 0:
            start += lead.end()
        while end > start and (span[end - 1].isspace() or span[end - 1] in ",;:."):
            end -= 1
        piece = span[start:end]
        if piece[:1] in (")", "]"):         # the end of a part label "(iii)" the maths began at
            start += 1                      # (the user, 14 Dec 2026: "(iii" on one line, ")16/37" below)
            continue
        if piece[-1:] in ("(", "[") and not _SIZED_OPENING.search(piece):
            end -= 1                        # a bracket opened just before the sentence goes on
            continue
        for opening, closing in (("(", ")"), ("[", "]")):
            if piece.endswith(closing) and piece.count(closing) > piece.count(opening):
                end -= 1
            elif piece.startswith(opening) and piece.count(opening) > piece.count(closing):
                start += 1
        if (start, end) == before:
            return start, len(span) - end


def bare_latex(text: str, tag) -> str:
    """Each stretch of LaTeX written without its tags as one maths tag: the commands with the maths
    round them (numbers, single letters, operators, brackets, sin/log …), never the sentence's
    words; a part label "(a)" or a step number before it stays text."""
    if "\\" not in text:
        return text
    tokens = list(_BARE_TOKEN.finditer(text))
    mathy = [_mathy(t) for t in tokens]
    for k, token in enumerate(tokens):              # \text{ (or } is words: it ends the maths before it
        if token.group(1) in _WORD_WRAPS:
            n = k + 1
            while n < len(tokens) and tokens[n].group(4):
                n += 1
            if n < len(tokens) and tokens[n].group(2) and re.search(r"[^\W\d_]{2,}", tokens[n].group(2)):
                mathy[k:n + 1] = [False] * (n + 1 - k)
    for begin, end in _environments(text):          # a matrix or cases, its "&" and words included
        for k, token in enumerate(tokens):
            if begin <= token.start() < end:
                mathy[k] = True
    out, pos, i = [], 0, 0
    while i < len(tokens):
        if not mathy[i]:
            i += 1
            continue
        j = i
        while j < len(tokens) and mathy[j]:
            j += 1
        if any(_command(t) for t in tokens[i:j]):
            start, end = tokens[i].start(), tokens[j - 1].end()
            cut_start, cut_end = _trim_span(text[start:end])
            start, end = start + cut_start, end - cut_end
            if start < end and any(_command(t) for t in _BARE_TOKEN.finditer(text[start:end])):
                out.extend((text[pos:start], tag(text[start:end])))
                pos = end
        i = j
    out.append(text[pos:])
    return "".join(out)


def _environments(text: str) -> list[tuple[int, int]]:
    """(start, end) of each \\begin{…} … \\end{…} (the user, 14 Dec 2026: a matrix in an answer line
    printed as "1/6 2" then "& 2 & −4 \\ …")."""
    spans, pos = [], 0
    while (found := _ENV_BEGIN.search(text, pos)) is not None:
        pattern = re.compile(r"\\(begin|end)\s*\{" + re.escape(found[1]) + r"\}")
        depth, end = 1, None
        for edge in pattern.finditer(text, found.end()):
            depth += 1 if edge[1] == "begin" else -1
            if depth == 0:
                end = edge.end()
                break
        if end is None:
            break
        spans.append((found.start(), end))
        pos = end
    return spans


def _outside_tags(text, edit):
    pieces, pos = [], 0
    for known in _MATH.finditer(text):
        pieces.extend((edit(text[pos:known.start()]), known[0]))
        pos = known.end()
    return "".join([*pieces, edit(text[pos:])])


def runs(text: str, bold: bool = False, *, plain_math: bool = False) -> list[Run]:
    """INLINE MARKUP -> Word runs, in order. ``bold`` makes every run bold (an Ans line);
    **…** turns bold on inside otherwise regular text. Empty runs are dropped; neighbouring
    runs of the same look are merged."""
    out: list[Run] = []
    pos = 0
    text = math_markup(_INVISIBLE.sub("", str(text or "")), plain_math=plain_math)
    emphasised = False
    for found in _MATH.finditer(text):
        before = text[pos:found.start()]
        out.extend(_bold_runs(before, bold, emphasised))
        if before.count("**") % 2:
            emphasised = not emphasised
        latex = found.group(2).strip()
        if latex:
            out.append(Run(latex, bold or emphasised, "", "block" if found.group(1) == "BLOCK" else "inline"))
        pos = found.end()
    out.extend(_bold_runs(text[pos:], bold, emphasised))
    merged: list[Run] = []
    for run in out:
        if not run.text:
            continue
        if merged and not run.math and not merged[-1].math and (merged[-1].bold, merged[-1].script) == (run.bold, run.script):
            merged[-1] = Run(merged[-1].text + run.text, run.bold, run.script)
        else:
            merged.append(run)
    return merged


def _bold_runs(text: str, bold: bool, emphasised: bool = False) -> list[Run]:
    out: list[Run] = []
    for index, piece in enumerate(text.split("**")):
        out.extend(_plain_runs(piece, bold or (emphasised != (index % 2 == 1))))
    return out


_SUB_DIGITS = str.maketrans("0123456789+-" + MINUS + "()", "₀₁₂₃₄₅₆₇₈₉₊₋₋₍₎")
_SUP_DIGITS = str.maketrans("0123456789+-" + MINUS + "()", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁻⁽⁾")


def plain(text: str, scripts: str = "unicode") -> str:
    """The text without markup: sub/superscripts as Unicode digits where they exist
    (``scripts="flat"`` writes them on the line: H2O), maths as its LaTeX."""
    pieces = []
    for run in runs(text):
        if run.script and scripts == "unicode":
            table = _SUB_DIGITS if run.script == "sub" else _SUP_DIGITS
            converted = run.text.translate(table)
            pieces.append(converted)
        else:
            pieces.append(run.text)
    return "".join(pieces)


def words(text: str) -> int:
    """Words a reader counts (maths and formulas count as one word each)."""
    return len(re.findall(r"[^\W_]+(?:[’'\-][^\W_]+)*", plain(text, "flat"), flags=re.UNICODE))


def block_text(block: dict) -> str:
    """The marked-up text of one block, for checks and counting ("" for figure / or)."""
    kind = block.get("type")
    if kind == "table":
        return "\n".join(" | ".join(str(c) for c in row) for row in block.get("rows") or [])
    if kind in ("bullet", "step"):
        return " ".join(str(block.get(k) or "") for k in ("marker", "label", "text") if block.get(k)).strip()
    return str(block.get("text") or "")


def question_words(question: dict) -> int:
    """Words in a copy question's explanation (the Ans block not counted: it is the answer)."""
    return sum(words(block_text(b)) for b in question.get("blocks") or [])


# --------------------------------------------------------------------------- names
_UNSAFE = re.compile(r'[\\/:*?"<>|\x00-\x1f\x7f]')


def file_name(paper: dict) -> str:
    """CBSE_Class10_Science_31-1-1_Answer_Copy.docx (parts the paper does not give are left out)."""
    parts = [str(paper.get("board") or "").strip(),
             f"Class{str(paper.get('class') or '').strip()}" if str(paper.get("class") or "").strip() else "",
             str(paper.get("subject") or "").strip(),
             str(paper.get("code") or "").strip().replace("/", "-"),
             str(paper.get("year") or "").strip()]
    stem = "_".join(re.sub(r"\s+", "_", _UNSAFE.sub("", p)) for p in parts if p)
    return f"{(stem or 'Question_Paper')[:100]}_Answer_Copy.docx"


def header_line(paper: dict) -> str:
    """CBSE Class 10 · Science · Code No. 31/1/1"""
    first = " ".join(p for p in (str(paper.get("board") or "").strip(),
                                 f"Class {paper['class']}" if str(paper.get("class") or "").strip() else "") if p)
    code = str(paper.get("code") or "").strip()
    return " · ".join(p for p in (first, str(paper.get("subject") or "").strip(),
                                  f"Code No. {code}" if code else "") if p)


def title_line(paper: dict) -> str:
    """SCIENCE — CBSE CLASS 10 · 2025 · Code No. 31/1/1"""
    subject = str(paper.get("subject") or "Answer Copy").strip().upper()
    board = " ".join(p for p in (str(paper.get("board") or "").strip().upper(),
                                 f"CLASS {paper['class']}" if str(paper.get("class") or "").strip() else "") if p)
    code = str(paper.get("code") or "").strip()
    rest = " · ".join(p for p in (board, str(paper.get("year") or "").strip(),
                                  str(paper.get("set") or "").strip(), f"Code No. {code}" if code else "") if p)
    return f"{subject} — {rest}" if rest else subject


def meta_line(paper: dict) -> str:
    """Time: 3 hours · Max. Marks: 80 ("" when the paper gives neither)."""
    parts = []
    if str(paper.get("time") or "").strip():
        parts.append(f"Time: {str(paper['time']).strip()}")
    if paper.get("max_marks"):
        marks = paper["max_marks"]
        parts.append(f"Max. Marks: {int(marks) if float(marks).is_integer() else marks}")
    return " · ".join(parts)


def marks_text(marks) -> str:
    """1 -> "1 Mark", 3 -> "3 Marks", 0.5 -> "½ Mark"."""
    try:
        value = float(marks)
    except (TypeError, ValueError):
        return str(marks or "").strip()
    shown = {0.5: "½", 1.5: "1½", 2.5: "2½"}.get(value, str(int(value)) if value.is_integer() else str(value))
    return f"{shown} Mark" if value <= 1 else f"{shown} Marks"


def section_heading(section: dict) -> str:
    """{"id": "A"} -> "SECTION — A"; a section without a letter keeps its own title, in capitals."""
    ident = str(section.get("id") or "").strip()
    if re.fullmatch(r"[A-Za-z]{1,2}|[IVX]{1,4}", ident):
        return f"SECTION — {ident.upper()}"
    return str(section.get("title") or ident or "ANSWERS").strip().upper()


# --------------------------------------------------------------------------- checking shapes
def validate_copy(copy: dict) -> list[str]:
    """Shape problems in a COPY, in plain words ([] when it is sound). The writer refuses a
    copy with problems; the answer step repairs or reports them before it gets there."""
    problems: list[str] = []
    figures = copy.get("figures") or {}
    if not isinstance(figures, dict):
        return ["The figures list is not readable."]
    for key in ("header", "title", "subtitle"):
        if not isinstance(copy.get(key), str):
            problems.append(f"The copy has no {key}.")
    sections = copy.get("sections")
    if not isinstance(sections, list) or not sections:
        return problems + ["The copy has no sections."]
    seen = set()
    for section in sections:
        questions = section.get("questions") if isinstance(section, dict) else None
        if not isinstance(questions, list) or not questions:
            problems.append(f"{(section or {}).get('heading') or 'A section'} has no questions.")
            continue
        for question in questions:
            number = str(question.get("number") or "").strip()
            if not number:
                problems.append("A question has no number.")
                continue
            if number in seen:
                problems.append(f"Question {number} appears twice.")
            seen.add(number)
            ans = question.get("ans")
            if not isinstance(ans, list) or not any(str(a).strip() for a in ans):
                problems.append(f"Question {number} has no answer line.")
            for block in question.get("blocks") or []:
                kind = block.get("type") if isinstance(block, dict) else None
                if kind not in BLOCK_TYPES:
                    problems.append(f"Question {number} has a part of an unknown kind ({kind}).")
                elif kind == "figure" and block.get("id") not in figures:
                    problems.append(f"Question {number} shows a figure that is not in the figures list.")
                elif kind == "table":
                    rows = block.get("rows")
                    if not isinstance(rows, list) or not rows or not all(isinstance(r, list) and r for r in rows):
                        problems.append(f"Question {number} has a table with no rows.")
                elif kind not in ("figure", "or", "table") and not str(block.get("text") or "").strip() \
                        and not (kind in ("bullet", "step") and str(block.get("label") or "").strip()):
                    problems.append(f"Question {number} has an empty {kind} line.")
    for ident, figure in figures.items():
        if not isinstance(figure, dict) or figure.get("kind") not in FIGURE_KINDS:
            problems.append(f"Figure {ident} has no kind.")
    return problems


def copy_questions(copy: dict) -> list[dict]:
    return [q for s in copy.get("sections") or [] for q in s.get("questions") or []]


# A small, complete COPY: tests build from it, and it shows each block once.
SAMPLE_COPY = {
    "header": "CBSE Class 10 · Science · Code No. 31/1/1",
    "title": "SCIENCE — CBSE CLASS 10 · 2025 · Code No. 31/1/1",
    "subtitle": "Solved Answer Copy",
    "meta": "Time: 3 hours · Max. Marks: 80",
    "language": "english",
    "sections": [
        {"heading": "SECTION — A", "questions": [
            {"number": "1", "suffix": "", "marks": "1 Mark",
             "ans": ["(b) Displacement reaction"],
             "blocks": [
                 {"type": "bullet", "label": "Reason:", "text": "Zinc is **more reactive** than copper, so it "
                                                               "displaces copper from CuSO_4 solution."},
                 {"type": "equation", "text": "Zn(s) + CuSO_4(aq) → ZnSO_4(aq) + Cu(s)"},
                 {"type": "bullet", "label": "Why not (a):", "text": "No two compounds exchange ions here."}]},
            {"number": "2", "suffix": " (Main & OR)", "marks": "1 Mark",
             "ans": ["Main: SO_4^{2-} (sulphate ion)", "OR: Cu^{2+} (copper(II) ion)"],
             "blocks": [
                 {"type": "subhead", "text": "Main Question — Sulphate Ion:"},
                 {"type": "bullet", "label": "Charge:", "text": "It carries a charge of 2−, written SO_4^{2-}."},
                 {"type": "or"},
                 {"type": "subhead", "text": "OR Question — Copper Ion:"},
                 {"type": "bullet", "label": "Charge:", "text": "Copper loses two electrons: Cu → Cu^{2+} + 2e^-."}]},
        ]},
        {"heading": "SECTION — B", "questions": [
            {"number": "3", "suffix": "", "marks": "3 Marks",
             "ans": ["v = −37.5 cm; m = −1.5 (real, inverted, magnified)"],
             "blocks": [
                 {"type": "step", "marker": "1.", "label": "Given:", "text": "u = −25 cm, f = −15 cm, h = 4 cm"},
                 {"type": "step", "marker": "2.", "label": "Formula:",
                  "text": "[[MATH_INLINE: \\frac{1}{v} + \\frac{1}{u} = \\frac{1}{f}]]"},
                 {"type": "equation", "text": "[[MATH_BLOCK: \\frac{1}{v} = \\frac{1}{-15} - \\frac{1}{-25} = -\\frac{2}{75}]]"},
                 {"type": "final", "text": "∴ v = −37.5 cm; m = −v/u = −1.5"},
                 {"type": "figure", "id": "f1"}]},
            {"number": "4", "suffix": "", "marks": "3 Marks",
             "ans": ["Acids taste sour and turn blue litmus red; bases taste bitter and turn red litmus blue."],
             "blocks": [
                 {"type": "table", "header": True, "rows": [["Basis", "Acids", "Bases"],
                                                            ["Taste", "Sour", "Bitter"],
                                                            ["Litmus", "Blue → red", "Red → blue"]]},
                 {"type": "text", "text": "Both conduct electricity in water because they give ions (H^+ or OH^-)."}]},
        ]},
    ],
    "figures": {
        "f1": {"kind": "ray", "description": "Concave mirror, object between F and C, image beyond C, real and inverted",
               "labels": ["P", "F", "C", "Object", "Image"], "caption": "Fig. 1: Image formed by a concave mirror",
               "ref": None, "question": "3"},
    },
}
