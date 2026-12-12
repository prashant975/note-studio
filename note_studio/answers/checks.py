"""Stage "qc" for the answer copy: free local checks, then one PW AI re-check.

    tidy     safe automatic fixes, each named in plain words: a hyphen used as a minus sign
             before a number -> "−"; stray spaces ("· 10" in a hydrate, a space before , ; : ),
             double spaces); a "•" left at the start of a bullet; a known formula written
             plain (H2O) -> its markup (H_2O); "2 NaCl" -> "2NaCl" in an equation line (NCERT)
    local    findings {"check", "result": ok | attention | advice, "detail"}: every question
             and part answered (Main and OR both), MCQ letters and texts, agreement with the
             key, length by marks, formulas written plain, chemical equations balanced
             (chem.py), diagrams where asked, the Ans repeated in the explanation, the doubts
    review   one PW AI call ("answer check"): the paper and the copy's MCQ, assertion-reason,
             very-short and numerical answers. PW AI solves them again on its own and lists
             corrections; one is applied only where the key does not cover the question (the
             key is followed exactly), otherwise it becomes a key doubt. Saved in check.json
             and reused by Try again. A failed check is reported, never fatal (a spent budget
             or a refused sign-in still stops the run). review() changes ``copy`` in place.

Text inside maths tags ([[MATH_INLINE: …]]) is never changed or counted as a formula.
"""
from __future__ import annotations

import copy as copying
import functools
import hashlib
import json
import re
from difflib import SequenceMatcher
from pathlib import Path

from . import answer, chem, model

OPTION_KINDS = answer.OPTION_KINDS
REVIEW_KINDS = ("mcq", "assertion_reason", "very_short", "numerical")
TARGET_WORDS = {0.5: 15, 1: 25, 2: 40, 3: 80, 4: 100, 5: 120}       # what the prompt asks for
LIMIT_WORDS = {0.5: 25, 1: 45, 2: 65, 3: 100, 4: 125, 5: 150}       # past this, the report advises
EXTRA_FORMULAS = ("AgNO3", "Pb(NO3)2", "Cu(NO3)2", "Zn(NO3)2", "Al2(SO4)3", "Fe2(SO4)3", "(NH4)2SO4", "NH4OH",
                  "MnO2", "Na2O", "K2O", "BaCl2", "FeCl2", "PbO2", "Na2S2O3", "Na2ZnO2", "CH3COONa", "CH3CH2OH",
                  "C3H8", "C4H10", "C3H6", "CH3COOC2H5", "Ca3(PO4)2", "CaOCl2", "NaHSO4", "KClO3", "Na2SiO3",
                  "CaSO4", "MgSO4", "Na2CO3", "NaHCO3", "CuSO4", "H2SO4", "CO2", "H2O", "SO2", "NO2", "NH3")
NOTE_WORDS = {
    "minus": "A hyphen used as a minus sign was set as a true minus sign (−) in {where}.",
    "spaces": "Stray spaces were taken out in {where}.",
    "bullets": "Bullet marks left at the start of a line's text were taken out in {where}.",
    "formulas": "Formulas written plain were given their subscripts (H2O → H₂O) in {where}.",
    "coefficients": "Equation coefficients were joined to their formulas (2 NaCl → 2NaCl, as NCERT writes) in {where}.",
    "guessed": "A \"Why not\" line about the other options was taken out in {where}: the file does not show those "
               "options, so it could only have guessed them.",
}
# A bullet on the rejected options: "Why not (a), (c), (d):", Hindi "अन्य विकल्प क्यों नहीं:".
_WHY_NOT = re.compile(r"^\s*(?:why\s+not|other\s+options|अन्य\s+विकल्प|क्यों\s+नहीं)", re.IGNORECASE)
_MATH = re.compile(r"(\[\[MATH_(?:INLINE|BLOCK)\s*:.*?\]\])", re.S)
_MINUS_AFTER_EQUALS = re.compile(r"(=\s*)-\s*(?=\d|\.\d)")
_MINUS_BEFORE_NUMBER = re.compile(r"(?:^|(?<=[\s(\[,;:×÷/<>≤≥≈=+]))-(?=\d|\.\d)")
_HYDRATE_SPACE = re.compile(r"(?<=[\d}])(?:\s+·\s*|·\s+)(?=(?:\d*½|\d+)?[A-Z(])")
_SPACE_BEFORE = re.compile(r"(?<=\S)[ \t]+(?=[,;)])")
_SPACE_AFTER_BRACKET = re.compile(r"(?<=\()[ \t]+(?=[^\s)])")
_SPACE_COLON = re.compile(r"(?<=[^\s\d])[ \t]+(?=:(?!\s*(?:\d|[A-Za-z]\b)))")
_DOUBLE_SPACE = re.compile(r"(?<=\S)[ \t]{2,}(?=\S)")
_BULLET_LEAD = re.compile(r"^\s*[•●▪◦]\s*")
_CONDITION = re.compile(r"([—–-]\s*\([^()]*\))")
_COEF_SPACE = re.compile(r"(?<![\w^_{}.·/−-])(\d+(?:\.\d+)?|\d*½)[ \t]+(?=[A-Z(\[]|e(?:\^|⁻))")
_REACTION = re.compile(r"→|⟶|⇌|->")
_LABELS = re.compile(r"\(\s*([^\s()]{1,4})\s*\)")
_SCI = re.compile(r"(?<![\d.])(-?\d+(?:\.\d+)?)\s*(?:×|x|\*|\\times)\s*10\s*\^\s*\{?\s*(-?\d+)\s*\}?")
_NUMBER = re.compile(r"(?<![\d.\w])-?\d+(?:\.\d+)?")
_SUP_RUN = re.compile(r"[⁰¹²³⁴-⁹⁻]+")
_SUP_DIGITS = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻", "0123456789-")


