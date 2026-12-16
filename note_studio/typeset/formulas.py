"""Formulas as LaTeX draws them: Computer Modern through matplotlib's mathtext
(no TeX needed), as a transparent PNG with its size in points and its depth
below the baseline, so it sits on the line like the text around it."""
from __future__ import annotations

import io
import os
import re
import tempfile
import threading
from dataclasses import dataclass
from functools import lru_cache

from . import latex_blocks

os.environ.setdefault("MPLCONFIGDIR", os.path.join(tempfile.gettempdir(), "mplcache"))

DPI = 600
_LOCK = threading.RLock()
_DISPLAY_FRAC = re.compile(r"\\frac(?=\s*\{)")
# Mathtext sets "a=b" and "a+b" with almost no space; TeX puts a thick space round
# a relation and a medium one round a binary operator, but none inside a script
# or a \mathrm{} word, and none round a sign ("-x", "(-1)").
RELATIONS = {"=", "<", ">", r"\leq", r"\geq", r"\le", r"\ge", r"\neq", r"\ne", r"\approx", r"\equiv", r"\sim",
             r"\simeq", r"\propto", r"\to", r"\rightarrow", r"\leftarrow", r"\Rightarrow", r"\Leftarrow",
             r"\leftrightarrow", r"\Leftrightarrow", r"\rightleftharpoons", r"\longrightarrow", r"\mapsto"}
BINARY = {"+", "-", r"\times", r"\cdot", r"\pm", r"\mp", r"\div", r"\cup", r"\cap"}
_WORDS = {r"\text", r"\textrm", r"\textbf", r"\textit", r"\operatorname", r"\mbox"}      # text, not maths
_OPERAND_END = (")", "]", "}", "|", "!", "'", ".")
_FRACTIONS = {r"\frac", r"\dfrac", r"\tfrac"}
_LATEX_TOKEN = re.compile(r"\\[A-Za-z]+|\\.|.", re.S)


# Short names mathtext does not know, and the names it does.
_ALIASES = {"ge": r"\geq", "le": r"\leq", "land": r"\wedge", "lor": r"\vee", "iff": r"\;\Longleftrightarrow\;",
            "implies": r"\;\Longrightarrow\;", "impliedby": r"\;\Longleftarrow\;", "gets": r"\leftarrow",
            "lnot": r"\neg", "dfrac": r"\dfrac", "tfrac": r"\frac", "cosec": r"\mathrm{cosec}\,"}
_ALIAS = re.compile(r"\\(" + "|".join(sorted(_ALIASES, key=len, reverse=True)) + r")(?![A-Za-z])")


class FormulaError(ValueError):
    """Mathtext cannot draw this LaTeX."""


@dataclass(frozen=True)
class Formula:
    png: bytes
    width: float        # points
    height: float       # points, above and below the baseline
    depth: float        # points below the baseline

    @property
    def ascent(self) -> float:
        return self.height - self.depth


def _matplotlib_lock():
    """matplotlib's fonts are shared by the whole process: draw while holding the
    hand-drawn notes engine's own lock, so a sheet run never draws at the same time."""
    try:
        from notesbot import math_render

        return getattr(math_render, "_lock", _LOCK)
    except Exception:           # the engine is not on the path (a bare render)
        return _LOCK


def _normalized(latex: str) -> str:
    """The hand-drawn engine's clean-up of model-written LaTeX (Unicode Greek,
    unsupported commands); unchanged when that engine is not here."""
    try:
        from notesbot.math_render import normalize_latex

        return normalize_latex(latex)
    except Exception:
        return latex


