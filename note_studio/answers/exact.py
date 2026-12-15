"""Verified content, formatted only. A question the file solves (a solved paper, or an uploaded
solutions file or marking scheme) is printed in the file's own words: PW AI only arranges them in the
answer-copy format (Ans line, subheads, bullets, steps, equations, tables). The team verifies the
content before it is uploaded, so nothing may be reworded, added (not even a label) or left out.

As concise notes compare their text with the source ("never infer or rewrite lecture facts",
notesbot/note_quality.text_identity), the words of each such answer are compared here with the
file's. Maths notation may differ (H2O and H_2O, \\frac{1}{2} and 1/2): only words are compared.
A changed answer is asked once more with what changed; one still changed is printed from the file
itself (from_key), in the file's words and order."""
from __future__ import annotations

import re
from difflib import SequenceMatcher

from . import model

FORMAT_KINDS = ("solutions", "marking_scheme")       # keys whose points are the verified explanation
_COMMAND = re.compile(r"\\[A-Za-z]+")
_TAG = re.compile(r"\[\[\s*MATH_(?:INLINE|BLOCK)\s*:|\]\]")
_WORD = re.compile(r"[A-Za-zऀ-ॿ]{2,}")
# Words the copy format itself prints around verified content.
FORMAT_WORDS = {"main", "or", "question", "ans", "मुख्य", "अथवा", "प्रश्न"}
_LEAD = re.compile(r"^\s*([^:：]{2,70}?)\s*[:：]\s+(\S.*)$", re.S)
# A numbered step: "1. Draw …", "2) Find …", "Step 3: …". Not a number that goes on ("0.6990 = …", "12.5 cm")
# and not the end of a line the file wrapped ("3) = 0 ⇒ x = 3"): row 36 printed "0." as a step number and
# then "6990 = …", row 37 an auto-numbered "3. = 0" (15 Dec 2026).
_STEP = re.compile(r"^\s*(?:step\s*)?(\d{1,2})\s*[.):](?!\d)(?!\s*[=+\-−×÷*/<>≤≥≠≈⇒→⇔)\]}^_,;.])\s*(.+)$",
                   re.I | re.S)
# The end of a line that goes on in the next one: an operator or an open bracket ("… ⇒ (x + 7)(x −" / "3) = 0").
_GOES_ON = re.compile(r"[=+\-−×÷/<>≤≥≠≈⇒→⇔(\[{]\s*$")
_EQUATION = re.compile(r"^\s*\[\[\s*MATH_BLOCK\s*:.*\]\]\s*$", re.S)


def applies(key: dict | None, number) -> dict | None:
    """The key's answer for this question when it carries verified working to format, else None."""
    if not key or str(key.get("kind") or "") not in FORMAT_KINDS:
        return None
    from .answer import key_answer

    found = key_answer(key, number)
    if not found or not (found.get("points") or found.get("or_points")):
        return None
    return found


def words(text: str) -> list[str]:
    """The words of a text, without maths markup, commands and notation: what must stay the file's."""
    text = _TAG.sub(" ", str(text or ""))
    text = _COMMAND.sub(" ", text).replace("**", "")
    return [w.casefold() for w in _WORD.findall(text)]


def _source_words(found: dict) -> list[str]:
    # in the copy's order: the Ans lines of both choices, then each part's lines
    pieces = [found.get("answer") or "", found.get("or_answer") or "", *(found.get("points") or []),
              *(found.get("or_points") or [])]
    return [w for piece in pieces for w in words(piece)]


def _copy_words(entry: dict) -> list[str]:
    pieces = list(entry.get("ans") or [])
    for block in entry.get("blocks") or []:
        if isinstance(block, dict) and block.get("type") not in ("figure", "or"):
            pieces.append(model.block_text(block))
    return [w for piece in pieces for w in words(piece)]


def differences(entry: dict, found: dict) -> tuple[list[str], list[str]]:
    """(words of the file left out or changed, words the copy added): both empty when only the
    format changed."""
    source, copied = _source_words(found), _copy_words(entry)
    missing, added = [], []
    for tag, a, b, c, d in SequenceMatcher(None, source, copied, autojunk=False).get_opcodes():
        if tag in ("delete", "replace"):
            missing += [w for w in source[a:b] if w not in FORMAT_WORDS]     # "Main Question:" printed as "Main:"
        if tag in ("insert", "replace"):
            added += [w for w in copied[c:d] if w not in FORMAT_WORDS]
    return missing, added


