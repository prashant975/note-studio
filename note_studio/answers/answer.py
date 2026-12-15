"""Stage "notes": every question of the PAPER answered by PW AI, section by section -> COPY.

    1 batches   the paper's questions by section, at most 10 questions or 40 marks a batch
    2 answer    one PW AI call a batch ("answers <section>"): the paper file (and the key
                file), then the batch's questions and the key's answers for them; up to 3
                batches at a time. Questions left out are asked once more on their own.
                Each batch is saved (answers-01.json ...) with what it was made from:
                Try again reuses it and pays nothing for it again
    3 tidy      answers matched to the paper's numbers; unknown block kinds made "text" or
                dropped; Main/OR lines labelled; MCQ lines as "(b) option text"
    4 key       with an answer key, an MCQ letter that differs from the key's is replaced
                by the key's answer and listed in the doubts (the key is followed exactly)
    5 assemble  header, title, sections in paper order, each figure request numbered f1, f2 ...
                in question order (its REF kept only when it points at a real picture), the
                doubts in COPY["doubts"] (the Word writer ignores that key); then
                model.validate_copy, repairing what can be repaired

The system prompt asks for the reference's answer grammar (SPEC.md §1.7) and the "better"
checklist (§3), and names the reference's science errors (§2.2) so none is repeated.
The ``diagrams`` choice (draw / box) does not change the figure requests: the figures
step decides how each one is made, so it is not part of a saved batch's identity.
"""
from __future__ import annotations

import contextvars
import copy as copying
import hashlib
import json
import re
from concurrent.futures import CancelledError, ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path

from ..typeset.ai import AIError
from . import exact, model

MAX_QUESTIONS = 10           # a batch: at most this many questions ...
MAX_MARKS = 40                # ... or this many marks
PARALLEL = 3                  # batches asked at the same time
SUBTITLES = {"english": "Solved Answer Copy", "hindi": "हल सहित उत्तर पुस्तिका", "sanskrit": "हल सहित उत्तर पुस्तिका"}
CHOICE_WORDS = {"english": ("Main", "OR"), "hindi": ("मुख्य", "अथवा"), "sanskrit": ("मुख्य", "अथवा")}
BOTH_SUFFIX = {"english": " (Main & OR)", "hindi": " (मुख्य एवं अथवा)", "sanskrit": " (मुख्य एवं अथवा)"}
FIGURE_WORD = {"english": "Fig.", "hindi": "चित्र", "sanskrit": "चित्र"}
KEY_WORDS = {"answer_key": "answer key (final answers only)", "marking_scheme": "marking scheme (value points)",
             "solutions": "solutions (worked answers)"}
OPTION_KINDS = ("mcq", "assertion_reason")
_BLOCK_ALIASES = {"heading": "subhead", "subheading": "subhead", "sub_heading": "subhead", "point": "bullet",
                  "item": "step", "numbered": "step", "formula": "equation", "reaction": "equation",
                  "result": "final", "paragraph": "text", "diagram": "figure", "image": "figure", "separator": "or"}
_CHOICE_END = r"\s*\**(?:\s*[:：]|\s+[—–-]\s)\s*"
_MAIN_PREFIX = re.compile(r"^\s*\**\s*(?:main(?:\s+question)?|मुख्य(?:\s+प्रश्न)?)" + _CHOICE_END, re.I)
_OR_PREFIX = re.compile(r"^\s*\**\s*(?:or(?:\s+question)?|अथवा(?:\s+प्रश्न)?)" + _CHOICE_END, re.I)
_OR_INSIDE = re.compile(r"\s+(?:OR(?:\s+Question)?|अथवा(?:\s+प्रश्न)?)\s*[:：]\s*")
_KEY_LEAD = re.compile(r"^\s*(?:option|ans(?:wer)?|correct\s+option|उत्तर|विकल्प)\s*[:.\-–]?\s*", re.I)
_LETTER_BRACKET = re.compile(r"^\s*\(\s*([^\s()]{1,4})\s*\)\s*(.*)$", re.S)
_LETTER_MARK = re.compile(r"^\s*([A-Za-zक-ह])\s*[.)]\s*(.*)$", re.S)
_LETTER_ALONE = re.compile(r"^\s*([A-Za-zक-ह])\s*$")
_FIG_PREFIX = re.compile(r"^\s*(?:fig(?:ure)?\.?|चित्र)\s*\d+\s*[:.\-–]\s*", re.I)
_LABEL_LEAD = re.compile(r"^\s*(?:\*\*)?([^:：*]{0,39}[^\s:：\d*])(?:\*\*)?\s?[:：](?:\*\*)?\s+(\S.*)$", re.S)


# --------------------------------------------------------------------------- shared helpers (checks.py uses them)
def language_of(paper: dict) -> str:
    value = str((paper or {}).get("language") or "english").strip().lower()
    return value if value in model.LANGUAGES else "english"


def number_key(value) -> str:
    """A question number as compared: "Q.5" / "5." / "Question 5" / "प्रश्न 5" -> "5"."""
    text = str(value or "").strip()
    text = re.sub(r"^(?:q(?:uestion|ues)?\.?|प्रश्न|प्र\.)\s*", "", text, flags=re.I)
    return re.sub(r"[\s.:)\]]+$", "", text).replace(" ", "").casefold()


def option_letter(line: str) -> tuple[str, str]:
    """("b", "Displacement reaction") from "(b) Displacement reaction", "b) …", "b. …", "Option (b)";
    ("", line) when the line does not start with an option letter."""
    text = _KEY_LEAD.sub("", str(line or "").strip())
    for pattern in (_LETTER_BRACKET, _LETTER_MARK):
        found = pattern.match(text)
        if found:
            return found.group(1).strip(".").casefold(), found.group(2).strip()
    found = _LETTER_ALONE.match(text)
    if found:
        return found.group(1).casefold(), ""
    return "", str(line or "").strip()


def letter_key(letter) -> str:
    """An option letter as printed ("(b)", "B.", "b") -> "b"."""
    return re.sub(r"[\s().\[\]]", "", str(letter or "")).casefold()


def split_choice(line: str) -> tuple[str, str]:
    """("main" | "or" | "", the line without its "Main:" / "OR:" prefix)."""
    text = str(line or "")
    for which, pattern in (("main", _MAIN_PREFIX), ("or", _OR_PREFIX)):
        found = pattern.match(text)
        if found:
            return which, text[found.end():].strip()
    return "", text.strip()


def find_option(options: list, letter: str) -> dict | None:
    return next((o for o in options or [] if letter and letter_key(o.get("letter")) == letter), None)


def numbers_words(numbers: list) -> str:
    """["12", "13", "15"] -> "12–13, 15" (runs of whole numbers joined by a dash)."""
    shown, run = [], []

    def close():
        if run:
            shown.append(run[0] if len(run) == 1 else f"{run[0]}–{run[-1]}")
            run.clear()

    for number in [str(n) for n in numbers]:
        if run and number.isdigit() and run[-1].isdigit() and int(number) == int(run[-1]) + 1:
            run.append(number)
            continue
        close()
        run.append(number)
    close()
    return ", ".join(shown)


