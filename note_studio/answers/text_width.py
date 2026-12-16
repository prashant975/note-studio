"""How wide text prints in the copy Google Docs prints, so that a formula picture can float exactly
where its place in a line of text is.

Google prints the answer copy's Calibri with the real Calibri widths (the glyph widths in the
CISCE Class 12 Maths copy of 14 Dec 2026 match them to the unit). Its Calibri has the Latin
letters but not −, Greek, ∩, ≠, √, ∴ or ₹: those fall back to Arial or MS PGothic. So the copy
prints every character outside ``CALIBRI_CHARS`` in Cambria Math, whose widths are here too
(measured from the same copy). Google sets sub/superscripts at 60 % of the size.

Widths are in thousandths of the font size. Google kerns pairs (Te, Va), which only makes text
narrower than measured here, so a formula placed after measured text never runs into it."""
from __future__ import annotations

import unicodedata

SCRIPT_SCALE = 0.6

_ASCII = (" !\"#$%&'()*+,-./0123456789:;<=>?@ABCDEFGHIJKLMNOPQRSTUVWXYZ[\\]^_`abcdefghijklmnopqrstuvwxyz{|}~")
_REGULAR = (226, 326, 401, 498, 507, 715, 682, 221, 303, 303, 498, 498, 250, 306, 252, 386,
            507, 507, 507, 507, 507, 507, 507, 507, 507, 507, 268, 268, 498, 498, 498, 463, 894,
            579, 544, 533, 615, 488, 459, 631, 623, 252, 319, 520, 420, 855, 646, 662, 517, 673, 543, 459, 487,
            642, 567, 890, 519, 487, 468, 307, 386, 307, 498, 498, 291,
            479, 525, 423, 525, 498, 305, 471, 525, 229, 239, 455, 229, 799, 525, 527, 525, 525, 349, 391, 335,
            525, 452, 715, 433, 453, 395, 314, 460, 314, 498)
_BOLD = (226, 326, 438, 498, 507, 729, 705, 233, 312, 312, 498, 498, 258, 306, 267, 430,
         507, 507, 507, 507, 507, 507, 507, 507, 507, 507, 276, 276, 498, 498, 498, 463, 898,
         606, 561, 529, 630, 488, 459, 637, 631, 267, 331, 547, 423, 874, 659, 676, 532, 686, 563, 473, 495,
         653, 591, 906, 551, 520, 478, 325, 430, 325, 498, 498, 300,
         494, 537, 418, 537, 503, 316, 474, 537, 246, 255, 480, 246, 813, 537, 538, 537, 537, 355, 399, 347,
         537, 473, 745, 459, 474, 397, 344, 475, 344, 498)
_EXTRA = {" ": 226, "·": 252, "•": 498, "–": 498, "—": 905, "‘": 250, "’": 250, "“": 418, "”": 418,
          "…": 750, "°": 342, "±": 498, "×": 498, "÷": 498, "²": 338, "³": 338, "¹": 338, "¼": 769, "½": 773,
          "¾": 799, "µ": 527, "§": 498, "©": 834, "®": 834, "«": 539, "»": 539, "¬": 498, "¯": 390, "´": 291,
          "¿": 463, "¡": 326, "​": 0, "\t": 0}