def _where(numbers: list[str], most: int = 12) -> str:
    shown = ", ".join(f"Q.{n}" for n in numbers[:most])
    return shown + (f" and {len(numbers) - most} more" if len(numbers) > most else "")


def _pieces(text: str) -> list[tuple[bool, str]]:
    """(is maths, piece) in order: maths tags are kept apart and never changed."""
    return [(bool(_MATH.fullmatch(p)), p) for p in _MATH.split(str(text or "")) if p]


def _outside_maths(text: str) -> str:
    return " ".join(p for is_maths, p in _pieces(text) if not is_maths)


# --------------------------------------------------------------------------- known formulas
@functools.lru_cache(maxsize=1)
def _formula_pattern() -> re.Pattern:
    """Known formulas that have digits (H2O, CuSO4, Ca(OH)2 …): equation_kit's list plus a few
    more. A whole word only, with an optional coefficient (2H2O, ·5H2O)."""
    names = set(EXTRA_FORMULAS)
    try:
        from .. import engine_catalog

        engine_catalog.put_shortnotes_on_path()
        from equation_kit.math_renderer import COMMON_FORMULAS

        names |= set(COMMON_FORMULAS)
    except Exception:                       # noqa: BLE001 - the app's own list is enough
        pass
    names = sorted((n for n in names if re.search(r"\d", n)), key=len, reverse=True)
    return re.compile(r"(?<![\w^{}.])((?:\d+|\d*½)?)(" + "|".join(re.escape(n) for n in names) + r")(?![\w}])")


def marked_formula(formula: str) -> str:
    """H2SO4 -> H_2SO_4; Ca(OH)2 -> Ca(OH)_2."""
    return re.sub(r"(?<=[A-Za-z)\]])(\d+)", r"_\1", formula)


def plain_formulas(text: str) -> list[str]:
    """Known formulas written without markup, outside maths tags (H2O, CO2 …)."""
    return [m.group(2) for m in _formula_pattern().finditer(_outside_maths(text))]


# --------------------------------------------------------------------------- tidy
def _fix_minus(piece: str) -> str:
    return _MINUS_BEFORE_NUMBER.sub(model.MINUS, _MINUS_AFTER_EQUALS.sub(lambda m: m.group(1) + model.MINUS, piece))


def _fix_spaces(piece: str) -> str:
    piece = _HYDRATE_SPACE.sub("·", piece)
    piece = _SPACE_BEFORE.sub("", piece)
    piece = _SPACE_AFTER_BRACKET.sub("", piece)
    piece = _SPACE_COLON.sub("", piece)
    return _DOUBLE_SPACE.sub(" ", piece)


def _fix_formulas(piece: str) -> str:
    return _formula_pattern().sub(lambda m: m.group(1) + marked_formula(m.group(2)), piece)


def _fix_coefficients(piece: str) -> str:
    """"2 NaCl" -> "2NaCl" (never inside a condition such as "—(473 K)→")."""
    return "".join(p if _CONDITION.fullmatch(p) else _COEF_SPACE.sub(r"\1", p) for p in _CONDITION.split(piece))


_FIXES = (("minus", _fix_minus, None), ("spaces", _fix_spaces, None), ("formulas", _fix_formulas, None),
          ("coefficients", _fix_coefficients, ("equation",)))