def _hash(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")).hexdigest()


def _line(value) -> str:
    return " ".join(str(value or "").split())


def marks_of(question: dict) -> float:
    try:
        return float(question.get("marks") or 0)
    except (TypeError, ValueError):
        return 0.0


# --------------------------------------------------------------------------- 1 batches
def batches(paper: dict) -> list[list[dict]]:
    """The paper's questions in order, cut at each new section and at MAX_QUESTIONS / MAX_MARKS."""
    groups: list[list[dict]] = []
    current: list[dict] = []
    marks, section = 0.0, None
    for question in (paper or {}).get("questions") or []:
        here, worth = str(question.get("section") or ""), marks_of(question)
        if current and (here != section or len(current) >= MAX_QUESTIONS or marks + worth > MAX_MARKS):
            groups.append(current)
            current, marks = [], 0.0
        current.append(question)
        marks += worth
        section = here
    if current:
        groups.append(current)
    return groups


# --------------------------------------------------------------------------- 2 the request
def _paper_name(paper: dict) -> str:
    name = model.header_line(paper) or str(paper.get("subject") or "the question paper")
    year = str(paper.get("year") or "").strip()
    return f"{name} ({year})" if year else name


def _language_rules(language: str) -> list[str]:
    main, other = CHOICE_WORDS[language]
    if language == "hindi":
        return [
            "- Write every answer in Hindi, in Devanagari script, in the Hindi of the board's Hindi-medium NCERT "
            "textbooks (their terms, e.g. प्रकाश-संश्लेषण, अपचयन, परावर्तन). Labels are in Hindi too: "
            '"कारण:", "परिभाषा:", "उदाहरण:", "दिया है:", "सूत्र:", "प्रतिस्थापन:", "(क) क्यों नहीं:".',
            f'- Internal choice words: ans lines "{main}: …" and "{other}: …"; subheads '
            f'"{main} प्रश्न — <विषय>:" and "{other} प्रश्न — <विषय>:".',
            "- Chemical formulas, symbols, units, numbers and maths tags stay as they are (never translated)."]
    if language == "sanskrit":
        return [
            "- Write every answer in Sanskrit, in Devanagari script, correct in sandhi, samasa and vibhakti, as the "
            'board\'s NCERT Sanskrit textbooks write it. Labels are in Sanskrit too ("कारणम्:", "उदाहरणम्:", '
            '"अर्थः:"). Where the paper asks for an answer in Hindi (a translation, a meaning), write that part in Hindi.',
            f'- Internal choice words: ans lines "{main}: …" and "{other}: …"; subheads '
            f'"{main} प्रश्न — <विषय>:" and "{other} प्रश्न — <विषय>:".']
    return ["- Write every answer in English with British spelling, -ise forms included (colour, sulphate, "
            "fertilisation, analyse, centre, aluminium, neutralise), as NCERT writes it.",
            f'- Internal choice words: ans lines "{main}: …" and "{other}: …"; subheads '
            '"Main Question — <topic>:" and "OR Question — <topic>:".']


def system(paper: dict, *, rules: str, key_kind: str, diagrams: str) -> str:
    """The instructions for every batch of this paper. ``diagrams`` (draw / box) does not change
    the figure requests: the figures step decides how each one is made."""
    language = language_of(paper)
    main, other = CHOICE_WORDS[language]
    board = str(paper.get("board") or "").strip() or "school board"
    level = f"Class {paper['class']}" if str(paper.get("class") or "").strip() else "the paper's class"
    key_words = KEY_WORDS.get(key_kind, "answer key") if key_kind else ""
    lines = [
        f"You are an experienced {board} examiner and subject teacher. You write the model answers of a solved "
        f"answer copy for this question paper: {_paper_name(paper)}. Write what a topper writes in the exam, scored "
        "full marks by the official marking scheme, in one fixed format.",
        "The user's message holds the question paper" + (f", the uploaded {key_words}" if key_words else "")
        + " and the questions to answer now (JSON: number, kind, marks, text, options, parts, choose, or). Answer "
        "every listed question, in the order given, and no other. Give each exactly the number it has in the JSON. "
        "Read each question in the paper itself as well: its figure, table, data and options.",
        "",
        "LANGUAGE",
        *_language_rules(language),
        f"- Use NCERT definitions and terms at {level} level. No words, ideas or methods above the class or "
        "outside the syllabus.",
        "",
        'THE ANS BLOCK ("ans": a list of lines)',
        "- The final answer(s) only, short, one line per sub-part: \"(a) …\", \"(b) …\". A one-part question has one line.",
        '- Write the answers and their working. Omit question text, printed marks such as [2] and "Ans." prefixes. '
        "Keep the original answer part labels, including Roman numerals.",
        f'- Internal choice (the question has "or"): answer BOTH. ans is exactly ["{main}: <final answer>", '
        f'"{other}: <final answer>"].',
        '- MCQ: the option letter in brackets plus the option\'s exact text, e.g. "(b) Displacement reaction".',
        "- Assertion–reason: the letter plus the option's wording. Use the paper's printed options; when it prints "
        "none, use CBSE's exact wording: (a) Both Assertion (A) and Reason (R) are true and Reason (R) is the correct "
        "explanation of Assertion (A). (b) Both Assertion (A) and Reason (R) are true, but Reason (R) is not the "
        "correct explanation of Assertion (A). (c) Assertion (A) is true, but Reason (R) is false. "
        "(d) Assertion (A) is false, but Reason (R) is true.",
        "- Numericals: the value with its unit and sign, e.g. \"v = −37.5 cm; m = −1.5\".",
        '- "suffix": leave it empty (the app sets it).',
        "",
        'THE EXPLANATION ("blocks", in order)',
        '- {"type": "subhead", "text": "(a) Tyndall Effect:"}: a heading inside the answer; it ends with ":".',
        '- {"type": "bullet", "label": "Definition:", "text": "…"}: every bullet has a short bold label ending with ":".',
        '- {"type": "step", "marker": "1.", "label": "Given:", "text": "…"}: numbered steps "1.", "2." … '
        '(never a bullet that starts "1.").',
        '- {"type": "equation", "text": "Zn(s) + CuSO_4(aq) → ZnSO_4(aq) + Cu(s)"}: one equation on its own line.',
        '- {"type": "final", "text": "∴ [[MATH_INLINE: v = -37.5\\,\\mathrm{cm}]]"}: a numerical\'s final result.',
        '- {"type": "text", "text": "…"}: a plain paragraph (letters, essays, notices, stories, translations), '
        "one block per paragraph or address line.",
        '- {"type": "table", "rows": [["Basis", "Acids", "Bases"], ["Taste", "Sour", "Bitter"]], "header": true}: '
        "only where the question asks for differences or a comparison.",
        '- {"type": "figure", "figure": {…}}: a diagram (see DIAGRAMS).',
        f'- {{"type": "or"}}: the line between the {main} answer and the {other} answer.',
        "Rules for the explanation:",
        "- It adds the reasons, the working and the points that earn the marks. It never repeats the Ans text.",
        '- Sub-parts always: a subhead "(a) <Title>:" then its bullets or steps. The same layout in every part.',
        f'- Internal choice: subhead "{"Main Question" if language == "english" else main + " प्रश्न"} — <topic>:", '
        f'its explanation, {{"type": "or"}}, subhead "{"OR Question" if language == "english" else other + " प्रश्न"}'
        ' — <topic>:", its explanation. A part\'s figures and equations stay inside that part.',
        '- MCQ: a "Reason:" bullet for the right option, then one short bullet "Why not (a), (c), (d):" giving a few '
        "words on each rejected option.",
        "- Assertion–reason: say whether A is true, whether R is true, and whether R explains A.",
        '- Numericals: step "1." "Given:" (only the data in the question; never invent a value), step "2." "Formula:", '
        'step "3." "Substitution:" with the working in equation blocks, then a "final" block with the unit and sign. '
        "If data the answer needs is missing from the question, say so in a bullet instead of inventing it.",
        "- Maths: each step of the working as a step or equation block, then a \"final\" block. Geometry proofs: "
        '"Given:", "To prove:", "Construction:", "Proof:" steps, a reason for every statement.',
        '- "Attempt any four of (a) to (e)" or any other choice inside a question: answer ALL the parts.',
        "- Case-based questions: one ans line and one subhead per part.",
        "- Map questions: the ans lines list the places to mark; the explanation gives each place one bullet "
        '(how to find it); add a figure of kind "map" whose labels are the place names.',
        "- Language papers (English, Hindi, Sanskrit): letters, applications, notices, essays, stories and "
        'paragraphs in "text" blocks in the board\'s set format (for a letter: sender\'s address, date, receiver, '
        "subject, salutation, body, closing), in the paper's language and within the word limit the question gives. "
        "Grammar and translation: the correct answer in ans, the rule or reason in a bullet. Literature: the points "
        "the marking scheme expects, with the text's own references.",
        "",
        "LENGTH (words in the ans and the explanation; equations, tables and diagrams not counted)",
        "- 1 mark: about 25 words (the answer and one short reason). 2 marks: about 40. 3 marks: 50–80. "
        "4 marks: 80–100. 5 marks: 80–120. A case-based question: each part by its own marks. With an internal "
        "choice, the Main and the OR answer each have this length. A composition follows the question's own word limit.",
        "- No padding, no history of the topic, no repeated points, no closing summary.",
        "",
        "FACTS",
        "- Check every fact, definition, number and unit against NCERT before writing it. Write NCERT's definitions "
        "word for word where NCERT gives one.",
        "- Errors found in an earlier copy that must never be repeated: \"~20 eV\" for the energy from burning one "
        "carbon atom (it is about 4 eV); self-pollination described as pollen reaching \"another flower on the same "
        "plant\" and cross-pollination as \"a flower on another plant\" (follow NCERT's own definitions exactly); "
        "oxides of sulphur and nitrogen said to come from incomplete combustion (they come from the sulphur and "
        "nitrogen in the fuel); a prism said to refract light at its triangular faces (light refracts at two of its "
        "rectangular faces); a summary line that disagrees with its own explanation. Avoid exactly that kind of error.",
        "- Use only the data the question gives; write a grid's or figure's letters unambiguously (\"element F of the "
        "grid\"); keep option letters, values and the number of sub-parts exactly as the paper prints them.",
        "",
        "NOTATION",
        "- Chemical equations: an \"equation\" block of their own, balanced, with state symbols (s), (l), (g), (aq), "
        "conditions written \"—(Heat)→\" (an em dash, the condition in brackets, an arrow), coefficients joined to the "
        "formula (2NaCl, 2H_2O, ½O_2). No colour notes inside an equation: describe colours in the text.",
        "- Formulas in text use this markup: H_2O, CO_2, SO_4^{2-}, Cu^{2+}, Na^+, e^-, CuSO_4·5H_2O (a middle dot, no "
        "spaces), ^{235}U, F_1. Never a formula written plain (H2O, CO2).",
        "- Maths: [[MATH_INLINE: latex]] inside a sentence; a displayed equation is an \"equation\" block whose whole "
        "text is one [[MATH_BLOCK: latex]]. Real LaTeX inside the tag; never nest tags; close every tag with ]]. "
        "Use these tags in final answer lines, explanations and table cells too. Use \\frac{a}{b} for fractions, "
        "\\lim_{x\\to a} for limits and x^{n} for mathematical powers, including in biology. "
        "Keep chemical formula subscripts and ionic charges in the chemical notation above. Outside the maths "
        "tags, use plain text.",
        "- **bold** for a key term in a bullet's text, sparingly. The minus sign is \"−\". Use the symbols "
        "→ ⇌ ↑ ↓ ∴ × ÷ ° Ω Δ λ μ π √ ≤ ≥ ≠ ±.",
        "",
        "DIAGRAMS",
        "- Give a figure wherever the question asks to draw, label, sketch, show or illustrate with a diagram, and "
        "wherever a board answer needs one (a ray diagram, a circuit, an apparatus, a labelled biology diagram, a "
        "graph, a structure, a map). Put its figure block at the right place inside its own part.",
        f"- figure = {{\"kind\": one of {', '.join(model.FIGURE_KINDS)}; \"description\": precise, for an illustrator: "
        "what is drawn, the view (front, side, sectional), the arrangement, each ray or arrow and its direction, "
        "NCERT style black line art; \"labels\": the exact short label words, in the answer's language; "
        "\"caption\": a short title (the copy numbers it); \"ref\": see below}.",
        "- ref: only when the question paper or the key file already shows this exact diagram. A PDF: "
        '{"file": "paper" or "key", "page": n, "box": [x0, y0, x1, y1]} with the box in 0–1000 of that page, '
        'enclosing the complete diagram including its labels, frame and legend. A Word file: '
        '{"file": "paper" or "key", "image": n}, where its text shows "[PICTURE n]". '
        "Always supply the reference when the required diagram is already present, using the key first if both "
        "files have it. The copy uses the exact drawing. If the source shows only a prompt and the answer needs "
        'a different figure, set "new_drawing": true and omit ref.',
    ]
    if key_kind in exact.FORMAT_KINDS:
        lines += [
            "",
            "THE FILE'S SOLUTIONS ARE VERIFIED: FORMAT THEM, NEVER CHANGE THEM",
            "- The team has verified every answer, explanation and step of the file's solutions. For every question "
            "they cover, your only job is the format: print the file's words exactly, in the file's order.",
            "- ans: the file's final answer, word for word. blocks: every explanation point, step and line of "
            "working the file gives, word for word, each number, sign and unit as the file writes it.",
            "- Never add a word: no labels, headings or subheads of your own (no \"Definition:\", \"Reason:\", "
            "\"Example:\", \"Why not\", \"Given:\", \"Formula:\"), no summary, no extra step, no diagram the file does "
            "not draw. Never leave out, shorten, merge, reorder or reword anything. Never correct the file, even "
            "where you think it is wrong: put that in \"doubts\" instead.",
            "- The format is yours to choose: a lead-in phrase the file itself ends with \":\" becomes that bullet's "
            "label (copied exactly), else the bullet's label is empty; the file's numbered working becomes steps; a "
            "displayed formula becomes an equation block; a table stays a table; formulas and maths use the "
            "notation below.",
            "- These rules win over every rule above for the questions the file solves: the label, subhead, MCQ "
            "(\"Reason\", \"Why not\"), numerical (\"Given\", \"Formula\", \"Substitution\"), LENGTH and FACTS rules "
            "apply only to a question the file does not solve, which you answer yourself.",
        ]
    elif key_words:
        lines += [
            "",
            f"THE UPLOADED {key_words.upper()}: FOLLOW IT EXACTLY",
            "- For every question it covers, the final answer is EXACTLY the key's: the same option letter and text, "
            "the same value, unit and sign.",
            "- The explanation uses the key's points in the key's words, arranged in this format (subheads, labelled "
            "bullets, steps). Add only what the format needs: labels, a step the key's working implies, a diagram the "
            "key draws or the question asks for. Nothing that contradicts the key.",
            "- When you believe the key is wrong, still print the key's answer and explain it as the key does, and add "
            "an entry to \"doubts\": {\"number\", \"doubt\": what you think is wrong and why, in one or two sentences}. "
            "A doubt never goes into the copy.",
            "- A question the key does not cover: answer it yourself.",
        ]
        if key_kind == "answer_key":
            lines.append("- This key gives final answers only: write the explanation yourself, consistent with them.")
    lines += [
        "",
        "DOUBTS",
        '- "doubts" also lists a question that seems misprinted or cannot be answered as printed (answer it as well '
        "as it can be answered). Otherwise leave \"doubts\" empty.",
    ]
    rules = str(rules or "").strip()
    if rules:
        lines += ["", "THE TEAM'S RULES (later rules win over earlier ones and over anything above, except an "
                      "uploaded key, which is always followed exactly):", rules]
    return "\n".join(lines)


def schema() -> dict:
    ref = {"type": "object", "properties": {
        "file": {"type": "string", "enum": ["paper", "key"]}, "page": {"type": "integer"},
        "box": {"type": "array", "items": {"type": "number"}}, "image": {"type": "integer"}}}
    figure = {"type": "object", "properties": {
        "kind": {"type": "string", "enum": list(model.FIGURE_KINDS)}, "description": {"type": "string"},
        "labels": {"type": "array", "items": {"type": "string"}}, "caption": {"type": "string"}, "ref": ref,
        "new_drawing": {"type": "boolean"}},
        "required": ["kind", "description", "labels", "caption"]}
    block = {"type": "object", "properties": {
        "type": {"type": "string", "enum": list(model.BLOCK_TYPES)}, "text": {"type": "string"},
        "label": {"type": "string"}, "marker": {"type": "string"},
        "rows": {"type": "array", "items": {"type": "array", "items": {"type": "string"}}},
        "header": {"type": "boolean"}, "figure": figure},
        "required": ["type"]}
    question = {"type": "object", "properties": {
        "number": {"type": "string"}, "suffix": {"type": "string"},
        "ans": {"type": "array", "items": {"type": "string"}}, "blocks": {"type": "array", "items": block}},
        "required": ["number", "ans", "blocks"]}
    doubt = {"type": "object", "properties": {"number": {"type": "string"}, "doubt": {"type": "string"}},
             "required": ["number", "doubt"]}
    return {"type": "object", "properties": {"questions": {"type": "array", "items": question},
                                             "doubts": {"type": "array", "items": doubt}},
            "required": ["questions", "doubts"]}


def _brief(question: dict) -> dict:
    """A question as the request shows it (empty fields left out)."""
    keep = ("number", "section", "kind", "marks", "marks_text", "text", "options", "parts", "choose", "or",
            "asks_diagram", "figure", "page")
    return {k: question[k] for k in keep if question.get(k) not in (None, "", [], {}, False)}


def key_answer(key: dict | None, number) -> dict | None:
    """The key's answer for one question number, or None."""
    answers = (key or {}).get("answers") or {}
    wanted = number_key(number)
    return next((a for n, a in answers.items() if number_key(n) == wanted and isinstance(a, dict)), None)


def _files_note(sources: dict) -> str:
    notes = []
    for role, label in (("paper", "question paper"), ("key", "answer key")):
        source = (sources or {}).get(role)
        if source is None:
            continue
        if getattr(source, "kind", "") == "pdf":
            notes.append(f'The {label} ("{role}") is a PDF of {getattr(source, "pages", 0) or "several"} pages.')
        else:
            notes.append(f'The {label} ("{role}") is a Word file; its pictures are marked [PICTURE n] in its text.')
    return " ".join(notes)


def _file_parts(sources: dict) -> list[dict]:
    """The paper's AI parts, then the key's (made once a run: they can be large)."""
    parts = list(sources["paper"].ai_parts())
    if sources.get("key") is not None:
        parts += list(sources["key"].ai_parts())
    return parts


def _parts(files: list[dict], sources: dict, key: dict | None, group: list[dict]) -> list[dict]:
    parts = list(files)
    section = str(group[0].get("section") or "")
    text = [_files_note(sources),
            f"Answer these {len(group)} question(s)" + (f" of Section {section}" if section else "")
            + ", in this order:",
            json.dumps([_brief(q) for q in group], ensure_ascii=False, indent=1)]
    unseen = [str(q["number"]) for q in group if q.get("kind") in OPTION_KINDS and len(q.get("options") or []) < 2]
    if unseen:
        # Here, not in the system text: saved answers stay reusable (a batch's identity is its system text).
        text.append(f"Question(s) {', '.join(unseen)}: the file does not show the options. Give the right option's "
                    "letter and text exactly as the key or the solutions give them, and write no \"Why not\" bullet: "
                    "never guess what the other options were.")
    if key:
        answers = {str(q["number"]): key_answer(key, q["number"]) for q in group}
        answers = {n: a for n, a in answers.items() if a}
        if answers:
            text += ["The uploaded key's answers for these questions (follow them exactly):",
                     json.dumps(answers, ensure_ascii=False, indent=1)]
        else:
            text.append("The uploaded key has no answers for these questions: answer them yourself.")
    parts.append({"text": "\n\n".join(t for t in text if t)})
    return parts


# --------------------------------------------------------------------------- 3 tidy one answer
def _option_line(line: str, options: list) -> str:
    """"b) displacement" / "(B)" -> "(b) Displacement reaction" (the option's own letter and text)."""
    letter, rest = option_letter(line)
    option = find_option(options, letter)
    if option is None:
        return line
    shown = re.sub(r"[\s().\[\]]", "", str(option.get("letter") or ""))
    return f"({shown}) {rest or _line(option.get('text'))}".strip()


def _ans_lines(raw, question: dict, language: str) -> list[str]:
    lines = [raw] if isinstance(raw, str) else raw if isinstance(raw, list) else []
    lines = [_line(x) for x in lines if isinstance(x, (str, int, float)) and _line(x)]
    if question.get("or"):
        if len(lines) == 1 and _OR_INSIDE.search(lines[0]):             # "Main: … OR: …" on one line
            first, second = _OR_INSIDE.split(lines[0], maxsplit=1)
            lines = [first, f"OR: {second}"]
        main, other = CHOICE_WORDS[language]
        found = [split_choice(x) for x in lines]
        if len(lines) == 2 and not any(which for which, _ in found):
            found = [("main", found[0][1]), ("or", found[1][1])]
        lines = [f"{main}: {rest}" if which == "main" else f"{other}: {rest}" if which == "or" else rest
                 for which, rest in found]
    if question.get("kind") in OPTION_KINDS:
        tidied = []
        for line in lines:
            which, rest = split_choice(line)
            options = ((question.get("or") or {}).get("options") if which == "or" else None) or question.get("options")
            prefix = line[:len(line) - len(rest)] if which else ""
            tidied.append(prefix + _option_line(rest, options or []))
        lines = tidied
    return lines


def _label_split(text: str) -> tuple[str, str]:
    """"Reason: Zinc is …" -> ("Reason:", "Zinc is …") when the part before the colon is a short
    label (never a ratio such as "3 : 1" or a time such as "10:30")."""
    found = _LABEL_LEAD.match(text)
    if found and len(found.group(1).split()) <= 6 and "[[" not in found.group(1):
        return f"{found.group(1).strip()}:", found.group(2).strip()
    return "", text


def _with_colon(label: str) -> str:
    label = label.strip().strip("*").strip()
    if not label:
        return ""
    return label if label.endswith((":", "：", "?")) else f"{label.rstrip('-–— ')}:"


def _figure_request(block: dict) -> dict | None:
    raw = block.get("figure") if isinstance(block.get("figure"), dict) else block
    description = _line(raw.get("description"))
    if not description:
        return None
    kind = str(raw.get("kind") or "").strip().lower()
    labels = []
    for label in raw.get("labels") or []:
        label = _line(label)[:60]
        if label and label not in labels:
            labels.append(label)
    return {"kind": kind if kind in model.FIGURE_KINDS else "other", "description": description,
            "labels": labels[:24], "caption": _line(raw.get("caption")), "ref": raw.get("ref"),
            "new_drawing": raw.get("new_drawing") is True}


def _table_rows(rows) -> list[list[str]]:
    rows = [[_line(c) for c in row] for row in rows or [] if isinstance(row, list)]
    rows = [row for row in rows if any(row)]
    width = max((len(r) for r in rows), default=0)
    return [row + [""] * (width - len(row)) for row in rows]


def _blocks(raw, question: dict) -> list[dict]:
    """PW AI's blocks in the copy's shapes; unknown kinds with text become "text", empty ones go."""
    out: list[dict] = []
    seen_or, steps = False, 0
    for block in raw if isinstance(raw, list) else []:
        if not isinstance(block, dict):
            continue
        kind = str(block.get("type") or "").strip().lower()
        kind = _BLOCK_ALIASES.get(kind, kind)
        text = str(block.get("text") or "").strip()
        if kind not in model.BLOCK_TYPES:
            kind = "text" if text else "figure" if isinstance(block.get("figure"), dict) else ""
        if kind == "figure":
            request = _figure_request(block)
            if request:
                out.append({"type": "figure", "figure": request})
        elif kind == "or":
            if question.get("or") and not seen_or:
                out.append({"type": "or"})
                seen_or, steps = True, 0
        elif kind == "table":
            rows = _table_rows(block.get("rows"))
            if rows:
                out.append({"type": "table", "rows": rows, "header": block.get("header") is not False})
        elif kind == "text":
            out += [{"type": "text", "text": _line(p)} for p in re.split(r"\n+", text) if _line(p)]
        elif kind == "bullet":
            label, body = _with_colon(_line(block.get("label"))), _line(text)
            if not label:
                label, body = _label_split(body)
            if label or body:
                out.append({"type": "bullet", "label": label, "text": body})
        elif kind == "step":
            marker, label, body = _line(block.get("marker")), _with_colon(_line(block.get("label"))), _line(text)
            if not marker:
                found = re.match(r"^(\(?[0-9ivxa-z]{1,4}[.)])\s+(.*)$", body)
                if found:
                    marker, body = found.group(1), found.group(2)
            if not label:
                label, body = _label_split(body)
            if label or body:
                steps += 1
                out.append({"type": "step", "marker": marker or f"{steps}.", "label": label, "text": body})
        elif kind == "subhead":
            if text:
                out.append({"type": "subhead", "text": _with_colon(_line(text))})
                steps = 0
        elif text:
            out.append({"type": kind, "text": _line(text)})
    return out


def _entry(raw: dict, question: dict, language: str) -> dict | None:
    """One answer in the copy's shapes (figure blocks still carry their request), or None
    when it has no answer line."""
    ans = _ans_lines(raw.get("ans"), question, language)
    if not ans:
        return None
    return {"number": str(question["number"]), "ans": ans, "blocks": _blocks(raw.get("blocks"), question)}


def _matched(found, group: list[dict], language: str) -> tuple[dict, list[dict]]:
    """({number key: entry}, doubts) for the questions of ``group`` that PW AI answered."""
    wanted = {number_key(q["number"]): q for q in group}
    entries: dict = {}
    raw_questions = (found.get("questions") or found.get("answers")) if isinstance(found, dict) else None
    for raw in raw_questions if isinstance(raw_questions, list) else []:
        if not isinstance(raw, dict):
            continue
        key = number_key(raw.get("number"))
        if key in wanted and key not in entries:
            entry = _entry(raw, wanted[key], language)
            if entry:
                entries[key] = entry
    doubts = []
    raw_doubts = found.get("doubts") if isinstance(found, dict) else None
    for raw in raw_doubts if isinstance(raw_doubts, list) else []:
        if isinstance(raw, dict) and number_key(raw.get("number")) in wanted and _line(raw.get("doubt")):
            doubts.append({"number": str(wanted[number_key(raw["number"])]["number"]), "doubt": _line(raw["doubt"])})
    return entries, doubts


# --------------------------------------------------------------------------- 2 the calls
@dataclass
class _Batch:
    n: int
    group: list
    identity: str
    path: Path

    def numbers(self) -> list[str]:
        return [str(q["number"]) for q in self.group]


def _identity(group: list[dict], paper: dict, key: dict | None, system_text: str, rules: str) -> str:
    return _hash({"revision": model.REVISION, "numbers": [str(q["number"]) for q in group], "paper": _hash(paper),
                  "key": _hash(key), "system": _hash(system_text), "rules": str(rules or "")})


def _saved(batch: _Batch) -> dict | None:
    try:
        found = json.loads(batch.path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(found, dict) or found.get("identity") != batch.identity:
        return None
    have = {number_key(e.get("number")) for e in found.get("questions") or [] if isinstance(e, dict)}
    return found if all(number_key(n) in have for n in batch.numbers()) else None


def _missing_words(numbers: list[str]) -> str:
    shown = numbers_words(numbers)
    many = len(numbers) > 1
    return (f"Question{'s' if many else ''} {shown} could not be answered. "
            "Press Try again: answers already written are reused.")


@dataclass
class _Request:
    """What every batch's call shares in one run."""
    session: object
    models: list
    system: str
    paper: dict
    key: dict | None
    sources: dict
    files: list                 # the uploads' AI parts, made once
    note: str = ""              # more words for this asking (the verified answers asked again)

    def ask(self, kind: str, group: list[dict]) -> dict:
        parts = _parts(self.files, self.sources, self.key, group)
        if self.note:
            parts.append({"text": self.note})
        return self.session.json(kind, self.models, self.system, parts, schema())


def _asked(request: _Request, kind: str, group: list[dict]) -> tuple[dict, list[dict]]:
    """(entries, doubts) for ``group`` from one call. When PW AI's answer comes back cut off or not
    readable (a long batch of worked maths), the group is asked again in two halves, down to one
    question a call, so one long batch never stops the whole copy. A spent budget or a refused
    sign-in is never retried."""
    try:
        found = request.ask(kind, group)
    except AIError as exc:
        if exc.code in ("budget", "sign_in") or len(group) < 2:
            raise
        half = (len(group) + 1) // 2
        entries, doubts = _asked(request, kind, group[:half])
        more, more_doubts = _asked(request, kind, group[half:])
        return {**entries, **more}, doubts + more_doubts
    return _matched(found, group, language_of(request.paper))


def _answer_batch(request: _Request, batch: _Batch) -> dict:
    """One batch: one call (split in halves when its answer is cut off), one more for any question
    left out; saved, then returned."""
    section = str(batch.group[0].get("section") or "")
    kind = f"answers {section}".strip()
    entries, doubts = _asked(request, kind, batch.group)
    missing = [q for q in batch.group if number_key(q["number"]) not in entries]
    if missing:
        more, more_doubts = _asked(request, kind, missing)
        entries.update(more)
        doubts += more_doubts
        missing = [q for q in batch.group if number_key(q["number"]) not in entries]
    if missing:
        raise model.AnswerError(_missing_words([str(q["number"]) for q in missing]))
    unique = []
    for doubt in doubts:
        if doubt not in unique:
            unique.append(doubt)
    payload = {"identity": batch.identity, "numbers": batch.numbers(),
               "questions": [entries[number_key(q["number"])] for q in batch.group], "doubts": unique}
    batch.path.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    return payload


def _worst(errors: list[BaseException]) -> BaseException:
    """The error that matters most: a spent budget or a refused sign-in, else the first."""
    return next((e for e in errors if getattr(e, "code", "") in ("budget", "sign_in")), errors[0])


def _ask_all(request: _Request, todo: list[_Batch], say) -> dict:
    """The batches to write, PARALLEL at a time, each thread in a copy of this run's context
    (pw_access keeps the run's details in contextvars). A spent budget or a refused sign-in
    stops the batches not yet started."""
    results, errors = {}, []
    say(f"Writing the answers: {len(todo)} part{'s' if len(todo) != 1 else ''}, up to {PARALLEL} at a time")
    with ThreadPoolExecutor(max_workers=max(1, min(PARALLEL, len(todo))), thread_name_prefix="answers") as pool:
        futures = {pool.submit(contextvars.copy_context().run, _answer_batch, request, batch): batch for batch in todo}
        for future in as_completed(futures):
            batch = futures[future]
            try:
                results[batch.n] = future.result()
            except CancelledError:
                continue
            except Exception as exc:                     # noqa: BLE001 - the worst one is raised below
                errors.append(exc)
                if getattr(exc, "code", "") in ("budget", "sign_in"):
                    for other in futures:
                        other.cancel()
                continue
            say(f"Answers written for questions {numbers_words(batch.numbers())}")
    if errors:
        raise _worst(errors)
    return results


# --------------------------------------------------------------------------- 4 the key
def _part_range(blocks: list[dict], which: str) -> tuple[int, int]:
    """(start, end) of the Main or the OR part's blocks."""
    cut = next((i for i, b in enumerate(blocks) if b.get("type") == "or"), None)
    if cut is None:
        return 0, len(blocks)
    return (0, cut) if which == "main" else (cut + 1, len(blocks))


def _follow_key(entry: dict, question: dict, answer: dict, language: str) -> list[dict]:
    """An MCQ letter that differs from the key's: the key's answer is printed, PW AI's
    explanation of that part is left out (it argued for the other option), and a doubt says so."""
    doubts = []
    if question.get("kind") not in OPTION_KINDS:
        return doubts
    checks = [("main", question.get("options") or [], answer.get("answer"))]
    if question.get("or"):
        checks.append(("or", (question.get("or") or {}).get("options") or [], answer.get("or_answer")))
    for which, options, key_text in checks:
        key_letter, _rest = option_letter(_line(key_text))
        if not options or find_option(options, key_letter) is None:
            continue
        for index, line in enumerate(entry["ans"]):
            part, rest = split_choice(line)
            if question.get("or") and part != which:
                continue
            letter, _ = option_letter(rest)
            prefix = line[:len(line) - len(rest)] if part else ""
            if not letter:                                   # no option named: the key's answer is the answer
                entry["ans"][index] = prefix + _option_line(_line(key_text), options)
            elif letter != key_letter:
                entry["ans"][index] = prefix + _option_line(_line(key_text), options)
                start, end = _part_range(entry["blocks"], which)
                entry["blocks"][start:end] = []
                where = f" ({CHOICE_WORDS[language][1 if which == 'or' else 0]})" if question.get("or") else ""
                doubts.append({"number": str(question["number"]),
                               "doubt": f"PW AI chose ({letter}){where} but the key gives ({key_letter}). The key's "
                                        "answer is printed; PW AI's explanation, written for the other option, was "
                                        "left out."})
            break
    return doubts


# --------------------------------------------------------------------------- 5 assemble
def suffix(question: dict, language: str = "english") -> str:
    """" (Main & OR)" with an internal choice; " (a) to (d)" with lettered parts; else ""."""
    if question.get("or"):
        return BOTH_SUFFIX.get(language, BOTH_SUFFIX["english"])
    labels = [str(p.get("label") or "").strip() for p in question.get("parts") or [] if isinstance(p, dict)]
    labels = [label for label in labels if label]
    if len(labels) < 2:
        return ""

    def shown(label: str) -> str:
        inner = label.strip("().[] ")
        return f"({inner})"
    return f" {shown(labels[0])} to {shown(labels[-1])}"


def clean_ref(ref, sources: dict) -> dict | None:
    """A REF that points at a real picture of an uploaded file, or None."""
    if not isinstance(ref, dict) or ref.get("file") not in ("paper", "key"):
        return None
    source = (sources or {}).get(ref["file"])
    if source is None:
        return None
    try:
        if getattr(source, "kind", "") == "pdf":
            page = int(ref.get("page") or 0)
            box = [float(v) for v in ref.get("box") or []]
            pages = int(getattr(source, "pages", 0) or 0)
            if page < 1 or (pages and page > pages) or len(box) != 4:
                return None
            if max(box) <= 1.0:                                # given as 0-1 of the page
                box = [v * 1000 for v in box]
            if not all(0 <= v <= 1000 for v in box) or box[0] >= box[2] or box[1] >= box[3]:
                return None
            return {"file": ref["file"], "page": page, "box": [int(v) if float(v).is_integer() else round(v, 1)
                                                               for v in box]}
        image = int(ref.get("image") or 0)
        images = getattr(source, "images", None)
        if image < 1 or (isinstance(images, (list, tuple)) and image > len(images)):
            return None
        return {"file": ref["file"], "image": image}
    except (TypeError, ValueError):
        return None


def _sections(paper: dict) -> list[tuple[dict, list[dict]]]:
    """(section, its questions) in paper order; a question's unknown section gets its own."""
    order = [dict(s) for s in paper.get("sections") or [] if isinstance(s, dict)]
    found = {str(s.get("id") or ""): [] for s in order}
    for question in paper.get("questions") or []:
        ident = str(question.get("section") or "")
        if ident not in found:
            found[ident] = []
            order.append({"id": ident, "title": f"SECTION {ident}" if ident else ""})
        found[ident].append(question)
    return [(s, found[str(s.get("id") or "")]) for s in order if found[str(s.get("id") or "")]]


def _figure_refs(blocks: list[dict], question: dict, key_answer: dict | None, sources: dict) -> dict:
    """Recover an omitted reference when a single source drawing fits a single request."""
    requests = {i: block["figure"] for i, block in enumerate(blocks) if block.get("type") == "figure"}
    if not requests:
        return {}
    refs = {i: clean_ref(request.get("ref"), sources) for i, request in requests.items()}
    split = next((i for i, block in enumerate(blocks) if block.get("type") == "or"), len(blocks))
    choice = question.get("or") or {}
    key_refs = [] if choice else (key_answer or {}).get("figures") or []
    key_refs = [ref for value in key_refs if (ref := clean_ref(value, sources))]
    groups = (([i for i in requests if i < split], key_refs or [question.get("figure")]),
              ([i for i in requests if i > split], [choice.get("figure")]))
    for group, candidates in groups:
        if len(group) != 1:
            continue
        i = group[0]
        if refs[i] is None and not requests[i].get("new_drawing") and len(candidates) == 1:
            refs[i] = clean_ref(candidates[0], sources)
    return refs


def _same_picture(one: dict | None, other: dict | None) -> bool:
    """Whether two REFs show the same picture: the same Word picture, or boxes of one page that share
    a third of the smaller one."""
    if not one or not other or one.get("file") != other.get("file"):
        return False
    if "image" in one or "image" in other:
        return one.get("image") == other.get("image")
    if one.get("page") != other.get("page"):
        return False
    a, b = one["box"], other["box"]
    shared = max(0.0, min(a[2], b[2]) - max(a[0], b[0])) * max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    smaller = min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1]))
    return smaller > 0 and shared / smaller >= 1 / 3