def spaced(latex: str, display: bool = False) -> str:
    r"""TeX's spacing round relations (\;) and binary operators (\>) at text level."""
    out: list[str] = []
    groups: list[bool] = []            # for each open brace: was spacing allowed outside it?
    allowed = True
    fractions: list[list[int]] = []    # [depth, parts still to come] of each fraction being read
    previous = ""                      # the last token that was not a space
    for token in _LATEX_TOKEN.findall(latex):
        written = token
        if token == "{":
            part = bool(fractions) and fractions[-1][0] == len(groups) and fractions[-1][1] > 0
            groups.append(allowed)
            if previous in ("^", "_") or previous in _WORDS:
                allowed = False
            elif part:
                fractions[-1][1] -= 1
                allowed = allowed and display          # an inline fraction's parts are script size
        elif token == "}":
            allowed = groups.pop() if groups else True
            while fractions and fractions[-1][1] == 0 and fractions[-1][0] == len(groups):
                fractions.pop()
        elif token in _FRACTIONS:
            fractions.append([len(groups), 2])
        elif allowed and token in RELATIONS:
            written = rf"\;{token}\;"
        elif allowed and token in BINARY and _is_operand(previous):
            written = rf"\>{token}\>"
        elif allowed and token == ",":
            written = r",\,"
        out.append(written)
        if not token.isspace():
            previous = token
    return "".join(out)


def _is_operand(token: str) -> bool:
    """Is a binary operator after this token (and not a sign)?"""
    if token.isalnum() or token in _OPERAND_END:
        return True
    return token.startswith("\\") and len(token) > 2 and token not in RELATIONS | BINARY | _FRACTIONS \
        and token not in (r"\left", r"\right", r"\quad", r"\qquad")


def render(latex: str, size: float, *, display: bool = False) -> Formula:
    """One formula, as written or after the clean-up. Raises FormulaError."""
    source = " ".join(str(latex or "").split())
    if not source:
        raise FormulaError("empty formula")
    if latex_blocks.has_blocks(source):
        return _composed(source, round(float(size), 2), bool(display))
    if display:
        source = _DISPLAY_FRAC.sub(r"\\dfrac", source)
    tried = [spaced(source, display), source]
    if _normalized(source) != source:
        tried.append(spaced(_normalized(source), display))
    aliased = _ALIAS.sub(lambda m: _ALIASES[m.group(1)], source)
    if aliased != source:
        tried.append(spaced(aliased, display))
    for text in dict.fromkeys(tried):
        try:
            return _render(text, round(float(size), 2))
        except Exception:
            continue
    raise FormulaError(source[:80])


@lru_cache(maxsize=4096)
def _render(text: str, size: float) -> Formula:
    import matplotlib

    matplotlib.use("Agg")
    import numpy as np
    from matplotlib.font_manager import FontProperties
    from matplotlib.mathtext import MathTextParser
    from PIL import Image

    with _matplotlib_lock():
        parsed = MathTextParser("agg").parse(f"${text}$", dpi=DPI, prop=FontProperties(size=size, math_fontfamily="cm"))
        alpha = np.array(parsed.image, dtype=np.uint8)
    if not alpha.size or not alpha.any():
        raise FormulaError("nothing drawn")
    rgba = np.zeros((*alpha.shape, 4), dtype=np.uint8)
    rgba[..., 3] = alpha
    out = io.BytesIO()
    Image.fromarray(rgba, "RGBA").save(out, format="PNG", optimize=True)
    scale = 72.0 / DPI
    return Formula(out.getvalue(), alpha.shape[1] * scale, alpha.shape[0] * scale, float(parsed.depth) * scale)


# --------------------------------------------------------------------------- matrices and cases
# Mathtext has no \begin{…matrix}: each block is drawn as a grid of its cells (each cell drawn by
# mathtext in text style, as LaTeX sets matrix cells), its delimiters drawn as lines, and the plain
# pieces round it drawn as they are, all on one baseline (the user, 14 Dec 2026: determinants and
# matrices printed as "b−c & c−a & a−b \ …").
_BOLD_WRAP = re.compile(r"^\\mathbf\s*\{")
_SCRIPT_LEAD = re.compile(r"^\s*([\^_])\s*(\{(?:[^{}]|\{[^{}]*\})*\}|\\[A-Za-z]+|[^\s{}\\])")
_SIZED = re.compile(r"\\(?:left|right|[bB]igg?[lr]?)\s*(\\[{}|]|\\[A-Za-z]+|[()\[\]|./])")
_SIZED_CHARS = {r"\{": r"\{", r"\}": r"\}", r"\|": r"\|", ".": "", r"\lbrace": r"\{", r"\rbrace": r"\}",
                r"\vert": "|", r"\lvert": "|", r"\rvert": "|", r"\Vert": r"\|", r"\langle": r"\langle",
                r"\rangle": r"\rangle"}