def problem_words(missing: list[str], added: list[str]) -> str:
    """What changed, for the second asking and the report."""
    said = []
    if added:
        said.append("added " + ", ".join(f'"{w}"' for w in list(dict.fromkeys(added))[:12]))
    if missing:
        said.append("left out or changed " + ", ".join(f'"{w}"' for w in list(dict.fromkeys(missing))[:12]))
    return "; ".join(said)


_BULLET = re.compile(r"^\s*[•●▪◦‣∙·■□➤➢]\s*")
_ARROW = re.compile(r"[→⇌⟶⇒]|\[\[\s*MATH")
# The label the file prints before a choice's final answer ("Main: ...", "OR Question: ..."): the copy
# prints its own, so the file's is not printed twice.
_CHOICE_LABEL = re.compile(r"^\s*(?:main(?:\s+question)?|or(?:\s+(?:part|question))?|मुख्य(?:\s+प्रश्न)?|अथवा)\s*[:：—–-]\s*",
                           re.I)


def _block(point: str) -> dict:
    """One verified line as a block, its words untouched: only the dot, number or label the file
    prints before it decides how it is set."""
    raw = str(point or "").strip()
    text = _BULLET.sub("", raw).strip()
    dotted = text != raw
    if _EQUATION.match(text):
        return {"type": "equation", "text": text}
    step = _STEP.match(text)
    if step:
        lead = _LEAD.match(step.group(2).strip())
        if lead and len(lead.group(1).split()) <= 8 and "[[" not in lead.group(1):
            return {"type": "step", "marker": f"{step.group(1)}.", "label": lead.group(1).strip() + ":",
                    "text": lead.group(2).strip()}
        return {"type": "step", "marker": f"{step.group(1)}.", "label": "", "text": step.group(2).strip()}
    if text.endswith((":", "：")) and len(text.split()) <= 14 and "[[" not in text:
        return {"type": "subhead", "text": text}
    lead = _LEAD.match(text)
    if lead and len(lead.group(1).split()) <= 8 and "[[" not in lead.group(1):
        return {"type": "bullet", "label": lead.group(1).strip() + ":", "text": lead.group(2).strip()}
    if not dotted and ":" not in text and _ARROW.search(text) and len(text.split()) <= 16 and not text.endswith("."):
        return {"type": "equation", "text": text}          # an equation the file sets on its own line
    return {"type": "bullet", "label": "", "text": text} if dotted else {"type": "text", "text": text}


def _wrapped(before: str, line: str) -> bool:
    """Is ``line`` the rest of ``before``, a line the file's page width broke (row 37, 15 Dec 2026:
    "… ⇒ (x + 7)(x −" then "3) = 0 ⇒ x = 3, −7.")? Only a line with no dot or number of its own, after
    one that ends on an operator or leaves a bracket open."""
    if not before or _BULLET.match(line) or _STEP.match(line):
        return False
    text = _BULLET.sub("", before).rstrip()
    if text.count("[[") != text.count("]]"):
        return False                                    # inside a formula tag: not this kind of break
    if _GOES_ON.search(text):
        return True
    # a bracket left open, closed by a line that carries on the maths ("3) = 0"), not a new sentence
    first = line.lstrip()[:1]
    return text.count("(") > text.count(")") and bool(first) and (first.isdigit() or first.islower() or first in ")]=+−-")


def _point_blocks(points) -> list[dict]:
    """The file's points as blocks, in order; a point of several lines becomes a block per line, and a
    line the page width broke is joined back to the line it belongs to (its words untouched)."""
    lines: list[str] = []
    for point in points or []:
        for line in str(point or "").split("\n"):
            if not _BULLET.sub("", line).strip():
                continue
            if lines and _wrapped(lines[-1], line):
                lines[-1] = f"{lines[-1].rstrip()} {line.strip()}"
            else:
                lines.append(line)
    return [_block(line) for line in lines]


def _figure_block(ref: dict) -> dict:
    return {"type": "figure", "figure": {"kind": "other", "description": "The diagram in the file's solution",
                                         "labels": [], "caption": "", "ref": ref, "new_drawing": False}}