def _tidy_text(text: str, kind: str, note) -> str:
    out = []
    for is_maths, piece in _pieces(text):
        if not is_maths:
            for name, fix, only in _FIXES:
                if only and kind not in only:
                    continue
                fixed = fix(piece)
                if fixed != piece:
                    note(name)
                    piece = fixed
        out.append(piece)
    return "".join(out).strip()


def _strip_bullet(text: str, note) -> str:
    fixed = _BULLET_LEAD.sub("", text)
    if fixed != text:
        note("bullets")
    return fixed


def _without_options(paper: dict | None) -> dict[str, tuple[bool, bool]]:
    """number key -> (Main has no options, OR has no options), for the paper's option questions."""
    bare = {}
    for question in (paper or {}).get("questions") or []:
        other = question.get("or") or {}
        main_bare = question.get("kind") in OPTION_KINDS and len(question.get("options") or []) < 2
        or_bare = bool(other) and other.get("kind", question.get("kind")) in OPTION_KINDS \
            and len(other.get("options") or question.get("options") or []) < 2
        if main_bare or or_bare:
            bare[answer.number_key(question.get("number"))] = (main_bare, or_bare)
    return bare


def _drop_guessed(question: dict, main_bare: bool, or_bare: bool) -> bool:
    """Take out "Why not (a), (c), (d)" bullets where the paper shows no options. True if any went."""
    kept, part, dropped = [], "main", False
    for block in question.get("blocks") or []:
        if block.get("type") == "or":
            part = "or"
        bare = main_bare if part == "main" else or_bare
        if bare and block.get("type") == "bullet" and _WHY_NOT.match(str(block.get("label") or "")
                                                                      or str(block.get("text") or "")):
            dropped = True
            continue
        kept.append(block)
    if dropped:
        question["blocks"] = kept
    return dropped


def tidy(copy: dict, paper: dict | None = None) -> tuple[dict, list[str]]:
    """(a tidied copy, plain-words notes of what was changed). The copy given is not changed. With
    the paper, a "Why not" bullet is taken out of an option question whose options the paper does not
    show (PW AI could only have guessed them)."""
    fixed = copying.deepcopy(copy)
    found: dict[str, list[str]] = {}
    bare = _without_options(paper)

    def noter(number: str):
        def note(name: str):
            where = found.setdefault(name, [])
            if number not in where:
                where.append(number)
        return note

    for question in model.copy_questions(fixed):
        note = noter(str(question.get("number") or "?"))
        missing = bare.get(answer.number_key(question.get("number")))
        if missing and _drop_guessed(question, *missing):
            note("guessed")
        question["ans"] = [_tidy_text(line, "ans", note) for line in question.get("ans") or []]
        for block in question.get("blocks") or []:
            kind = block.get("type")
            if kind in ("bullet", "step"):
                for field in ("label", "text"):
                    if isinstance(block.get(field), str):
                        block[field] = _strip_bullet(block[field], note)
                marker = str(block.get("marker") or "").strip()
                if kind == "step" and marker and str(block.get("text") or "").startswith(marker + " "):
                    block["text"] = block["text"][len(marker):].lstrip()
                    note("bullets")
            for field in ("label", "text"):
                if isinstance(block.get(field), str):
                    block[field] = _tidy_text(block[field], kind, note)
            if kind == "table" and isinstance(block.get("rows"), list):
                block["rows"] = [[_tidy_text(str(cell), "table", note) for cell in row] if isinstance(row, list) else row
                                 for row in block["rows"]]
    for figure in (fixed.get("figures") or {}).values():
        if isinstance(figure, dict) and isinstance(figure.get("caption"), str):
            figure["caption"] = _tidy_text(figure["caption"], "caption", noter(str(figure.get("question") or "?")))
    notes = [NOTE_WORDS[name].format(where=_where(numbers)) for name, numbers in found.items()]
    return fixed, notes


# --------------------------------------------------------------------------- local checks
def _normal(text: str) -> str:
    flat = re.sub(r"[^\w\s]", " ", model.plain(str(text or ""), "flat").casefold())
    return " ".join(flat.split())


def _same_text(one: str, two: str) -> bool:
    a, b = _normal(one), _normal(two)
    if not a or not b:
        return False
    if a == b or (min(len(a), len(b)) >= 3 and (a in b or b in a)):
        return True
    return SequenceMatcher(None, a, b).ratio() >= 0.8


def _finding(check: str, problems: list[str], ok: str, result: str = "attention") -> dict:
    if problems:
        return {"check": check, "result": result, "detail": "; ".join(problems)}
    return {"check": check, "result": "ok", "detail": ok}