CALIBRI = {**dict(zip(_ASCII, _REGULAR)), **_EXTRA}
CALIBRI_BOLD = {**dict(zip(_ASCII, _BOLD)), **_EXTRA, "·": 268, "—": 905, "²": 338, "‘": 258, "’": 258}
# Cambria Math, measured from Google's print (letters, digits and the common symbols; ∫ √ ℝ and the
# Greek letters measured again from the answer copies of 15 Dec 2026: ∫ at 450 put row 47's fractions
# over the words after them).
CAMBRIA_MATH = {
    " ": 220, "&": 688, "'": 237, "(": 415, ")": 415, "+": 747, ",": 205, "-": 332, ".": 205, "/": 490,
    **{d: 554 for d in "0123456789"}, "<": 749, "=": 747, ">": 749, "[": 350, "]": 350, "\\": 490, "{": 387,
    "}": 387, "|": 316, "²": 407, "³": 407, "¹": 407, "·": 283, "×": 714, "÷": 747, "±": 747, "î": 278, "ĵ": 266,
    "Δ": 596, "θ": 547, "λ": 488, "μ": 546, "π": 602, "α": 575, "β": 556, "γ": 500, "δ": 526, "σ": 560,
    "ω": 752, "φ": 713, "ϕ": 708, "ε": 450, "ρ": 533, "τ": 479, "Σ": 620, "Ω": 700, "Φ": 786,
    "→": 838, "←": 838, "↔": 1000, "⇒": 866, "⇐": 866, "⇔": 1000, "⟹": 1300, "∈": 623, "∉": 623, "∞": 851,
    "∩": 681, "∪": 681, "⊥": 663, "−": 747, "≠": 747, "≤": 749, "≥": 749, "≈": 747, "≡": 747, "∴": 600,
    "∵": 600, "√": 658, "∠": 700, "∥": 465, "∝": 700, "∑": 900, "∫": 587, "≪": 892, "≫": 892, "⇌": 839, "∂": 520, "∇": 700, "∀": 600,
    "∃": 550, "⊂": 747, "⊆": 747, "ℝ": 746, "ℕ": 650, "ℤ": 650, "ℚ": 650, "ℂ": 650, "₹": 554, "°": 400,
    "′": 300, "″": 500, "…": 900, "⋯": 900, "∘": 450,
    **{c: 407 for c in "⁰⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾ⁿ₀₁₂₃₄₅₆₇₈₉₊₋₌₍₎ₐₑₒₓᵢⱼₖₗₘₙₚₛₜ"},
    "A": 623, "B": 611, "C": 563, "D": 670, "E": 580, "F": 537, "G": 650, "H": 700, "I": 330, "J": 400,
    "K": 640, "L": 537, "M": 815, "N": 680, "O": 653, "P": 568, "Q": 653, "R": 621, "S": 496, "T": 580,
    "U": 680, "V": 574, "W": 880, "X": 571, "Y": 570, "Z": 560,
    "a": 488, "b": 547, "c": 441, "d": 555, "e": 488, "f": 303, "g": 494, "h": 552, "i": 278, "j": 266,
    "k": 524, "l": 271, "m": 832, "n": 558, "o": 531, "p": 550, "q": 550, "r": 414, "s": 430, "t": 338,
    "u": 552, "v": 500, "w": 750, "x": 483, "y": 504, "z": 455,
}
_CAMBRIA_DEFAULT = 820          # a symbol not measured: wider than most, so nothing runs into it
_CALIBRI_EXTRA_CHARS = set(_EXTRA) - {"​", "\t"}


def calibri_has(char: str) -> bool:
    """Does Google's Calibri print ``char``? (ASCII, Latin-1, the Latin letters with accents and the
    common punctuation.)"""
    code = ord(char)
    return (0x20 <= code <= 0x7E or 0xA0 <= code <= 0x17F or char in _CALIBRI_EXTRA_CHARS) \
        and code not in (0xD7, 0xF7)                       # × ÷ print in Cambria Math with the maths


def font_runs(text: str) -> list[tuple[str, bool]]:
    """``text`` cut into (piece, in Cambria Math?) for the copy Google prints. Devanagari, combining
    marks and invisible characters stay with the piece before them."""
    out: list[tuple[str, bool]] = []
    for char in text:
        joins = unicodedata.combining(char) or char in "​‌‍⁠" or 0x0900 <= ord(char) <= 0x097F
        cambria = out[-1][1] if (joins and out) else (not calibri_has(char) and not char.isspace()
                                                         and not 0x0900 <= ord(char) <= 0x097F)
        if out and out[-1][1] == cambria:
            out[-1] = (out[-1][0] + char, cambria)
        else:
            out.append((char, cambria))
    return out


def char_width(char: str, *, bold: bool = False, cambria: bool = False) -> float:
    """One character's width in thousandths of the size."""
    if unicodedata.combining(char) or char in "​‌‍⁠":
        return 0.0
    if cambria:
        found = CAMBRIA_MATH.get(char)
        if found is None:
            base = unicodedata.normalize("NFD", char)[0]
            found = CAMBRIA_MATH.get(base, _CAMBRIA_DEFAULT)
        return found * (1.03 if bold else 1.0)              # Google draws its bold a little wider
    table = CALIBRI_BOLD if bold else CALIBRI
    found = table.get(char)
    if found is None:
        base = unicodedata.normalize("NFD", char)[0]
        found = table.get(base)
    return float(found if found is not None else _CAMBRIA_DEFAULT)


def width(text: str, size: float, *, bold: bool = False, script: str = "") -> float:
    """How wide ``text`` prints, in points, each character in the font the copy prints it in."""
    scale = size * (SCRIPT_SCALE if script else 1.0) / 1000.0
    total = 0.0
    for piece, cambria in font_runs(text):
        total += sum(char_width(char, bold=bold, cambria=cambria) for char in piece)
    return total * scale
