"""Chemical equations: are the atoms and the charges the same on both sides? (pure Python)

checks.py asks balance() about every equation line of a copy. The steps:

    1 tidy      Unicode sub/superscripts (H₂O, Cu²⁺) become the INLINE MARKUP (H_2O, Cu^{2+});
                a maths tag is unwrapped when its LaTeX is plain chemistry
    2 arrow     exactly one arrow: → ⇌ = -> or a condition arrow "—(Heat)→"
    3 notes     state symbols (s) (l) (g) (aq), ↑ ↓ and word notes such as "[Heat]" or
                "(dil.)" are left out, and so is an energy term ("+ Heat", "+ Light energy")
    4 terms     each side split at "+" (never a charge's +); each term is a coefficient
                (2, ½, 1½, 3/2, 0.5) and a formula: elements, (groups) and [groups] with
                counts, hydrates (CuSO_4·5H_2O), a charge (Cu^{2+}, SO_4^{2-}, Na^+, e^-)
    5 compare   atoms by element and the total charge, left against right

Anything it cannot read (a word equation, a nuclear equation, maths) is (None, ""): not judged.
"""
from __future__ import annotations

import re
from fractions import Fraction

ELEMENTS = frozenset("""
H He Li Be B C N O F Ne Na Mg Al Si P S Cl Ar K Ca Sc Ti V Cr Mn Fe Co Ni Cu Zn Ga Ge As Se Br Kr
Rb Sr Y Zr Nb Mo Tc Ru Rh Pd Ag Cd In Sn Sb Te I Xe Cs Ba La Ce Pr Nd Pm Sm Eu Gd Tb Dy Ho Er Tm Yb
Lu Hf Ta W Re Os Ir Pt Au Hg Tl Pb Bi Po At Rn Fr Ra Ac Th Pa U Np Pu Am Cm Bk Cf Es Fm Md No Lr Rf
Db Sg Bh Hs Mt Ds Rg Cn Nh Fl Mc Lv Ts Og""".split())
ENERGY_WORDS = frozenset({"heat", "energy", "light", "sunlight", "electricity", "electric", "electrical",
                          "current", "sound"})
HYDRATE_DOTS = "·⋅∙•*"

_SUB_DIGITS = str.maketrans("₀₁₂₃₄₅₆₇₈₉", "0123456789")
_SUP_SIGNS = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻", "0123456789+-")
_SUB_RUN = re.compile(r"[₀-₉]+")
_SUP_RUN = re.compile(r"[⁰¹²³⁴-⁹⁺⁻]+")
_MATH = re.compile(r"\[\[MATH_(?:INLINE|BLOCK)\s*:\s*(.*?)\]\]", re.S)
_LATEX = ((re.compile(r"\\xrightarrow\s*(?:\[[^\]]*\])?\s*\{([^{}]*)\}"), r"—(\1)→"),
          (re.compile(r"\\(?:long)?rightarrow|\\to(?![A-Za-z])"), "→"),
          (re.compile(r"\\(?:rightleftharpoons|leftrightharpoons|rightleftarrows)"), "⇌"),
          (re.compile(r"\\(?:mathrm|text|textrm|mathbf|rm)\s*\{([^{}]*)\}"), r"\1"),
          (re.compile(r"\\(?:uparrow|downarrow)"), ""),
          (re.compile(r"\\cdot"), "·"),
          (re.compile(r"\\[,;:! ]|~"), " "))
_COND_ARROW = re.compile(r"(?<!\^)[—–-]+\s*\((?:[^()]|\([^()]*\))*\)\s*[—–-]*\s*(→|⟶|->|⇌)")
_ARROW = re.compile(r"⇌|⇄|⇋|⇆|⟷|↔|<=>|<->|[—–]*\s*(?:→|⟶)|-+>|(?<![<>=!])=(?![=>])")
_STATE = re.compile(r"\((?:s|l|g|aq|aq\.|ppt)\)")
_GROUP = re.compile(r"[\[(]([^\[\]()]*)[\])]")
_NOTE_MARKS = re.compile(r"[↑↓⇡⇣]")
_COEF = re.compile(r"\s*(\d+/\d+|\d*½|\d+(?:\.\d+)?)?\s*")
_COUNT = re.compile(r"_(?:\{(\d+)\}|(\d+))|(\d+)")
_CHARGE = re.compile(r"\^(?:\{(\d*)([+-])\}|\{([+-])(\d*)\}|(\d*)([+-]))")
_MARKED_END = re.compile(r"_\{?\d+\}?$")