def _file_pictures(blocks: list[dict], key_answer: dict | None, sources: dict) -> list[dict]:
    """The blocks with every picture of the file's own solution: one the answer left out is put where the
    file draws it (15 Dec 2026: a map, a photograph and a solutions file's figures were in the uploads and
    not in the copies). A drawing the answer asks for without pointing at the file is the file's picture."""
    if not key_answer:
        return blocks
    split = next((i for i, block in enumerate(blocks) if block.get("type") == "or"), len(blocks))
    parts = []
    for part, name, follows in ((blocks[:split], "figures", "figure_after"),
                                (blocks[split:], "or_figures", "or_figure_after")):
        wanted = [(ref, line) for value, line in zip(key_answer.get(name) or [],
                                                     list(key_answer.get(follows) or []) + [""] * 99)
                  if (ref := clean_ref(value, sources))]
        used = [clean_ref((block.get("figure") or {}).get("ref"), sources) for block in part
                if block.get("type") == "figure"]
        missing = [(ref, line) for ref, line in wanted if not any(_same_picture(ref, had) for had in used)]
        part = [dict(block) for block in part]
        for block in part:
            if not missing:
                break
            if block.get("type") == "figure" and clean_ref((block.get("figure") or {}).get("ref"), sources) is None:
                ref, _line = missing.pop(0)
                block["figure"] = {**block["figure"], "ref": ref, "new_drawing": False}
        if missing:
            head = part[:1] if part and part[0].get("type") == "or" else []
            part = head + exact._placed(part[len(head):], [ref for ref, _ in missing], [line for _, line in missing])
        parts.append(part)
    return parts[0] + parts[1]


