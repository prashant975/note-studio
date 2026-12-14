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
_STEP = re.compile(r"^\s*(?:step\s*)?(\d{1,2})\s*[.):]\s*(.+)$", re.I | re.S)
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
    pieces = [found.get("answer") or "", *(found.get("points") or []),
              found.get("or_answer") or "", *(found.get("or_points") or [])]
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
            missing += source[a:b]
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


def _block(point: str) -> dict:
    """One verified point as a block, its words untouched."""
    text = str(point or "").strip()
    if _EQUATION.match(text):
        return {"type": "equation", "text": text}
    step = _STEP.match(text)
    if step:
        return {"type": "step", "marker": f"{step.group(1)}.", "label": "", "text": step.group(2).strip()}
    lead = _LEAD.match(text)
    if lead and len(lead.group(1).split()) <= 8 and "[[" not in lead.group(1):
        return {"type": "bullet", "label": lead.group(1).strip() + ":", "text": lead.group(2).strip()}
    return {"type": "text", "text": text}


def from_key(entry: dict, question: dict, found: dict, language: str) -> dict:
    """The answer printed from the file itself: its final answer as the Ans line, its points in order
    as blocks. Figure blocks PW AI placed are kept at the end of their part."""
    from .answer import CHOICE_WORDS, _part_range

    main, other = CHOICE_WORDS.get(language, CHOICE_WORDS["english"])
    blocks = list(entry.get("blocks") or [])
    figures_main = [b for b in blocks[slice(*_part_range(blocks, "main"))] if b.get("type") == "figure"]
    figures_or = [b for b in blocks[slice(*_part_range(blocks, "or"))] if b.get("type") == "figure"] \
        if any(b.get("type") == "or" for b in blocks) else []
    choice = bool(question.get("or")) and (found.get("or_answer") or found.get("or_points"))
    if choice:
        ans = [f"{main}: {found.get('answer') or ''}".strip(), f"{other}: {found.get('or_answer') or ''}".strip()]
        new = [_block(p) for p in found.get("points") or [] if str(p).strip()] + figures_main + [{"type": "or"}] + \
            [_block(p) for p in found.get("or_points") or [] if str(p).strip()] + figures_or
    else:
        ans = [line for line in str(found.get("answer") or "").split("\n") if line.strip()] or list(entry.get("ans") or [])
        new = [_block(p) for p in found.get("points") or [] if str(p).strip()] + figures_main
    return {**entry, "ans": ans, "blocks": new}