def _by_number(copy: dict) -> dict:
    return {answer.number_key(q.get("number")): q for q in model.copy_questions(copy)}


def _choice_lines(question: dict) -> dict:
    """{"main": line, "or": line, "": first other line} without their prefixes."""
    lines: dict = {}
    for line in question.get("ans") or []:
        which, rest = answer.split_choice(line)
        lines.setdefault(which, rest)
    return lines


def _coverage(paper: dict, copied: dict) -> list[dict]:
    wanted = [str(q.get("number")) for q in paper.get("questions") or []]
    missing = [n for n in wanted if answer.number_key(n) not in copied]
    known = {answer.number_key(n) for n in wanted}
    extra = [str(q.get("number")) for k, q in copied.items() if k not in known]
    problems = []
    if missing:
        problems.append(f"Not in the copy: {_where(missing)}")
    if extra:
        problems.append(f"In the copy but not in the question paper: {_where(extra)}")
    return [_finding("Every question answered", problems, f"All {len(wanted)} questions of the paper are answered.")]


def _choices(paper: dict, copied: dict) -> list[dict]:
    asked = [q for q in paper.get("questions") or [] if q.get("or")]
    if not asked:
        return []
    problems = []
    for question in asked:
        found = copied.get(answer.number_key(question.get("number")))
        if found is None:
            continue
        lines = _choice_lines(found)
        lacking = [word for word, which in (("Main", "main"), ("OR", "or")) if not lines.get(which)]
        if lacking:
            problems.append(f"Q.{question['number']} has no {' or '.join(lacking)} answer line (both choices must be answered)")
    return [_finding("Both choices answered (Main & OR)", problems,
                     f"All {len(asked)} internal choices answer both the Main and the OR question.")]


def _labels_found(question: dict) -> set[str]:
    texts = list(question.get("ans") or [])
    for block in question.get("blocks") or []:
        if block.get("type") in ("subhead", "step", "bullet"):
            texts += [str(block.get(k) or "") for k in ("marker", "label", "text") if k != "text" or block.get("type") == "subhead"]
    found = {answer.letter_key(m.group(1)) for text in texts for m in _LABELS.finditer(text)}
    for text in texts:
        letter, _ = answer.option_letter(answer.split_choice(text)[1])
        if letter:
            found.add(letter)
    return found


def _parts(paper: dict, copied: dict) -> list[dict]:
    asked = [q for q in paper.get("questions") or [] if len(q.get("parts") or []) >= 2 and q.get("kind") not in OPTION_KINDS]
    if not asked:
        return []
    problems = []
    for question in asked:
        found = copied.get(answer.number_key(question.get("number")))
        if found is None:
            continue
        have = _labels_found(found)
        labels = [str(p.get("label") or "").strip() for p in question["parts"] if isinstance(p, dict)]
        missing = [label for label in labels if label and answer.letter_key(label) not in have]
        if missing:
            shown = ", ".join(f"({answer.letter_key(m)})" for m in missing)
            if question.get("choose"):
                problems.append(f"Q.{question['number']} says \"{question['choose']}\", but every part must be answered: "
                                f"{shown} not found")
            else:
                problems.append(f"Q.{question['number']}: no answer found for part {shown}")
    return [_finding("Every part answered", problems,
                     f"Every part of the {len(asked)} questions with parts is answered.")]


def _option_problems(number: str, line: str, options: list, where: str = "") -> list[str]:
    if not options:
        return []
    letter, rest = answer.option_letter(line)
    name = f"Q.{number}{where}"
    if not letter:
        return [f"{name}: the answer does not start with an option letter"]
    option = answer.find_option(options, letter)
    if option is None:
        return [f"{name}: option ({letter}) is not one of the paper's options"]
    if not rest:
        return [f"{name}: only the letter ({letter}) is given; add the option's text"]
    if not _same_text(rest, option.get("text")):
        return [f"{name}: the text after ({letter}) does not match option ({letter}) of the paper"]
    return []