def assemble(paper: dict, entries: dict, key: dict | None, sources: dict, doubts: list[dict]) -> dict:
    """The COPY from the answers ({number key: entry}), in paper order."""
    language = language_of(paper)
    figures: dict = {}
    doubts = list(doubts)
    sections = []
    for section, questions in _sections(paper):
        shown = []
        for question in questions:
            entry = copying.deepcopy(entries[number_key(question["number"])])
            answer = key_answer(key, question["number"]) if key else None
            if answer:
                doubts += _follow_key(entry, question, answer, language)
            entry["blocks"] = _file_pictures(entry["blocks"], answer, sources)
            refs = _figure_refs(entry["blocks"], question, answer, sources)
            blocks = []
            for i, block in enumerate(entry["blocks"]):
                if block.get("type") != "figure":
                    blocks.append(block)
                    continue
                request = block["figure"]
                ident = f"f{len(figures) + 1}"
                caption = _FIG_PREFIX.sub("", request.get("caption") or "").strip()
                figures[ident] = {"kind": request["kind"], "description": request["description"],
                                  "labels": request["labels"],
                                  "caption": f"{FIGURE_WORD[language]} {len(figures) + 1}" + (f": {caption}" if caption else ""),
                                  "ref": refs[i], "question": str(question["number"])}
                blocks.append({"type": "figure", "id": ident})
            shown.append({"number": str(question["number"]), "suffix": suffix(question, language),
                          "marks": str(question.get("marks_text") or "").strip() or model.marks_text(question.get("marks")),
                          "ans": entry["ans"], "blocks": blocks})
        sections.append({"heading": model.section_heading(section), "questions": shown})
    order = {number_key(q["number"]): i for i, q in enumerate(paper.get("questions") or [])}
    doubts.sort(key=lambda d: order.get(number_key(d.get("number")), len(order)))
    return {"header": model.header_line(paper), "title": model.title_line(paper),
            "subtitle": SUBTITLES[language], "meta": model.meta_line(paper), "language": language,
            "sections": sections, "figures": figures, "doubts": doubts}