class _Unreadable(ValueError):
    """Not an equation this module can judge."""


# --------------------------------------------------------------------------- 1 tidy
def _markup(text: str) -> str:
    """Unicode scripts and minus signs -> the INLINE MARKUP the rest reads."""
    text = _SUB_RUN.sub(lambda m: "_{" + m.group(0).translate(_SUB_DIGITS) + "}", text)
    text = _SUP_RUN.sub(lambda m: "^{" + m.group(0).translate(_SUP_SIGNS) + "}", text)
    return text.replace("−", "-").replace("**", "")


def _unwrap_maths(text: str) -> str:
    """A maths tag's LaTeX as plain chemistry; _Unreadable when other LaTeX is left."""
    def plain(found):
        latex = found.group(1)
        for pattern, replacement in _LATEX:
            latex = pattern.sub(replacement, latex)
        if "\\" in latex:
            raise _Unreadable(latex)
        return latex
    return _MATH.sub(plain, text)


# --------------------------------------------------------------------------- 2-3 arrow and notes
def _sides(text: str) -> tuple[str, str]:
    text = _STATE.sub("", text)                 # first: "OH^-(aq) →" is not a condition arrow
    text = _COND_ARROW.sub(lambda m: " ⇌ " if m.group(1) == "⇌" else " → ", text)
    pieces = _ARROW.split(text)
    if len(pieces) != 2:
        raise _Unreadable(text)
    return pieces[0], pieces[1]


def _is_note(inside: str) -> bool:
    """A bracket that holds words (Heat, dil., reddish brown), not a formula group ((OH), [O])."""
    return bool(re.search(r"\s|[a-z]{2,}", inside)) or not re.search(r"[A-Z]", inside)


def _without_notes(side: str) -> str:
    side = _NOTE_MARKS.sub("", _STATE.sub("", side))
    while True:
        changed = _GROUP.sub(lambda m: " " if _is_note(m.group(1)) else m.group(0), side)
        if changed == side:
            return side.strip().rstrip(".;,").strip()
        side = changed


# --------------------------------------------------------------------------- 4 terms
def _split_terms(side: str) -> list[str]:
    """The terms of one side: split at "+", never at a charge's "+"."""
    protected = re.sub(r"\^\{[^{}]*\}|\^\d*[+-]", lambda m: m.group(0).replace("+", "\x01"), side)
    if re.search(r"\s\+\s", protected):
        parts = re.split(r"\s+\+\s+", protected)
    else:
        parts = protected.split("+")
    terms = [p.replace("\x01", "+").strip() for p in parts]
    if not terms or any(not t for t in terms):
        raise _Unreadable(side)
    return terms


def _number(text: str) -> Fraction:
    if "/" in text:
        top, bottom = text.split("/")
        return Fraction(int(top), int(bottom))
    if text.endswith("½"):
        return Fraction(int(text[:-1] or 0)) + Fraction(1, 2)
    return Fraction(text)


def _add(total: dict, part: dict, times) -> None:
    for element, count in part.items():
        total[element] = total.get(element, 0) + count * times


