"""Matrices, determinants and cases in model-written LaTeX (\\begin{vmatrix} … \\end{vmatrix}).

Neither matplotlib's mathtext (the formula pictures) nor the hand-drawn engine's equation_kit
(the Word equations) knows these environments: the answer copy printed them as raw text,
"Δ = b−c & c−a & a−b \\ c−a & …" (the user, 14 Dec 2026, a CISCE Class 12 Maths copy).
``split`` cuts a formula into its plain LaTeX and its blocks, each block with its delimiters,
rows and cells, so each printer can draw the grid itself."""
from __future__ import annotations

import re
from dataclasses import dataclass

# environment -> (opening delimiter, closing delimiter, default column alignment)
ENVIRONMENTS = {
    "matrix": ("", "", "c"), "pmatrix": ("(", ")", "c"), "bmatrix": ("[", "]", "c"),
    "Bmatrix": ("{", "}", "c"), "vmatrix": ("|", "|", "c"), "Vmatrix": ("‖", "‖", "c"),
    "smallmatrix": ("", "", "c"), "array": ("", "", "c"), "cases": ("{", "", "l"),
    "dcases": ("{", "", "l"), "rcases": ("", "}", "l"), "aligned": ("", "", "rl"), "align": ("", "", "rl"),
    "align*": ("", "", "rl"), "alignedat": ("", "", "rl"), "gathered": ("", "", "c"), "gather": ("", "", "c"),
    "gather*": ("", "", "c"), "split": ("", "", "rl"), "eqnarray": ("", "", "rcl"), "eqnarray*": ("", "", "rcl"),
}
_NAMES = "|".join(re.escape(name) for name in sorted(ENVIRONMENTS, key=len, reverse=True))
_BEGIN = re.compile(r"\\begin\s*\{(" + _NAMES + r")\}")
_DELIMITERS = {"(": "(", ")": ")", "[": "[", "]": "]", r"\{": "{", r"\}": "}", r"\lbrace": "{", r"\rbrace": "}",
               "|": "|", r"\vert": "|", r"\lvert": "|", r"\rvert": "|", r"\|": "‖", r"\Vert": "‖", r"\lVert": "‖",
               r"\rVert": "‖", r"\lbrack": "[", r"\rbrack": "]", ".": ""}
_LEFT_BEFORE = re.compile(r"\\left\s*(\\[A-Za-z]+|\\[{}|]|[()\[\]|.])\s*$")
_RIGHT_AFTER = re.compile(r"^\s*\\right\s*(\\[A-Za-z]+|\\[{}|]|[()\[\]|.])")
_ROW_RULE = re.compile(r"\\(?:hline|midrule|toprule|bottomrule|cline\s*\{[^}]*\})")
_ROW_SPACE = re.compile(r"^\s*\[\s*-?\d*\.?\d+\s*(?:pt|em|ex|mm|cm)\s*\]")      # "\\[2pt]"


@dataclass(frozen=True)
class Block:
    env: str
    opening: str                     # "(", "[", "|", "‖", "{" or ""
    closing: str
    rows: tuple[tuple[str, ...], ...]
    aligns: str                      # one of l / c / r per column (repeated when short)

    @property
    def columns(self) -> int:
        return max((len(row) for row in self.rows), default=0)

    def align(self, column: int) -> str:
        return self.aligns[column % len(self.aligns)] if self.aligns else "c"


def has_blocks(latex: str) -> bool:
    return bool(_BEGIN.search(str(latex or "")))


def _group_end(text: str, start: int) -> int:
    """The index just past the {…} group that opens at ``start``."""
    depth = 0
    index = start
    while index < len(text):
        char = text[index]
        if char == "\\":
            index += 2
            continue
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return index + 1
        index += 1
    return len(text)