def _sound_block(block: dict, figures: dict) -> bool:
    kind = block.get("type") if isinstance(block, dict) else None
    if kind not in model.BLOCK_TYPES:
        return False
    if kind == "figure":
        return block.get("id") in figures
    if kind == "or":
        return True
    if kind == "table":
        rows = block.get("rows")
        return isinstance(rows, list) and bool(rows) and all(isinstance(r, list) and r for r in rows)
    return bool(str(block.get("text") or "").strip() or (kind in ("bullet", "step") and str(block.get("label") or "").strip()))


def checked(copy: dict) -> dict:
    """The copy after model.validate_copy, with what can be repaired repaired (broken blocks
    dropped, figures nobody shows dropped); AnswerError in plain words if problems remain."""
    if model.validate_copy(copy):
        figures = copy.get("figures") if isinstance(copy.get("figures"), dict) else {}
        figures = {k: v for k, v in figures.items() if isinstance(v, dict) and v.get("kind") in model.FIGURE_KINDS}
        for question in model.copy_questions(copy):
            question["blocks"] = [b for b in question.get("blocks") or [] if _sound_block(b, figures)]
        shown = {b["id"] for q in model.copy_questions(copy) for b in q["blocks"] if b.get("type") == "figure"}
        copy["figures"] = {k: v for k, v in figures.items() if k in shown}
    problems = model.validate_copy(copy)
    if problems:
        more = f" (and {len(problems) - 1} more)" if len(problems) > 1 else ""
        raise model.AnswerError(f"The answer copy could not be put together: {problems[0]}{more} Press Try again.")
    return copy