def _mcq(paper: dict, copied: dict) -> list[dict]:
    asked = [q for q in paper.get("questions") or [] if q.get("kind") in OPTION_KINDS]
    if not asked:
        return []
    unseen = [str(q["number"]) for q in asked if len(q.get("options") or []) < 2]
    if len(unseen) == len(asked):
        return [{"check": "MCQ answers name a paper option", "result": "advice",
                 "detail": f"The file shows no options, so the option letters of {_where(unseen)} could not be "
                           "checked against the paper; they come from the solutions."}]
    problems = []
    for question in asked:
        found = copied.get(answer.number_key(question.get("number")))
        if found is None:
            continue
        lines = _choice_lines(found)
        number = str(question["number"])
        if question.get("or"):
            problems += _option_problems(number, lines.get("main", ""), question.get("options") or [], " (Main)")
            other = (question.get("or") or {}).get("options") or question.get("options") or []
            problems += _option_problems(number, lines.get("or", ""), other, " (OR)")
        else:
            problems += _option_problems(number, lines.get("", next(iter(lines.values()), "")), question.get("options") or [])
    checked = len(asked) - len(unseen)
    return [_finding("MCQ answers name a paper option", problems,
                     f"All {checked} MCQ and assertion–reason answers give a paper option's letter and text."
                     + (f" {_where(unseen)}: no options in the paper to check." if unseen else ""))]


def numbers_in(text: str) -> list[float]:
    """The numbers of a line, "3.84 × 10^6" as one number; "−" read as minus; maths tags included."""
    text = _SUP_RUN.sub(lambda m: "^{" + m.group(0).translate(_SUP_DIGITS) + "}", str(text or ""))
    text = re.sub(r"(?<=\d),(?=\d)", "", text.replace(model.MINUS, "-"))
    values = [float(m.group(1)) * 10 ** int(m.group(2)) for m in _SCI.finditer(text)]
    values += [float(m.group(0)) for m in _NUMBER.finditer(_SCI.sub(" ", text))]
    return values


def _has_number(value: float, values: list[float]) -> bool:
    return any(abs(value - other) <= 1e-9 * max(1.0, abs(value)) for other in values)


def _key_agreement(paper: dict, key: dict | None, copied: dict) -> list[dict]:
    if not key:
        return []
    problems, checked = [], 0
    for question in paper.get("questions") or []:
        found = copied.get(answer.number_key(question.get("number")))
        given = answer.key_answer(key, question.get("number"))
        if found is None or not given:
            continue
        number = str(question["number"])
        lines = _choice_lines(found)
        if question.get("kind") in OPTION_KINDS:
            pairs = [("main" if question.get("or") else "", given.get("answer"), "")]
            if question.get("or"):
                pairs.append(("or", given.get("or_answer"), " (OR)"))
            for which, key_text, where in pairs:
                key_letter, _ = answer.option_letter(str(key_text or ""))
                line = lines.get(which) or (next(iter(lines.values()), "") if not which else "")
                letter, _ = answer.option_letter(line)
                if not key_letter:
                    continue
                checked += 1
                if letter != key_letter:
                    problems.append(f"Q.{number}{where}: the key gives ({key_letter}), the copy prints ({letter or 'no letter'})")
        elif question.get("kind") == "numerical":
            values = []
            for text in list(found.get("ans") or []) + [b.get("text") for b in found.get("blocks") or [] if b.get("type") == "final"]:
                values += numbers_in(text)
            wanted = numbers_in(given.get("answer")) + numbers_in(given.get("or_answer"))
            if not wanted:
                continue
            checked += 1
            lacking = [v for v in wanted if not _has_number(v, values)]
            if lacking:
                shown = ", ".join(f"{v:g}".replace("-", model.MINUS) for v in lacking)
                problems.append(f"Q.{number}: the key's {shown} is not in the copy's answer")
    if not checked:
        return []
    return [_finding("Agrees with the answer key", problems,
                     f"The copy's MCQ letters and numerical answers agree with the key ({checked} checked).")]


def _limit(marks: float, table: dict) -> int:
    if marks in table:
        return table[marks]
    return int(round(25 * marks + 20)) if table is LIMIT_WORDS else int(round(25 * marks))


def _words_of(lines: list[str], blocks: list[dict]) -> tuple[int, int]:
    """(words counted, words in "text" paragraphs) - equations, tables and figures not counted."""
    counted = sum(model.words(line) for line in lines)
    paragraphs = 0
    for block in blocks:
        if block.get("type") in ("equation", "table", "figure", "or"):
            continue
        count = model.words(model.block_text(block))
        counted += count
        if block.get("type") == "text":
            paragraphs += count
    return counted, paragraphs