AXIS_EM = 0.25                      # the maths axis (fraction bar, centre of a matrix) above the baseline
_ROW_ASCENT_EM, _ROW_DEPTH_EM, _ROW_GAP_EM = 0.80, 0.36, 0.12
_COLUMN_GAP_EM = {"c": 0.9, "l": 1.0, "r": 1.0}
_DELIMITER_EM = {"(": 0.40, ")": 0.40, "[": 0.34, "]": 0.34, "|": 0.22, "‖": 0.36, "{": 0.50, "}": 0.50}


@dataclass
class _Part:
    alpha: "object"                 # numpy uint8 array, ink 255
    ascent: int                     # pixels above the baseline
    block: bool = False
    text: str = ""                  # the LaTeX of a plain piece


def _px(points: float) -> int:
    return int(round(points * DPI / 72.0))


def _alpha_of(formula: Formula):
    import numpy as np
    from PIL import Image

    with Image.open(io.BytesIO(formula.png)) as image:
        return np.array(image.convert("RGBA").getchannel("A"), dtype=np.uint8)


def _bold_group(source: str) -> tuple[str, bool]:
    """(the LaTeX inside one \\mathbf{…} that wraps all of it, True), else (the LaTeX, False)."""
    found = _BOLD_WRAP.match(source)
    if not found:
        return source, False
    depth, index = 1, found.end()
    while index < len(source) and depth:
        if source[index] == "\\":
            index += 2
            continue
        depth += {"{": 1, "}": -1}.get(source[index], 0)
        index += 1
    if depth == 0 and not source[index:].strip():
        return source[found.end():index - 1], True
    return source, False


def _plain_part(latex: str, size: float, display: bool, bold: bool) -> _Part | None:
    if not latex.strip():
        return None
    tries = [latex, _SIZED.sub(lambda m: _SIZED_CHARS.get(m.group(1), m.group(1)), latex)]
    for text in dict.fromkeys(tries):
        if not text.strip():
            return None
        try:
            made = render(rf"\mathbf{{{text}}}" if bold else text, size, display=display)
        except FormulaError:
            continue
        return _Part(_alpha_of(made), _px(made.ascent), text=latex.strip())
    raise FormulaError(latex[:80])


def _cell(latex: str, size: float, bold: bool) -> _Part | None:
    return _plain_part(latex, size, False, bold) if latex.strip() else None


def _stroke(size: float, bold: bool) -> int:
    return max(2, _px(size * (0.085 if bold else 0.055)))


def _curve(draw, points, width: int) -> None:
    draw.line(points, fill=255, width=width, joint="curve")
    radius = width / 2
    for x, y in (points[0], points[-1]):
        draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=255)


def _bezier(start, control, end, steps: int = 24) -> list[tuple[float, float]]:
    return [((1 - t) ** 2 * start[0] + 2 * (1 - t) * t * control[0] + t ** 2 * end[0],
             (1 - t) ** 2 * start[1] + 2 * (1 - t) * t * control[1] + t ** 2 * end[1])
            for t in (i / steps for i in range(steps + 1))]