class _Reader:
    """One formula, read left to right."""

    def __init__(self, text: str):
        self.text, self.pos = text, 0

    def peek(self) -> str:
        """The next character; "\\0" at the end (never "", which is "in" every string)."""
        return self.text[self.pos] if self.pos < len(self.text) else "\0"

    def count(self) -> int:
        found = _COUNT.match(self.text, self.pos)
        if not found:
            if self.peek() == "_":
                raise _Unreadable(self.text)
            return 1
        self.pos = found.end()
        return int(next(g for g in found.groups() if g is not None))

    def element(self) -> str:
        two = self.text[self.pos:self.pos + 2]
        if len(two) == 2 and two[1].islower():
            if two not in ELEMENTS:
                raise _Unreadable(self.text)
            self.pos += 2
            return two
        if self.peek() not in ELEMENTS:
            raise _Unreadable(self.text)
        self.pos += 1
        return self.text[self.pos - 1]

    def sequence(self) -> dict:
        atoms: dict = {}
        while True:
            char = self.peek()
            if char.isascii() and char.isupper():
                symbol = self.element()
                _add(atoms, {symbol: 1}, self.count())
            elif char in "([":
                close = ")" if char == "(" else "]"
                self.pos += 1
                inner = self.sequence()
                if self.peek() != close:
                    raise _Unreadable(self.text)
                self.pos += 1
                _add(atoms, inner, self.count())
            else:
                break
        if not atoms:
            raise _Unreadable(self.text)
        return atoms

    def hydrate_number(self) -> Fraction:
        found = re.compile(r"\d+/\d+|\d*½|\d+(?:\.\d+)?").match(self.text, self.pos)
        if not found:
            return Fraction(1)
        self.pos = found.end()
        return _number(found.group(0))

    def charge(self) -> int:
        found = _CHARGE.match(self.text, self.pos)
        if found:
            self.pos = found.end()
            groups = found.groups()
            digits, sign = (groups[0], groups[1]) if groups[1] else (groups[3], groups[2]) if groups[2] else \
                (groups[4], groups[5])
            return int(digits or 1) * (1 if sign == "+" else -1)
        char = self.peek()
        if char in "+-" and self.pos == len(self.text) - 1:
            before = self.text[:self.pos]
            if before[-1:].isdigit() and not _MARKED_END.search(before):
                raise _Unreadable(self.text)            # SO42-: is it SO_4^{2-} or SO_{42}^-?
            self.pos += 1
            return 1 if char == "+" else -1
        return 0


def _formula(text: str) -> tuple[dict, int]:
    """(atoms, charge) of one formula without its coefficient."""
    reader = _Reader(text)
    atoms: dict = {}
    while True:
        times = reader.hydrate_number() if reader.pos else Fraction(1)
        _add(atoms, reader.sequence(), times)
        if reader.peek() in HYDRATE_DOTS or (reader.peek() == "." and reader.pos + 1 < len(text)):
            reader.pos += 1
            continue
        break
    charge = reader.charge()
    if reader.pos != len(text):
        raise _Unreadable(text)
    return atoms, charge


def _term(term: str) -> tuple[dict, Fraction] | None:
    """(atoms, charge) of one term with its coefficient applied; None for an energy term."""
    if all(word.lower() in ENERGY_WORDS for word in re.findall(r"[^\W\d_]+", term)) and re.search(r"[a-z]", term):
        return None
    found = _COEF.match(term)
    times = _number(found.group(1)) if found.group(1) else Fraction(1)
    rest = re.sub(r"\s+", "", term[found.end():])
    if not rest:
        raise _Unreadable(term)
    if rest[0] == "e":
        electron = _Reader(rest)
        electron.pos = 1
        if electron.charge() != -1 or electron.pos != len(rest):
            raise _Unreadable(term)
        return {}, -times
    atoms, charge = _formula(rest)
    return {k: v * times for k, v in atoms.items()}, charge * times


def _side_totals(side: str) -> tuple[dict, Fraction]:
    atoms: dict = {}
    charge = Fraction(0)
    judged = 0
    for term in _split_terms(_without_notes(side)):
        found = _term(term)
        if found is None:
            continue
        _add(atoms, found[0], 1)
        charge += found[1]
        judged += 1
    if not judged or not atoms and not charge:
        raise _Unreadable(side)
    return atoms, charge


# --------------------------------------------------------------------------- 5 compare
def _shown(value) -> str:
    value = Fraction(value)
    if value.denominator == 1:
        return str(value.numerator)
    return f"{float(value):g}"


def _charge_words(value) -> str:
    value = Fraction(value)
    if value == 0:
        return "0"
    return f"{_shown(abs(value))}{'+' if value > 0 else '−'}"


def balance(equation: str) -> tuple[bool | None, str]:
    """(True, detail) when atoms and charges match, (False, "2 H on the left, 4 on the right")
    when they do not, (None, "") when this is not a reaction it can judge."""
    try:
        text = _markup(_unwrap_maths(str(equation or "")))
        left, right = (_side_totals(side) for side in _sides(text))
    except (_Unreadable, ValueError, ZeroDivisionError):
        return None, ""
    problems = []
    for element in dict.fromkeys([*left[0], *right[0]]):
        here, there = left[0].get(element, 0), right[0].get(element, 0)
        if here != there:
            problems.append(f"{_shown(here)} {element} on the left, {_shown(there)} on the right")
    if left[1] != right[1]:
        problems.append(f"total charge {_charge_words(left[1])} on the left, {_charge_words(right[1])} on the right")
    if problems:
        return False, "; ".join(problems)
    return True, "Atoms and charges match on both sides."