def _question_length(question: dict, paper_question: dict) -> tuple[int, float] | None:
    """(longest part's words, the marks it is judged by), or None for a composition."""
    blocks = question.get("blocks") or []
    cut = next((i for i, b in enumerate(blocks) if b.get("type") == "or"), None)
    groups = [([line for line in question.get("ans") or [] if answer.split_choice(line)[0] != "or"], blocks[:cut]),
              ([line for line in question.get("ans") or [] if answer.split_choice(line)[0] == "or"], blocks[cut + 1:])] \
        if cut is not None else [(list(question.get("ans") or []), blocks)]
    longest = 0
    composed = paper_question.get("kind") not in REVIEW_KINDS        # only long answers can be letters or essays
    for lines, part in groups:
        counted, paragraphs = _words_of(lines, part)
        if composed and counted and paragraphs * 2 > counted:
            return None                                      # a letter or essay: the paper's own word limit
        longest = max(longest, counted)
    return longest, answer.marks_of(paper_question)


def _length(paper: dict, copied: dict) -> list[dict]:
    long = []
    for question in paper.get("questions") or []:
        found = copied.get(answer.number_key(question.get("number")))
        if found is None:
            continue
        measured = _question_length(found, question)
        if not measured or not measured[1]:
            continue
        words, marks = measured
        parts = [answer.marks_of(p) for p in question.get("parts") or [] if isinstance(p, dict) and answer.marks_of(p)]
        per_part = question.get("kind") == "case" and parts
        limit = sum(_limit(m, LIMIT_WORDS) for m in parts) if per_part else _limit(marks, LIMIT_WORDS)
        target = sum(_limit(m, TARGET_WORDS) for m in parts) if per_part else _limit(marks, TARGET_WORDS)
        if words > limit:
            long.append(f"Q.{question['number']} ({words} words for {model.marks_text(marks)}, about {target} expected)")
    return [_finding("Length by marks", long, "Every answer is within the length its marks allow.", "advice")]


def _formulas(copied: dict) -> list[dict]:
    problems = []
    for question in copied.values():
        texts = list(question.get("ans") or []) + [model.block_text(b) for b in question.get("blocks") or []]
        found = list(dict.fromkeys(f for text in texts for f in plain_formulas(text)))
        if found:
            problems.append(f"Q.{question.get('number')} ({', '.join(found)})")
    return [_finding("Formulas written with subscripts", problems, "No known formula is written plain (H2O, CO2 …).")]


def _equations(copied: dict) -> list[dict]:
    problems, balanced, unread = [], 0, 0
    for question in copied.values():
        for block in question.get("blocks") or []:
            text = str(block.get("text") or "")
            if block.get("type") != "equation" or "[[MATH_BLOCK" in text or not _REACTION.search(_outside_maths(text)):
                continue
            ok, detail = chem.balance(text)
            if ok is None:
                unread += 1
            elif ok:
                balanced += 1
            else:
                problems.append(f"Q.{question.get('number')}: {model.plain(text)} ({detail})")
    if not (problems or balanced or unread):
        return []
    ok_words = f"All {balanced} chemical equations are balanced (atoms and charges)."
    if unread:
        ok_words += f" {unread} could not be read and were not judged: read them by eye."
    return [_finding("Chemical equations balanced", problems, ok_words)]


def _diagrams(paper: dict, copied: dict) -> list[dict]:
    asked = [q for q in paper.get("questions") or [] if q.get("asks_diagram")]
    if not asked:
        return []
    problems = []
    for question in asked:
        found = copied.get(answer.number_key(question.get("number")))
        if found is not None and not any(b.get("type") == "figure" for b in found.get("blocks") or []):
            problems.append(f"Q.{question['number']} asks for a diagram, but the copy has none")
    return [_finding("Diagrams where the question asks", problems,
                     f"All {len(asked)} questions that ask for a diagram have one.")]


def _repeats(copied: dict) -> list[dict]:
    repeated = []
    for question in copied.values():
        explanation = [_normal(model.block_text(b)) for b in question.get("blocks") or []
                       if b.get("type") not in ("final", "equation")]     # a numerical's result line restates it
        for line in question.get("ans") or []:
            rest = answer.option_letter(answer.split_choice(line)[1])[1]
            wanted = _normal(rest)
            if len(wanted.split()) >= 4 and any(wanted in text for text in explanation):
                repeated.append(f"Q.{question.get('number')}")
                break
    return [_finding("Ans not repeated in the explanation", repeated,
                     "No answer line is repeated word for word in its explanation.", "advice")]


def _doubts(key: dict | None, copy: dict) -> list[dict]:
    out = []
    for doubt in copy.get("doubts") or []:
        if not isinstance(doubt, dict) or not str(doubt.get("doubt") or "").strip():
            continue
        text = " ".join(str(doubt["doubt"]).split())
        if key:
            out.append({"check": "Answer key doubt", "result": "attention",
                        "detail": f"Q.{doubt.get('number')}: PW AI doubts the key. {text} The copy's answer is printed "
                                  "as in the key."})
        else:
            out.append({"check": "Question doubt", "result": "attention", "detail": f"Q.{doubt.get('number')}: {text}"})
    return out