def _same(text) -> str:
    return re.sub(r"[\s_^{}•●▪◦‣∙·*]+", "", str(text or "")).casefold()


FIRST = "\u0001"          # as a "figure_after" line: the picture opens the part (it follows the question's label)


def _placed(blocks: list[dict], figures: list[dict] | None, after: list[str] | None) -> list[dict]:
    """The part's blocks with the file's diagrams where the file draws them: after the line printed
    just above each (``after``; FIRST: before every line), else at the end of the part."""
    blocks = list(blocks)
    opening = 0
    for index, ref in enumerate(figures or []):
        line = (after or [])[index] if index < len(after or []) else ""
        if line == FIRST:
            blocks.insert(opening, _figure_block(ref))
            opening += 1
            continue
        anchor = _same(line)
        spot = None
        if anchor:
            for n, block in enumerate(blocks):
                words = _same(f"{block.get('marker') or ''}{block.get('label') or ''}{block.get('text') or ''}")
                if block.get("type") != "figure" and words and (anchor.endswith(words) or words.endswith(anchor)):
                    spot = n
        blocks.insert(len(blocks) if spot is None else spot + 1, _figure_block(ref))
    return blocks


def _unlabelled(text) -> str:
    return _CHOICE_LABEL.sub("", _BULLET.sub("", str(text or "")).strip(), count=1)


def _lines(text) -> list[str]:
    return [line for line in (_BULLET.sub("", part).strip() for part in str(text or "").split("\n")) if line]


def _ans(found: dict, language: str) -> tuple[list[str], bool]:
    """(the Ans lines in the file's words, whether the solution has an OR part)."""
    from .answer import CHOICE_WORDS

    main, other = CHOICE_WORDS.get(language, CHOICE_WORDS["english"])
    if found.get("or_answer") or found.get("or_points"):
        first = " ".join(_unlabelled(line) for line in _lines(found.get("answer")))
        second = " ".join(_unlabelled(line) for line in _lines(found.get("or_answer")))
        return [f"{main}: {first}".strip(), f"{other}: {second}".strip()], True
    return _lines(found.get("answer")), False


def formatted(question: dict, found: dict, language: str, figures: list[dict] | None = None,
              or_figures: list[dict] | None = None) -> dict:
    """A solved question's answer made from the file alone: no PW AI call, so nothing can be reworded
    and nothing is waited for (the user, 14 Dec 2026: "content is already there you have to just
    formati it in cpy style"). ``figures`` and ``or_figures`` are the file's own drawings for the
    main answer and for its OR part (REFs); ``found`` may say after which line each is drawn
    ("figure_after", "or_figure_after")."""
    ans, choice = _ans(found, language)
    blocks = _placed(_point_blocks(found.get("points")), figures, found.get("figure_after"))
    if choice:
        blocks += [{"type": "or"}] + _placed(_point_blocks(found.get("or_points")), or_figures,
                                            found.get("or_figure_after"))
    else:
        blocks += [_figure_block(ref) for ref in or_figures or []]
    return {"number": str(question["number"]), "ans": ans, "blocks": blocks}


def from_key(entry: dict, question: dict, found: dict, language: str) -> dict:
    """The answer printed from the file itself: its final answer as the Ans line, its points in order
    as blocks. Figure blocks PW AI placed are kept at the end of their part. A question whose
    solution has an OR part prints both, whether or not the file prints the two questions."""
    from .answer import _part_range

    blocks = list(entry.get("blocks") or [])
    figures_main = [b for b in blocks[slice(*_part_range(blocks, "main"))] if b.get("type") == "figure"]
    figures_or = [b for b in blocks[slice(*_part_range(blocks, "or"))] if b.get("type") == "figure"] \
        if any(b.get("type") == "or" for b in blocks) else []
    ans, choice = _ans(found, language)
    if choice:
        new = _point_blocks(found.get("points")) + figures_main + [{"type": "or"}] + \
            _point_blocks(found.get("or_points")) + figures_or
    else:
        new = _point_blocks(found.get("points")) + figures_main + figures_or
    return {**entry, "ans": ans or list(entry.get("ans") or []), "blocks": new}