def _delimiter(char: str, height: int, size: float, bold: bool, *, closing: bool):
    """A delimiter ``height`` pixels tall, as an alpha array (None for no delimiter)."""
    import numpy as np
    from PIL import Image, ImageDraw

    if not char:
        return None
    width = max(4, _px(size * _DELIMITER_EM.get(char, 0.4)))
    stroke = _stroke(size, bold)
    image = Image.new("L", (width, height), 0)
    draw = ImageDraw.Draw(image)
    pad = stroke
    top, bottom, middle = pad, height - pad, height / 2
    if char == "|":
        x = width / 2
        _curve(draw, [(x, top), (x, bottom)], stroke)
    elif char == "‖":
        for x in (width * 0.3, width * 0.7):
            _curve(draw, [(x, top), (x, bottom)], stroke)
    elif char in "[]":
        inner, outer = (width - pad, pad) if char == "[" else (pad, width - pad)
        _curve(draw, [(inner, top), (outer, top), (outer, bottom), (inner, bottom)], stroke)
    elif char in "()":
        tip, bulge = (width - pad, pad) if char == "(" else (pad, width - pad)
        control = bulge - (tip - bulge) * 0.55
        _curve(draw, _bezier((tip, top), (control, middle), (tip, bottom)), stroke)
    elif char in "{}":
        tip, stem, cusp = (width - pad, width / 2, pad) if char == "{" else (pad, width / 2, width - pad)
        reach = min((bottom - top) * 0.12, width * 1.2)
        upper = (_bezier((tip, top), (stem, top), (stem, top + reach)) +
                 [(stem, middle - reach)] + _bezier((stem, middle - reach), (stem, middle), (cusp, middle)))
        lower = [(x, height - y) for x, y in upper]
        _curve(draw, upper, stroke)
        _curve(draw, lower, stroke)
    return np.array(image, dtype=np.uint8)