def local(paper: dict, key: dict | None, copy: dict) -> list[dict]:
    """The free checks of a copy against its paper (and key), as report findings."""
    copied = _by_number(copy)
    findings = []
    findings += _coverage(paper, copied)
    findings += _choices(paper, copied)
    findings += _parts(paper, copied)
    findings += _mcq(paper, copied)
    findings += _key_agreement(paper, key, copied)
    findings += _length(paper, copied)
    findings += _formulas(copied)
    findings += _equations(copied)
    findings += _diagrams(paper, copied)
    findings += _repeats(copied)
    findings += _doubts(key, copy)
    return findings


# --------------------------------------------------------------------------- the PW AI re-check
def review_system(paper: dict) -> str:
    board = str(paper.get("board") or "").strip() or "school board"
    return (
        f"You are a senior {board} examiner. Solve each listed question of this question paper yourself, on your "
        "own, from the paper: read the question, its options, figure and data there. Do not trust the copy's "
        "answer: work out your own answer first, then compare.\n"
        "List only answers in the copy that are wrong: a wrong option, a wrong value, unit or sign, or a wrong fact. "
        "For each give: number (as listed); field \"ans\"; old: the copy's answer line exactly as listed; new: the "
        "corrected line in the same form and language (an MCQ: the option letter in brackets and the option's text; "
        "a numerical: the value with its unit and sign; keep a \"Main:\" or \"OR:\" prefix); reason: one sentence a "
        "teacher would accept, based on NCERT.\n"
        "Do not list an answer that is right but worded differently, and never list style or length. When you are "
        "not sure the copy is wrong, do not list it. An empty list is a good answer."
    )


def review_schema() -> dict:
    return {"type": "object", "properties": {"corrections": {"type": "array", "items": {
        "type": "object", "properties": {"number": {"type": "string"}, "field": {"type": "string"},
                                         "old": {"type": "string"}, "new": {"type": "string"},
                                         "reason": {"type": "string"}},
        "required": ["number", "field", "old", "new", "reason"]}}}, "required": ["corrections"]}


def _options_text(options: list) -> str:
    return "; ".join(f"({answer.letter_key(o.get('letter'))}) {o.get('text') or ''}" for o in options or [])


def review_text(paper: dict, copy: dict) -> tuple[str, list[str]]:
    """The numbered questions the re-check solves, with the copy's answers; and their numbers."""
    copied = _by_number(copy)
    shown, numbers = [], []
    for question in paper.get("questions") or []:
        found = copied.get(answer.number_key(question.get("number")))
        if found is None or question.get("kind") not in REVIEW_KINDS:
            continue
        number = str(question["number"])
        lines = [f"Q.{number} [{question.get('kind')}, {found.get('marks') or model.marks_text(question.get('marks'))}]",
                 f"Question: {question.get('text') or '(read it in the paper)'}"]
        if question.get("options"):
            lines.append(f"Options: {_options_text(question['options'])}")
        if question.get("or"):
            lines.append(f"OR question: {(question['or'] or {}).get('text') or '(read it in the paper)'}")
            if (question["or"] or {}).get("options"):
                lines.append(f"OR options: {_options_text(question['or']['options'])}")
        lines.append("The copy's answer lines:")
        lines += [f"- {line}" for line in found.get("ans") or []]
        lines += [f"- final line: {b.get('text')}" for b in found.get("blocks") or [] if b.get("type") == "final"]
        shown.append("\n".join(lines))
        numbers.append(number)
    return "\n\n".join(shown), numbers


def _find_line(lines: list[str], old: str) -> int | None:
    old = " ".join(str(old or "").split())
    if not old:
        return None
    for test in (lambda line: line == old, lambda line: answer.split_choice(line)[1] == answer.split_choice(old)[1],
                 lambda line: _normal(answer.split_choice(line)[1]) == _normal(answer.split_choice(old)[1])):
        found = [i for i, line in enumerate(lines) if test(" ".join(str(line).split()))]
        if len(found) == 1:
            return found[0]
    return None