# --------------------------------------------------------------------------- the stage
def write(get_session, models: list[str], paper: dict, key: dict | None, sources: dict, *, rules: str,
          diagrams: str, folder: Path, say) -> dict:
    """PAPER (+ KEY) -> COPY. ``get_session()`` is called only when a batch must be paid for;
    ``sources`` is {"paper": Source, "key": Source or None}."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    system_text = system(paper, rules=rules, key_kind=str((key or {}).get("kind") or ""), diagrams=diagrams)
    # A question the file solves is only formatted: its answer is made from the file's own words, here,
    # with no PW AI call (exact.formatted). PW AI writes only what the file does not solve.
    language = language_of(paper)
    direct: dict = {}
    for question in paper.get("questions") or []:
        found = exact.applies(key, question["number"])
        if found:
            refs, or_refs = ([ref for value in found.get(name) or [] if (ref := clean_ref(value, sources))]
                             for name in ("figures", "or_figures"))
            entry = exact.formatted(question, found, language, refs, or_refs)
            if entry["ans"]:
                direct[number_key(question["number"])] = entry
    groups = batches({**paper, "questions": [q for q in paper.get("questions") or []
                                             if number_key(q["number"]) not in direct]})
    if not groups and not direct:
        raise model.AnswerError("No questions were found in the question paper, so there is nothing to answer.")
    if direct:
        say(f"Formatting the file's own solutions for {len(direct)} question{'s' if len(direct) != 1 else ''} "
            "in the copy style (no AI needed: every word stays the file's)")
    saved, todo = {}, []
    for n, group in enumerate(groups, start=1):
        batch = _Batch(n, group, _identity(group, paper, key, system_text, rules), folder / f"answers-{n:02d}.json")
        found = _saved(batch)
        if found is None:
            todo.append(batch)
            continue
        saved[n] = found
        say(f"Reusing answers for questions {numbers_words(batch.numbers())} from the previous attempt")
    requests: list = []

    def request() -> _Request:
        if not requests:
            requests.append(_Request(get_session(), list(models or []), system_text, paper, key, sources,
                                     _file_parts(sources)))
        return requests[0]

    if todo:
        saved.update(_ask_all(request(), todo, say))
    entries, doubts = dict(direct), []
    for n in sorted(saved):
        for entry in saved[n]["questions"]:
            entries[number_key(entry["number"])] = entry
        doubts += [d for d in saved[n].get("doubts") or [] if isinstance(d, dict)]
    entries, kept = _verified(request, paper, key, entries, folder, system_text, say, made=set(direct))
    order = {number_key(q["number"]): str(q["number"]) for q in paper.get("questions") or []}
    kept["formatted"] = [order[n] for n in order if n in direct]
    copy = checked(assemble(paper, entries, key, sources, doubts))
    copy["exact"] = kept
    return copy


# --------------------------------------------------------------------------- 6 verified words kept
EXACT = "answers-exact.json"
EXACT_NOTE = ("These questions were answered before, but the answer changed the file's verified words. Write them "
              "again: the file's words exactly, only arranged in the format. What changed:\n{changes}")


def _verified(request, paper: dict, key: dict | None, entries: dict, folder: Path, system_text: str,
              say, made: set | None = None) -> tuple[dict, dict]:
    """(entries, what was done) - every answer the file solves keeps the file's words exactly: a changed
    one is asked once more, then printed from the file itself (exact.py)."""
    language = language_of(paper)
    kept = {"checked": [], "asked_again": [], "from_file": []}
    changed = []
    for question in paper.get("questions") or []:
        found = exact.applies(key, question["number"])
        entry = entries.get(number_key(question["number"]))
        if not found or entry is None:
            continue
        kept["checked"].append(str(question["number"]))
        if number_key(question["number"]) in (made or ()):
            continue                       # formatted from the file itself: its words by construction
        missing, added = exact.differences(entry, found)
        if missing or added:
            changed.append((question, found, exact.problem_words(missing, added)))
    if not changed:
        return entries, kept
    note = EXACT_NOTE.format(changes="\n".join(f"Q.{q['number']}: {words}" for q, _found, words in changed))
    ident = _hash({"system": _hash(system_text), "paper": _hash(paper), "key": _hash(key), "note": note})
    path = Path(folder) / EXACT
    try:
        again = json.loads(path.read_text(encoding="utf-8"))
        again = again if again.get("identity") == ident else None
    except (OSError, ValueError, AttributeError):
        again = None
    if again is None:
        say(f"Asking again for {len(changed)} answer(s) that changed the file's words")
        group = [q for q, _found, _words in changed]
        found_entries: dict = {}
        try:
            for start in range(0, len(group), 6):
                part = group[start:start + 6]
                more, _doubts = _asked(_with_note(request(), note), "answers again", part)
                found_entries.update(more)
        except AIError as exc:
            if exc.code in ("budget", "sign_in"):
                raise
        again = {"identity": ident, "questions": list(found_entries.values())}
        path.write_text(json.dumps(again, ensure_ascii=False, indent=1), encoding="utf-8")
    redone = {number_key(e.get("number")): e for e in again.get("questions") or [] if isinstance(e, dict)}
    for question, found, _words in changed:
        number = number_key(question["number"])
        entry = redone.get(number)
        if entry is not None and exact.differences(entry, found) == ([], []):
            entries[number] = entry
            kept["asked_again"].append(str(question["number"]))
        else:
            entries[number] = exact.from_key(entries[number], question, found, language)
            kept["from_file"].append(str(question["number"]))
    return entries, kept


def _with_note(request: _Request, note: str) -> _Request:
    from dataclasses import replace

    return replace(request, note=note)