def _environment_end(text: str, name: str, start: int) -> tuple[int, int] | None:
    """(where \\end{name} starts, where it ends), counting nested environments of the same name."""
    pattern = re.compile(r"\\(begin|end)\s*\{" + re.escape(name) + r"\}")
    depth = 1
    for found in pattern.finditer(text, start):
        depth += 1 if found.group(1) == "begin" else -1
        if depth == 0:
            return found.start(), found.end()
    return None


def _split_top(text: str, separator: str) -> list[str]:
    """``text`` cut at ``separator`` ("&" or "\\\\") where it is not inside braces or a nested
    environment."""
    parts, depth, nested, current, index = [], 0, 0, [], 0
    while index < len(text):
        if text.startswith("\\begin", index):
            nested += 1
        elif text.startswith("\\end", index):
            nested -= 1
        if separator == "\\\\" and text.startswith("\\\\", index) and depth == 0 and nested == 0:
            parts.append("".join(current))
            current = []
            index += 2
            continue
        char = text[index]
        if char == "\\" and separator == "&" and index + 1 < len(text):
            current.append(text[index:index + 2])          # "\&" stays a character
            index += 2
            continue
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
        if separator == "&" and char == "&" and depth == 0 and nested == 0:
            parts.append("".join(current))
            current = []
            index += 1
            continue
        current.append(char)
        index += 1
    parts.append("".join(current))
    return parts


def _rows(body: str) -> tuple[tuple[str, ...], ...]:
    body = _ROW_RULE.sub(" ", body)
    rows = [_ROW_SPACE.sub("", row, count=1) for row in _split_top(body, "\\\\")]
    while rows and not rows[-1].strip():                  # a closing "\\" adds no row
        rows.pop()
    return tuple(tuple(cell.strip() for cell in _split_top(row, "&")) for row in rows)


def split(latex: str) -> list[str | Block]:
    """The formula as plain LaTeX pieces and Blocks, in order. A \\left( … \\right) round a plain
    matrix becomes that block's delimiters."""
    text = str(latex or "")
    out: list[str | Block] = []
    pos = 0
    while True:
        found = _BEGIN.search(text, pos)
        if not found:
            break
        name = found.group(1)
        body_start = found.end()
        aligns = ENVIRONMENTS[name][2]
        if name in ("array", "alignedat") and text[body_start:body_start + 1].lstrip() == "{":
            spec_start = text.index("{", body_start)
            spec_end = _group_end(text, spec_start)
            spec = text[spec_start + 1:spec_end - 1]
            if name == "array":
                aligns = "".join(c for c in spec if c in "lcr") or "c"
            body_start = spec_end
        ending = _environment_end(text, name, body_start)
        if ending is None:
            break
        opening, closing = ENVIRONMENTS[name][:2]
        before = text[pos:found.start()]
        after_start = ending[1]
        left = _LEFT_BEFORE.search(before)
        right = _RIGHT_AFTER.match(text[after_start:]) if left else None      # "^" holds at a string's start
        if left and right and not opening and not closing:
            opening, closing = _DELIMITERS.get(left.group(1), ""), _DELIMITERS.get(right.group(1), "")
            before = before[:left.start()]
            after_start += right.end()
        if before:
            out.append(before)
        out.append(Block(name, opening, closing, _rows(text[body_start:ending[0]]), aligns))
        pos = after_start
    if text[pos:]:
        out.append(text[pos:])
    return out


_TEXT_BRACE = {"{": "\\{", "}": "\\}"}


def as_text(latex: str) -> str:
    """Each block written on one line, rows apart by ";" and cells by ",": "[2, 3; 1, 2]",
    "|b − c, c − a; …|" (the last resort when a block cannot be drawn)."""
    pieces = []
    for piece in split(latex):
        if isinstance(piece, str):
            pieces.append(piece)
            continue
        rows = "; ".join(", ".join(cell.rstrip(", ") for cell in row) for row in piece.rows)
        opening, closing = (_TEXT_BRACE.get(d, d) for d in (piece.opening, piece.closing))
        pieces.append(f" {opening}{rows}{closing} ")
    return "".join(pieces)