def _apply(found: dict, key: dict | None, copy: dict, outcome: dict) -> None:
    copied = _by_number(copy)
    for fix in (found or {}).get("corrections") or []:
        if not isinstance(fix, dict):
            continue
        entry = {"number": str(fix.get("number") or "").strip(), "field": str(fix.get("field") or "ans").strip(),
                 "old": " ".join(str(fix.get("old") or "").split()), "new": " ".join(str(fix.get("new") or "").split()),
                 "reason": " ".join(str(fix.get("reason") or "").split())}
        question = copied.get(answer.number_key(entry["number"]))
        if question is None or entry["field"] != "ans" or not entry["new"] or entry["new"] == entry["old"]:
            outcome["skipped"].append(entry)
            continue
        entry["number"] = str(question.get("number"))
        if answer.key_answer(key, entry["number"]):
            reason = f" ({entry['reason']})" if entry["reason"] else ""
            outcome["key_doubts"].append({"number": entry["number"], "doubt": f"PW AI's second check gives "
                                          f"\"{entry['new']}\"{reason}."})
            continue
        index = _find_line(question.get("ans") or [], entry["old"])
        if index is None:
            outcome["skipped"].append(entry)
            continue
        line = question["ans"][index]
        which, rest = answer.split_choice(line)
        prefix = line[:len(line) - len(rest)] if which else ""
        question["ans"][index] = prefix + answer.split_choice(entry["new"])[1]
        outcome["applied"].append(entry)


def _identity(**parts) -> str:
    payload = json.dumps({"revision": model.REVISION, **parts}, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def review(get_session, models: list[str], paper: dict, key: dict | None, copy: dict, sources: dict, *,
           folder: Path, say) -> dict:
    """PW AI solves the copy's short-answer questions again; corrections applied to ``copy`` in
    place where the key does not cover the question. Returns {"done", "applied", "skipped",
    "key_doubts", "problem", "reused"}."""
    from ..typeset import ai

    outcome = {"done": True, "applied": [], "skipped": [], "key_doubts": [], "problem": "", "reused": False}
    text, numbers = review_text(paper, copy)
    if not numbers:
        return outcome
    system_text = review_system(paper)
    identity = _identity(system=system_text, text=text, paper=paper)
    saved = Path(folder) / "check.json"
    try:
        stored = json.loads(saved.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        stored = {}
    found = stored.get("found") if isinstance(stored, dict) and stored.get("identity") == identity else None
    if isinstance(found, dict):
        outcome["reused"] = True
        say("Reusing the second check of the answers from the previous attempt")
    else:
        say(f"Second check: PW AI solves {len(numbers)} short and numerical answers again on its own")
        session = get_session()
        parts = list(sources["paper"].ai_parts()) + [{"text": "Solve these questions and compare:\n\n" + text}]
        try:
            found = session.json("answer check", models, system_text, parts, review_schema(), max_tokens=20000)
        except ai.AIError as problem:
            if problem.code in ("budget", "sign_in"):
                raise
            outcome.update(done=False, problem=f"The second check could not be made: {problem}")
            return outcome
        Path(folder).mkdir(parents=True, exist_ok=True)
        saved.write_text(json.dumps({"identity": identity, "found": found}, ensure_ascii=False, indent=1),
                         encoding="utf-8")
    _apply(found, key, copy, outcome)
    return outcome


def review_findings(outcome: dict) -> list[dict]:
    """The re-check as report findings (for the engine's report)."""
    if not outcome:
        return []
    if not outcome.get("done"):
        return [{"check": "Second check by PW AI", "result": "attention",
                 "detail": outcome.get("problem") or "The second check was not made."}]
    findings = []
    applied = outcome.get("applied") or []
    if applied:
        changes = "; ".join(f"Q.{a['number']}: \"{a['old']}\" → \"{a['new']}\"" + (f" ({a['reason']})" if a["reason"] else "")
                            for a in applied)
        findings.append({"check": "Second check by PW AI", "result": "attention",
                         "detail": f"Answer lines corrected: {changes}. Read these explanations: they were written for "
                                   "the old answer."})
    else:
        findings.append({"check": "Second check by PW AI", "result": "ok",
                         "detail": "PW AI solved the short and numerical answers again and found nothing to correct."})
    skipped = outcome.get("skipped") or []
    if skipped:
        findings.append({"check": "Second check: corrections not placed", "result": "advice",
                         "detail": "; ".join(f"Q.{s['number'] or '?'}: \"{s['old']}\" → \"{s['new']}\"" for s in skipped)})
    for doubt in outcome.get("key_doubts") or []:
        findings.append({"check": "Answer key doubt", "result": "attention",
                         "detail": f"Q.{doubt['number']}: {doubt['doubt']} The copy's answer is printed as in the key."})
    return findings