def _block_part(block: latex_blocks.Block, size: float, bold: bool) -> _Part:
    import numpy as np

    em = _px(size)
    cells = [[_cell(cell, size, bold) for cell in row] for row in block.rows]
    columns = max((len(row) for row in cells), default=0)
    if not columns:
        raise FormulaError("an empty block")
    widths = [max((row[c].alpha.shape[1] for row in cells if c < len(row) and row[c] is not None), default=0)
              for c in range(columns)]
    rows = []
    for row in cells:
        drawn = [cell for cell in row if cell is not None]
        ascent = max([round(_ROW_ASCENT_EM * em)] + [cell.ascent for cell in drawn])
        depth = max([round(_ROW_DEPTH_EM * em)] + [cell.alpha.shape[0] - cell.ascent for cell in drawn])
        rows.append((ascent, depth))
    gap = round(_ROW_GAP_EM * em)
    height = sum(a + d for a, d in rows) + gap * (len(rows) - 1)
    aligned = block.env in ("aligned", "align", "align*", "alignedat", "split", "eqnarray", "eqnarray*")
    column_gaps = []
    for c in range(columns - 1):
        if aligned:
            column_gaps.append(0 if c % 2 == 0 else round(1.0 * em))
        else:
            column_gaps.append(round(_COLUMN_GAP_EM.get(block.align(c), 0.9) * em))
    grid_width = sum(widths) + sum(column_gaps)
    grid = np.zeros((height, max(1, grid_width)), dtype=np.uint8)
    y = 0
    for row, (ascent, depth) in zip(cells, rows):
        x = 0
        for c in range(columns):
            cell = row[c] if c < len(row) else None
            if cell is not None:
                align = block.align(c) if not aligned else ("r" if c % 2 == 0 else "l")
                room = widths[c] - cell.alpha.shape[1]
                left = x + (room if align == "r" else room // 2 if align == "c" else 0)
                top = y + ascent - cell.ascent
                h, w = cell.alpha.shape
                np.maximum(grid[top:top + h, left:left + w], cell.alpha, out=grid[top:top + h, left:left + w])
            x += widths[c] + (column_gaps[c] if c < len(column_gaps) else 0)
        y += ascent + depth + gap
    tall = height + round(0.2 * em)
    opening = _delimiter(block.opening, tall, size, bold, closing=False)
    closing = _delimiter(block.closing, tall, size, bold, closing=True)
    space = round(0.2 * em)
    pieces = [p for p in (opening, None if opening is None else np.zeros((tall, space), np.uint8)) if p is not None]
    framed = np.zeros((tall, grid.shape[1]), dtype=np.uint8)
    framed[(tall - height) // 2:(tall - height) // 2 + height, :] = grid
    pieces.append(framed)
    if closing is not None:
        pieces += [np.zeros((tall, space), np.uint8), closing]
    alpha = np.concatenate(pieces, axis=1)
    axis = round(AXIS_EM * em)
    return _Part(alpha, tall // 2 + axis, block=True)


def _scripted(part: _Part, script: str, mark: str, size: float, bold: bool) -> _Part:
    """A block with ^{…} or _{…} after it (a transpose, an inverse): the script by its corner."""
    import numpy as np

    inner = script[1:-1] if script.startswith("{") else script
    small = _plain_part(inner, round(size * 0.7, 2), False, bold)
    if small is None:
        return part
    h, w = part.alpha.shape
    sh, sw = small.alpha.shape
    lift = round(0.1 * _px(size))
    if mark == "^":
        top = -lift
        new_top = min(0, top)
        canvas = np.zeros((max(h, top + sh) - new_top, w + sw), dtype=np.uint8)
        canvas[-new_top:-new_top + h, :w] = part.alpha
        canvas[top - new_top:top - new_top + sh, w:] = np.maximum(canvas[top - new_top:top - new_top + sh, w:], small.alpha)
        return _Part(canvas, part.ascent - new_top, block=True)
    top = h - sh + lift
    canvas = np.zeros((max(h, top + sh), w + sw), dtype=np.uint8)
    canvas[:h, :w] = part.alpha
    canvas[top:top + sh, w:] = np.maximum(canvas[top:top + sh, w:], small.alpha)
    return _Part(canvas, part.ascent, block=True)


_RELATION_END = re.compile(r"(?:[=<>]|\\(?:leq?|geq?|neq?|approx|equiv|sim|to|[Rr]ightarrow|Longrightarrow|"
                           r"implies|iff|Leftrightarrow|cdot|times))\s*$")
_RELATION_START = re.compile(r"^\s*(?:[=<>]|\\(?:leq?|geq?|neq?|approx|equiv|sim|to|[Rr]ightarrow|Longrightarrow|"
                             r"implies|iff|Leftrightarrow|cdot|times)(?![A-Za-z]))")


def _gap_em(left: _Part, right: _Part) -> float:
    """The space between two parts: a relation's thick space beside a block, else a thin one."""
    if (left.block and _RELATION_START.match(right.text)) or (right.block and _RELATION_END.search(left.text)):
        return 0.3
    return 0.17


@lru_cache(maxsize=512)
def _composed(source: str, size: float, display: bool) -> Formula:
    import numpy as np
    from PIL import Image

    inner, bold = _bold_group(source)
    parts: list[_Part] = []
    for piece in latex_blocks.split(inner):
        if isinstance(piece, latex_blocks.Block):
            parts.append(_block_part(piece, size, bold))
            continue
        text = piece
        while parts and parts[-1].block:
            script = _SCRIPT_LEAD.match(text)
            if not script:
                break
            parts[-1] = _scripted(parts[-1], script.group(2), script.group(1), size, bold)
            text = text[script.end():]
        made = _plain_part(text, size, display, bold)
        if made is not None:
            parts.append(made)
    if not parts:
        raise FormulaError("nothing drawn")
    gaps = [round(_gap_em(left, right) * _px(size)) for left, right in zip(parts, parts[1:])] + [0]
    ascent = max(part.ascent for part in parts)
    depth = max(part.alpha.shape[0] - part.ascent for part in parts)
    width = sum(part.alpha.shape[1] for part in parts) + sum(gaps)
    canvas = np.zeros((ascent + depth, width), dtype=np.uint8)
    x = 0
    for part, gap in zip(parts, gaps):
        h, w = part.alpha.shape
        top = ascent - part.ascent
        np.maximum(canvas[top:top + h, x:x + w], part.alpha, out=canvas[top:top + h, x:x + w])
        x += w + gap
    rgba = np.zeros((*canvas.shape, 4), dtype=np.uint8)
    rgba[..., 3] = canvas
    out = io.BytesIO()
    Image.fromarray(rgba, "RGBA").save(out, format="PNG", optimize=True)
    scale = 72.0 / DPI
    return Formula(out.getvalue(), width * scale, canvas.shape[0] * scale, depth * scale)
