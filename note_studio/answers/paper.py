"""Stage "paper": the question paper (and an uploaded answer key) read by PW AI into a PAPER
(and a KEY), the shapes in model.py.

1. identity(): what the reading is made from: both files, the answer language, the team's
   rules, the prompts and model.REVISION. A reading saved with the same identity
   (folder/paper.json) is reused, so Try again pays nothing for this step.
2. Call 1, "question paper": PW AI reads the paper (the PDF itself, or the Word text and its
   pictures) and copies every question in order: number, section, marks, kind, text,
   options, parts, choices and where its figure is. It never solves anything. When the
   paper itself holds solutions, they come back too.
3. Call 2, "answer key", only when a key was uploaded: its answers and value points copied
   exactly, under the paper's question numbers. An uploaded key wins over the answers
   inside the paper. The paper's reading is saved before this call, so a failed key read
   does not pay for the paper again.
4. normalise() / normalise_key(): the answers made clean and safe: numbers as strings,
   marks as numbers, kinds and languages from model.py, boxes inside the page, pictures
   that exist, repeated questions left out (and said so).
5. check(): local findings for the report: numbering, marks totals, options, part marks,
   and with a key its code and which questions it answers."""
from __future__ import annotations

import hashlib
import json
import math
import re
from pathlib import Path
from typing import Callable

from ..typeset import ai
from . import model

CACHE = "paper.json"
STOPS = ("budget", "sign_in")          # AIError codes that stop the run as they are
PAPER_FAILED = "The question paper could not be read. Press Try again."
KEY_FAILED = "The answer key could not be read. Press Try again, or make the copy without the key."
KEY_KINDS = ("answer_key", "marking_scheme", "solutions")
PAPER_TOKENS = 65000
KEY_TOKENS = 65000

# --------------------------------------------------------------------------- prompts
PAPER_SYSTEM = """You read a school question paper and copy it into JSON, question by question, for a solved answer copy. Papers come from any board, class and subject: Science, Maths, Social Science, English, Hindi, Sanskrit and others. Do NOT answer or solve anything in this step.

The paper:
- board ("CBSE"), class in digits ("10", not "X"), subject ("Science"), code (the paper's code number, e.g. "31/1/1"), year ("2025"), set ("Set 2"), time ("3 hours"), max_marks (a number). Write "" (0 for max_marks) for anything the paper does not say.
- language: <LANGUAGE_RULE>
- sections: every section as printed, in order: id (its letter or number only: "A", "B", "क"), title as printed ("SECTION A"), note (its instruction line, e.g. "Questions 1 to 20 carry 1 mark each.").
- has_answers: true only when the file itself holds the answers or solutions (a solved paper, or a paper printed with its marking scheme). Then also fill answers, as described at the end; otherwise answers is [].

questions: every question, in the paper's order, none left out:
- number: as printed, in ordinary digits ("5", "36", "12A"), without "Q." or "Question". Every number must be different: if the numbering starts again in a new section, put the section id before it ("B1").
- section: the id of its section ("" when the paper has no sections).
- marks: the marks it carries (a number). For a case-based question, or one where only some parts are answered, the total a student can earn.
- kind: mcq, assertion_reason, very_short, short, long, case (passage-, source- or case-based, with sub-questions), numerical, map (locating or marking places on a map) or other.
- text: the whole question in the answer language, with everything needed to answer it: the passage, poem, extract, data or table (each table row on its own line, cells separated by " | "). For a case-based question the case goes here and each sub-question in parts.
- options: for mcq and assertion_reason, every option: letter as printed, in lower case ("a"), and its text. When the paper prints the assertion-reason options once for several questions, copy them into each of those questions. [] for other questions.
- parts: the sub-questions: label as printed ("(a)", "(i)"), text, and marks (0 when not printed). A choice inside one part ("(iii) ... OR (iii) ...") stays in that part's text, as "... OR ...". [] when there are none.
- choose: when only some parts are to be answered, the paper's words ("Attempt any four of (a) to (e)"), and choose_count the number to answer (4). List every part anyway. "" and 0 otherwise.
- or: the internal choice, when the paper prints "OR" between two whole questions: the second question's text, options, parts, figure and asks_diagram. null when there is none.
- figure: the question's own figure, diagram, graph, map or picture: <FIGURE_RULE>. null when it has none.
- asks_diagram: true when the question asks the student to draw, label or show something with a diagram, graph or map.
- page: the page where the question starts (0 when not known).

How to write:
- A bilingual paper prints every question in Hindi and in English. Write each question once, only in the answer language; never both.
- Copy the words exactly as printed. Correct nothing, add nothing, solve nothing.
- Formulas: subscripts with _ (H_2O), superscripts with ^ (x^2, Na^+, SO_4^{2-}, ^{235}U), braces around more than one character. Maths as [[MATH_INLINE: LaTeX]], e.g. [[MATH_INLINE: \\frac{a}{b}]]. Unicode for symbols: → ⇌ × ÷ ° Ω Δ λ μ π √ ≤ ≥ ≠ ±.
- Leave out the general instructions, headers, footers and page numbers.

answers (only when has_answers is true): one item for every question the file solves, in the file's order. The answer copy prints these items word for word, so copy every line the file prints for the question, in its order; never shorten, reword or leave a line out, and never write answers of your own:
- number.
- answer: the final answer exactly as the file gives it (every line of its ANSWER box for the main question, one per line); for an MCQ the option letter and its text, e.g. "(b) Displacement reaction".
- points: the file's explanation or worked steps for the main question, one item for each bullet, step, sub-heading and equation line, with its label ("(a) Breathing Rate Difference: The amount of ..."); [] when none.
- or_answer, or_points: the same for the internal choice: everything the file prints for this question under "OR", "OR PART" or "अथवा", and the "OR:" line of its final answer. A question the file marks "Main & OR" has both parts: never leave the OR part out. "" and [] when the question has no choice.
- figures: every diagram the file draws in the main part's explanation, given like figure; or_figures: the same for the OR part.
A file that prints only the solutions (each question's number and marks, then its explanation and answer) does not print the questions: give such a question text "", and never write a question from its solution."""

KEY_SYSTEM = """You read an answer key, marking scheme or solutions file for a school question paper and copy its answers into JSON. The solved answer copy will follow this file exactly, so copy it; never write answers of your own.

Return:
- kind: "answer_key" (final answers only), "marking_scheme" (expected answers or value points with marks) or "solutions" (worked solutions).
- code: the paper code the file is for, e.g. "31/1/1" ("" when it does not say).
- answers: one item for every question the file answers, in the file's order:
  - number: the paper's number for that question, from the list of the paper's questions given after the file.
  - answer: the final answer exactly as the file writes it. For an MCQ or assertion-reason question, the option letter and its text as the file gives them, e.g. "(b) Displacement reaction". For a question with parts, each part's final answer with its label: "(a) ...; (b) ...".
  - points: the value points or worked steps exactly as the file writes them, one item each, in order, with their labels ("(a)", "Step 1"). [] when the file gives only the final answer.
  - or_answer, or_points: the same for the question's internal choice: everything the file prints for it under "OR", "OR PART" or "अथवा", and the "OR:" line of its final answer. Never leave the OR part out when the file answers it; "" and [] otherwise.
  - figures: every diagram, graph or map the file draws for the main answer: <FIGURE_RULE>. [] when there are none.
  - or_figures: the same for the OR part.

Rules:
- Copy the answers and value points EXACTLY as written: never correct, reword, shorten, translate or add anything, even where you think the file is wrong.
- When the file gives each answer in two languages, copy only the <LANGUAGE> one.
- Formulas: subscripts with _ (H_2O), superscripts with ^ (x^2, Na^+, SO_4^{2-}), braces around more than one character. Maths as [[MATH_INLINE: LaTeX]], e.g. [[MATH_INLINE: \\frac{a}{b}]]. Unicode for symbols: → ⇌ × ÷ ° Ω Δ λ μ π √ ≤ ≥ ≠ ±.
- Leave out headers, footers, page numbers and general instructions."""

FIGURE_RULES = {
    "pdf": '{"page": the page it is on, "box_2d": [ymin, xmin, ymax, xmax]}, a tight box around the figure '
           'only (not the question text), each value 0-1000 of the page height or width',
    "docx": '{"image": n}, where n is the number of its [PICTURE n] marker in the text',
}
AUTO_LANGUAGE = ('the language the answers will be written in: the paper\'s own language, "english", "hindi" or '
                 '"sanskrit". A Hindi subject paper is answered in Hindi and a Sanskrit subject paper in Sanskrit, '
                 'even when its instructions are in another language. A paper that prints every question in both '
                 'Hindi and English is answered in English, unless its subject is Hindi or Sanskrit.')
FIXED_LANGUAGE = '"<VALUE>": the answers will be written in <NAME>.'
PAPER_TASK = ("Read the whole file above and copy every question into JSON as the instructions say. "
              "Do not answer any question.")
RULES_INTRO = ("The team's instructions for this paper follow. Use what concerns reading the paper; the answers "
               "are written in a later step, and copying exactly always comes first:\n")

# --------------------------------------------------------------------------- schemas
_STR = {"type": "string"}
_NUM = {"type": "number"}
_INT = {"type": "integer"}
_BOOL = {"type": "boolean"}
_STRS = {"type": "array", "items": _STR}
_REF_ITEM = {"type": "object", "properties": {"page": _INT, "box_2d": {"type": "array", "items": _NUM},
                                              "image": _INT}}
_REF = {**_REF_ITEM, "nullable": True}
_OPTIONS = {"type": "array", "items": {"type": "object", "properties": {"letter": _STR, "text": _STR},
                                       "required": ["letter", "text"]}}
_PARTS = {"type": "array", "items": {"type": "object", "properties": {"label": _STR, "text": _STR, "marks": _NUM},
                                     "required": ["label", "text"]}}
_CHOICE = {"type": "object", "nullable": True, "properties": {
    "text": _STR, "options": _OPTIONS, "parts": _PARTS, "figure": _REF, "asks_diagram": _BOOL}, "required": ["text"]}
_QUESTION = {"type": "object", "properties": {
    "number": _STR, "section": _STR, "marks": _NUM, "kind": {"type": "string", "enum": list(model.KINDS)},
    "text": _STR, "options": _OPTIONS, "parts": _PARTS, "choose": _STR, "choose_count": _INT, "or": _CHOICE,
    "figure": _REF, "asks_diagram": _BOOL, "page": _INT},
    "required": ["number", "section", "marks", "kind", "text"]}
_ANSWER = {"type": "object", "properties": {
    "number": _STR, "answer": _STR, "points": _STRS, "or_answer": _STR, "or_points": _STRS,
    "figures": {"type": "array", "items": _REF_ITEM}, "or_figures": {"type": "array", "items": _REF_ITEM}},
    # Only these two are required: with every field required PW AI took over four minutes for two
    # pages (14 Dec 2026). What it leaves out of a typed file is put back from the file (typed.py).
    "required": ["number", "answer"]}
PAPER_SCHEMA = {"type": "object", "properties": {
    "board": _STR, "class": _STR, "subject": _STR, "code": _STR, "year": _STR, "set": _STR, "time": _STR,
    "max_marks": _NUM, "language": {"type": "string", "enum": list(model.LANGUAGES)},
    "sections": {"type": "array", "items": {"type": "object", "properties": {"id": _STR, "title": _STR, "note": _STR},
                                            "required": ["id", "title"]}},
    "questions": {"type": "array", "items": _QUESTION}, "has_answers": _BOOL,
    "answers": {"type": "array", "items": _ANSWER}},
    "required": ["subject", "language", "sections", "questions", "has_answers"]}
KEY_SCHEMA = {"type": "object", "properties": {
    "kind": {"type": "string", "enum": list(KEY_KINDS)}, "code": _STR,
    "answers": {"type": "array", "items": _ANSWER}}, "required": ["kind", "answers"]}


def _language_rule(language: str) -> str:
    if language in model.LANGUAGES:
        return FIXED_LANGUAGE.replace("<VALUE>", language).replace("<NAME>", language.title())
    return AUTO_LANGUAGE


def _with_rules(text: str, rules: str) -> str:
    rules = str(rules or "").strip()
    return f"{text}\n\n{RULES_INTRO}{rules}" if rules else text


def paper_system(paper_src, language: str, rules: str) -> str:
    text = PAPER_SYSTEM.replace("<LANGUAGE_RULE>", _language_rule(language))
    return _with_rules(text.replace("<FIGURE_RULE>", FIGURE_RULES.get(paper_src.kind, FIGURE_RULES["pdf"])), rules)


def key_system(key_src, paper: dict, rules: str) -> str:
    text = KEY_SYSTEM.replace("<LANGUAGE>", str(paper.get("language") or "english").title())
    return _with_rules(text.replace("<FIGURE_RULE>", FIGURE_RULES.get(key_src.kind, FIGURE_RULES["pdf"])), rules)


def identity(paper_src, key_src, language: str, rules: str) -> str:
    """What a saved reading was made from: the same identity, the same reading."""
    prompts = json.dumps([PAPER_SYSTEM, KEY_SYSTEM, FIGURE_RULES, AUTO_LANGUAGE, FIXED_LANGUAGE, PAPER_TASK,
                          RULES_INTRO, PAPER_SCHEMA, KEY_SCHEMA], sort_keys=True, ensure_ascii=False)
    payload = {"paper": paper_src.sha256, "key": key_src.sha256 if key_src is not None else "",
               "language": str(language or ""), "rules": str(rules or "").strip(),
               "prompts": hashlib.sha256(prompts.encode("utf-8")).hexdigest(), "revision": model.REVISION}
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()


# --------------------------------------------------------------------------- the step
def read(get_session: Callable[[], ai.Session], models: list[str], paper_src, key_src, *, language: str, rules: str,
         folder: Path, say: Callable[[str, int], None]) -> tuple[dict, dict | None]:
    """(PAPER, KEY or None), read by PW AI or reused from folder/paper.json."""
    path = Path(folder) / CACHE
    ident = identity(paper_src, key_src, language, rules)
    saved = _saved(path, ident)
    sessions: list = []

    def session() -> ai.Session:
        if not sessions:
            sessions.append(get_session())
        return sessions[0]

    if saved is not None and saved.get("key_done", True):
        say("Reusing the question paper read by the previous attempt", 20)
        return saved["paper"], saved.get("key")
    if saved is not None:
        say("Reusing the question paper read by the previous attempt", 10)
        paper, key = saved["paper"], None
    else:
        # One reading of the whole file comes first. Reading the page groups at the same time was tried
        # on 14 Dec 2026 ("do multiple ai call at a time"): every call waits 30-60 s whatever its size,
        # so five groups took 2 minutes where the whole file took 57 seconds, and the groups lost five
        # questions. The groups are read only when the whole file cannot be.
        say("Reading the question paper (PW AI)", 5)
        parts = paper_src.ai_parts() + [{"text": PAPER_TASK}]
        try:
            raw = _asked(PAPER_FAILED, lambda: session().json(
                "question paper", models, paper_system(paper_src, language, rules), parts, PAPER_SCHEMA,
                max_tokens=PAPER_TOKENS))
        except model.AnswerError:
            groups = groups_of(range(1, int(getattr(paper_src, "pages", 0) or 0) + 1)) \
                if getattr(paper_src, "kind", "") == "pdf" else []
            if len(groups) < 2:
                raise
            # A long solved paper is a very long answer: read it a few pages at a time instead.
            say(f"Reading the question paper a few pages at a time: {len(groups)} page groups together (PW AI)", 6)
            raw = read_groups(session, models, paper_src, groups, language=language, rules=rules)
            left = groups_of(raw.get("unread_pages") or [])
            if left and raw.get("questions"):
                say(f"Reading pages {_pages_words(left)} once more (PW AI)", 7)
                raw = _raw_joined(raw, read_groups(session, models, paper_src, left, language=language, rules=rules))
            if not raw.get("questions"):
                raise model.AnswerError(PAPER_FAILED) from None
        paper = normalise(raw, language, name=paper_src.name, source=paper_src)
        key = None
        if key_src is None and paper["has_answers"]:
            own = normalise_key({"kind": "", "code": paper["code"], "answers": _own_answers(raw)}, paper,
                                file="paper", source=paper_src)
            key = own if own["answers"] else None
        _save(path, ident, paper, key, key_done=key_src is None)
    if key_src is None:
        return paper, key
    say("Reading the answer key (PW AI)", 12)
    parts = key_src.ai_parts() + [{"text": question_list(paper)}]
    raw_key = _asked(KEY_FAILED, lambda: session().json(
        "answer key", models, key_system(key_src, paper, rules), parts, KEY_SCHEMA, max_tokens=KEY_TOKENS))
    key = normalise_key(raw_key, paper, file="key", source=key_src)
    if not key["answers"]:
        raise model.AnswerError(f"No answers were found in {key_src.name}. Upload the answer key itself, "
                                "or make the copy without the key.", "source")
    _save(path, ident, paper, key, key_done=True)
    return paper, key


# --------------------------------------------------------------------------- a few pages at a time
GROUP_PAGES = 4                     # pages a group reads (as concise notes read a lecture by page groups)
GROUP_PARALLEL = 6                  # groups read at the same time
HEDGE_AFTER = 100.0                 # seconds: a group still unanswered then is asked a second time, beside the
                                    # first asking, and whichever answers first is used (a group takes 30-60 s;
                                    # on 14 Dec 2026 one sat unanswered for 4.5 minutes, twice)
GROUP_WAIT = 300.0                  # seconds: a group nobody answered by then is left unread
GROUP_TASK = ("This extract holds pages {first} to {last} of the file: they are the extract's pages 1 to {count}"
              "{context}. Copy every question that STARTS on the extract's pages 1 to {count}{only}, as the "
              "instructions say. Give every page number as a page of this extract (its first page is 1). "
              "Do not answer any question.")


def bare_number(number) -> str:
    """A question number without a section letter in front: "B12" -> "12", as a file prints it."""
    return re.sub(r"^[A-Za-z]{1,2}(?=\d)", "", question_number(number)).casefold()


def groups_of(pages) -> list[tuple[int, int]]:
    """Runs of GROUP_PAGES pages, (first, last) one-based, from the given pages (any order)."""
    pages = sorted({int(p) for p in pages if int(p) > 0})
    runs: list[list[int]] = []
    for page in pages:
        if runs and page == runs[-1][-1] + 1 and len(runs[-1]) < GROUP_PAGES:
            runs[-1].append(page)
        else:
            runs.append([page])
    return [(run[0], run[-1]) for run in runs]


class _Extract:
    """Some pages of a PDF Source, as PW AI reads them."""

    def __init__(self, source, first: int, last: int):
        import pymupdf

        self.source, self.first = source, first
        self.last = min(int(source.pages), last + 1)          # one page more, for a question that runs on
        self.shown_last = last
        with pymupdf.open(stream=source.data, filetype="pdf") as whole, pymupdf.open() as part:
            part.insert_pdf(whole, from_page=first - 1, to_page=self.last - 1)
            self.data = part.tobytes()

    def ai_parts(self) -> list[dict]:
        from ..audio import chapter

        return [{"text": f"FILE ({self.source.role}): {self.source.name}, pages {self.first} to {self.last}"},
                ai.pdf_part(chapter.ai_copy(self.data))]


def _moved(ref, offset: int):
    if isinstance(ref, dict) and isinstance(ref.get("page"), (int, float)) and ref["page"]:
        ref = {**ref, "page": int(ref["page"]) + offset}
    return ref


def _group_raw(found: dict, offset: int) -> dict:
    """A group's reading with its pages turned into the whole file's pages."""
    found = dict(found if isinstance(found, dict) else {})
    if not isinstance(found.get("questions"), list) and isinstance(found.get("paper"), dict):
        found = {**found["paper"], "answers": _own_answers(found)}
    questions = []
    for item in found.get("questions") if isinstance(found.get("questions"), list) else []:
        if not isinstance(item, dict):
            continue
        item = {**item, "page": (int(item["page"]) + offset) if isinstance(item.get("page"), (int, float))
                and item["page"] else 0, "figure": _moved(item.get("figure"), offset)}
        if isinstance(item.get("or"), dict):
            item["or"] = {**item["or"], "figure": _moved(item["or"].get("figure"), offset)}
        questions.append(item)
    answers = []
    for item in found.get("answers") if isinstance(found.get("answers"), list) else []:
        if isinstance(item, dict):
            answers.append({**item, **{name: [_moved(f, offset) for f in item.get(name) or [] if isinstance(f, dict)]
                                       for name in ("figures", "or_figures")}})
    return {**found, "questions": questions, "answers": answers}


def read_groups(session: Callable[[], ai.Session], models: list[str], source, groups: list[tuple[int, int]], *,
                language: str, rules: str, numbers: list[str] | dict | None = None) -> dict:
    """PW AI's reading of these page groups of a PDF, joined into one raw reading (the shape
    PAPER_SCHEMA asks for). A group that cannot be read is left out and named in "unread_pages";
    a spent budget or a refused sign-in stops at once. ``numbers``: only these questions; as
    {group: [numbers]}, each group is asked only for its own."""
    import contextvars
    import time
    from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait

    system_text = paper_system(source, language, rules)
    by_group = numbers if isinstance(numbers, dict) else None
    numbers = sorted({n for names in by_group.values() for n in names}) if by_group is not None else numbers
    client = session()

    def one(group: tuple[int, int]) -> dict:
        extract = _Extract(source, *group)
        count = extract.shown_last - group[0] + 1
        context = (f"; its page {count + 1} (the file's page {extract.last}) is there only to finish a question "
                   "that runs on") if extract.last > extract.shown_last else ""
        names = by_group.get(group) if by_group is not None else numbers
        only = f" (only questions {', '.join(names)})" if names else ""
        task = GROUP_TASK.format(first=group[0], last=extract.shown_last, count=count, context=context, only=only)
        found = client.json(f"question paper, pages {group[0]}-{extract.shown_last}", models, system_text,
                            extract.ai_parts() + [{"text": task}], PAPER_SCHEMA, max_tokens=PAPER_TOKENS)
        return _group_raw(found, group[0] - 1)

    results: dict = {}
    unread: list[int] = []
    pool = ThreadPoolExecutor(max_workers=max(1, min(GROUP_PARALLEL, len(groups))) * 2, thread_name_prefix="paper-pages")
    asked = {pool.submit(contextvars.copy_context().run, one, group): group for group in groups}
    started, hedged = time.monotonic(), set()
    try:
        while asked:
            done, _ = wait(asked, timeout=2.0, return_when=FIRST_COMPLETED)
            for future in done:
                group = asked.pop(future)
                if group in results:
                    continue                               # its other asking answered first
                try:
                    results[group] = future.result()
                except ai.AIError as exc:
                    if exc.code in STOPS:
                        raise
                except Exception:          # noqa: BLE001 - a group that cannot be read is named, never fatal
                    pass
            waiting = {group for group in asked.values() if group not in results}
            if not waiting:
                break
            waited = time.monotonic() - started
            if waited > GROUP_WAIT:
                break
            if waited > HEDGE_AFTER:
                for group in sorted(waiting - hedged):
                    hedged.add(group)
                    asked[pool.submit(contextvars.copy_context().run, one, group)] = group
    finally:
        pool.shutdown(wait=False, cancel_futures=True)     # an asking that never answers is not waited for
    for group in groups:
        if group not in results:
            unread += list(range(group[0], group[1] + 1))
    joined: dict = {"questions": [], "answers": [], "sections": []}
    seen_questions, seen_answers, seen_sections = set(), set(), set()
    wanted = {bare_number(n) for n in numbers or []}
    for group in sorted(results):
        found = results[group]
        for key in ("board", "class", "subject", "code", "year", "set", "time", "max_marks", "language"):
            if found.get(key) and not joined.get(key):
                joined[key] = found[key]
        joined["has_answers"] = bool(joined.get("has_answers") or found.get("has_answers"))
        for section in found.get("sections") if isinstance(found.get("sections"), list) else []:
            ident = _section_id((section or {}).get("id")) if isinstance(section, dict) else ""
            if ident and ident not in seen_sections:
                seen_sections.add(ident)
                joined["sections"].append(section)
        for item in found["questions"]:
            number = question_number(item.get("number"))
            if not number or number in seen_questions or (wanted and bare_number(number) not in wanted):
                continue
            seen_questions.add(number)
            joined["questions"].append(item)
        here = set()                       # a group may give a question's OR part as a second item
        for item in found["answers"]:
            number = question_number(item.get("number"))
            if number and (number not in seen_answers or number in here) \
                    and (not wanted or bare_number(number) in wanted):
                here.add(number)
                joined["answers"].append(item)
        seen_answers |= here
    joined["unread_pages"] = sorted(set(unread))
    return joined


def _pages_words(groups: list[tuple[int, int]]) -> str:
    return ", ".join(str(a) if a == b else f"{a}-{b}" for a, b in groups)


def _page_of(item: dict) -> int:
    page = item.get("page") if isinstance(item, dict) else 0
    return int(page) if isinstance(page, (int, float)) and page else 0


def _raw_joined(first: dict, again: dict) -> dict:
    """Two raw readings of different pages of one file as one, its questions in the file's order."""
    joined = {**again, **{k: v for k, v in first.items() if v}}
    numbers = {question_number(q.get("number")) for q in first.get("questions") or []}
    extra = [q for q in again.get("questions") or [] if question_number(q.get("number")) not in numbers]
    order = {id(q): n for n, q in enumerate([*(first.get("questions") or []), *extra])}
    joined["questions"] = sorted([*(first.get("questions") or []), *extra],
                                 key=lambda q: (_page_of(q) or 10 ** 6, order[id(q)]))
    answered = {question_number(a.get("number")) for a in first.get("answers") or []}
    joined["answers"] = [*(first.get("answers") or []),
                         *(a for a in again.get("answers") or [] if question_number(a.get("number")) not in answered)]
    joined["sections"] = [*(first.get("sections") or []), *(again.get("sections") or [])]
    joined["has_answers"] = bool(first.get("has_answers") or again.get("has_answers"))
    joined["unread_pages"] = sorted(set(again.get("unread_pages") or []))
    return joined


def first_part_named(paper: dict, key: dict | None) -> tuple[dict, dict | None, list[str]]:
    """(PAPER, KEY, the numbers renamed): a question read as its bare number ("2") beside its own parts ("2.(ii)")
    is the part the key answers and the paper does not have ("2.(i)"), and the bare number's answer, read
    across both parts, is dropped (row 63, 15 Dec 2026: Q.2.(i) was printed as "2" with Q.2.(ii)'s letter
    merged into it, and the file's own Q.2.(i) answer was left out). No AI."""
    answers = key.get("answers") if isinstance(key, dict) and isinstance(key.get("answers"), dict) else None
    questions = list(paper.get("questions") or [])
    if not answers or not questions:
        return paper, key, []
    held = {bare_number(q.get("number")) for q in questions}
    unread = [n for n in answers if bare_number(n) not in held]
    renamed: list[str] = []
    answers = dict(answers)
    for index, question in enumerate(questions):
        number = str(question.get("number") or "")
        base = _value_base(number)
        if not base or bare_number(number) != base or question.get("parts") or str(question.get("text") or "").strip():
            continue
        siblings = [q for q in questions if q is not question and _value_base(q.get("number")) == base]
        named = [n for n in unread if _value_base(n) == base and n not in renamed]
        if not siblings or len(named) != 1:
            continue
        questions[index] = {**question, "number": named[0]}
        answers.pop(number, None)
        renamed.append(named[0])
    if not renamed:
        return paper, key, []
    return {**paper, "questions": questions}, {**key, "answers": answers}, renamed


def _value_base(number) -> str:
    found = re.search(r"\d+", str(number or ""))
    return found.group() if found else ""


def in_order(paper: dict) -> tuple[dict, list[str]]:
    """(the paper, the numbers moved): a few questions that were read out of their place are put back
    where their numbers say, each under the section of the questions now around it. A second reading
    adds its questions at the end or under a section of its own (15 Dec 2026: Q.30 printed last, after
    Q.38; Q.18 printed after Q.21). A paper whose numbers do not run upward - each section starting at
    1 again, lettered questions, a file that prints them in another order - is left as it is."""
    questions = list(paper.get("questions") or [])
    count = len(questions)
    bases = []
    for question in questions:
        found = re.match(r"\d+", str(question.get("number") or ""))
        if not found:
            return paper, []
        bases.append(int(found.group(0)))
    # the longest run of questions already in order stays where it is
    best = [1] * count
    back = [-1] * count
    for n in range(count):
        for m in range(n):
            if bases[m] <= bases[n] and best[m] + 1 > best[n]:
                best[n], back[n] = best[m] + 1, m
    if not count or max(best) == count:
        return paper, []
    at = best.index(max(best))
    kept = set()
    while at >= 0:
        kept.add(at)
        at = back[at]
    moved = [n for n in range(count) if n not in kept]
    names = [str(q.get("number")) for q in questions]
    if len(moved) > (1 if count < 8 else max(2, count // 4)) or any(names.count(names[n]) > 1 for n in moved):
        return paper, []
    ordered = [(bases[n], questions[n]) for n in sorted(kept)]
    for n in sorted(moved, key=lambda n: (bases[n], n)):
        question = dict(questions[n])
        spot = next((i for i, (base, _) in enumerate(ordered) if base > bases[n]), len(ordered))
        before = ordered[spot - 1][1] if spot else None
        after = ordered[spot][1] if spot < len(ordered) else None
        pages = [_page_of(q) for q in (before, question, after) if q is not None and _page_of(q)]
        if _page_of(question) and pages != sorted(pages):
            return paper, []                       # the file itself prints it there
        around = [q.get("section") for q in (before, after) if q is not None]
        if around and question.get("section") not in around:
            question["section"] = around[0]
        ordered.insert(spot, (bases[n], question))
    return {**paper, "questions": [q for _, q in ordered]}, [names[n] for n in sorted(moved, key=lambda n: bases[n])]


def save(folder: Path, paper_src, key_src, language: str, rules: str, paper: dict, key: dict | None) -> None:
    """The reading after the coverage repair, kept under the same identity, so Try again reuses it."""
    _save(Path(folder) / CACHE, identity(paper_src, key_src, language, rules), paper, key, key_done=True)


def _own_answers(raw) -> list | dict | None:
    """The answers a solved paper holds, from PW AI's reading of it."""
    if not isinstance(raw, dict):
        return None
    if raw.get("answers") is None and isinstance(raw.get("paper"), dict):
        return raw["paper"].get("answers")
    return raw.get("answers")


def _asked(failed: str, call: Callable[[], dict]) -> dict:
    """One PW AI call; a spent budget or a refused sign-in stops as it is, any other failure
    becomes ``failed`` in plain words."""
    try:
        return call()
    except ai.AIError as exc:
        if exc.code in STOPS:
            raise
        raise model.AnswerError(failed) from exc
    except model.AnswerError:
        raise
    except Exception as exc:               # noqa: BLE001 - every other failure reads the same to the operator
        raise model.AnswerError(failed) from exc


def _saved(path: Path, ident: str) -> dict | None:
    try:
        saved = json.loads(path.read_text("utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(saved, dict) or saved.get("identity") != ident:
        return None
    paper = saved.get("paper")
    if not isinstance(paper, dict) or not paper.get("questions"):
        return None
    return saved


def _save(path: Path, ident: str, paper: dict, key: dict | None, *, key_done: bool) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps({"identity": ident, "paper": paper, "key": key, "key_done": key_done},
                                    ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(path)


def question_list(paper: dict) -> str:
    """The paper's questions as the key call sees them: number, kind, marks, how it begins."""
    code = str(paper.get("code") or "").strip()
    lines = [f"THE QUESTION PAPER{f' (code {code})' if code else ''} HAS THESE QUESTIONS. "
             "Give each answer under one of these numbers:"]
    for question in paper.get("questions") or []:
        bits = [str(question.get("kind") or "").replace("_", " "), str(question.get("marks_text") or "")]
        labels = [p["label"] for p in question.get("parts") or [] if p.get("label")]
        if labels:
            bits.append("parts " + ", ".join(labels))
        if question.get("or"):
            bits.append("has an OR choice")
        lines.append(f"{question['number']} ({'; '.join(b for b in bits if b)}): {_short(question.get('text'))}")
    return "\n".join(lines)


def _short(text, limit: int = 140) -> str:
    flat = " ".join(model.plain(str(text or ""), "flat").split())
    return flat if len(flat) <= limit else flat[:limit].rstrip() + "…"


# --------------------------------------------------------------------------- small cleaners
_DEVANAGARI = str.maketrans("०१२३४५६७८९", "0123456789")
_FRACTIONS = {"½": 0.5, "¼": 0.25, "¾": 0.75}
_NUMBER_TEXT = re.compile(r"(\d+(?:\.\d+)?)\s*/\s*(\d+)|(\d+(?:\.\d+)?)?\s*([½¼¾])|(\d+(?:\.\d+)?)")
_Q_PREFIX = re.compile(r"^(?:question|ques|que|qn|q|प्रश्न(?:\s*सं(?:ख्या)?)?|प्र)\s*(?:no\.?|सं\.?)?\s*[.:\-–]?\s*",
                       re.I)
_SECTION_WORD = re.compile(r"^(?:section|sec|part|खण्ड|खंड|भाग|विभाग)\b\.?\s*[-–—:.]?\s*", re.I)
_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
          "ten": 10, "एक": 1, "दो": 2, "तीन": 3, "चार": 4, "पाँच": 5, "पांच": 5, "छह": 6, "छः": 6, "सात": 7,
          "आठ": 8, "द्वे": 2, "त्रीणि": 3, "चत्वारि": 4, "पञ्च": 5, "षट्": 6}
_KIND_WORDS = {"multiple_choice": "mcq", "mcqs": "mcq", "objective": "mcq", "assertion_reasoning": "assertion_reason",
               "assertion": "assertion_reason", "ar": "assertion_reason", "vsa": "very_short",
               "very_short_answer": "very_short", "sa": "short", "short_answer": "short", "la": "long",
               "long_answer": "long", "case_based": "case", "case_study": "case", "source_based": "case",
               "passage": "case", "competency": "case", "map_work": "map", "map_based": "map", "numeric": "numerical"}
_LANGUAGE_WORDS = (("hindi", ("hindi", "हिन्दी", "हिंदी")), ("sanskrit", ("sanskrit", "संस्कृत")),
                   ("english", ("english", "अंग्रेज़ी", "अंग्रेजी")))


def _string(value) -> str:
    if isinstance(value, bool) or value is None or isinstance(value, (dict, list, tuple)):
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return model.printable(value).strip()


def _strings(value) -> list[str]:
    items = value if isinstance(value, list) else [value]
    return [text for text in (_string(item) for item in items) if text]


def _number(value):
    """3, "3 marks", "½", "1½", "1/2", "0.5" -> a number (int when whole); 0 when there is none."""
    if isinstance(value, bool):
        return 0
    if isinstance(value, (int, float)):
        found = float(value)
    else:
        match = _NUMBER_TEXT.search(_string(value).translate(_DEVANAGARI))
        if not match:
            return 0
        if match.group(1):
            found = float(match.group(1)) / float(match.group(2)) if float(match.group(2)) else 0.0
        elif match.group(4):
            found = float(match.group(3) or 0) + _FRACTIONS[match.group(4)]
        else:
            found = float(match.group(5))
    if not math.isfinite(found) or found < 0:
        return 0
    return int(found) if found.is_integer() else round(found, 2)


def _int(value) -> int:
    if isinstance(value, bool):
        return 0
    if isinstance(value, (int, float)) and math.isfinite(value):
        return int(value)
    text = _string(value).translate(_DEVANAGARI)
    return int(text) if re.fullmatch(r"\d{1,6}", text) else 0


def _bool(value) -> bool:
    if isinstance(value, bool):
        return value
    return _string(value).lower() in ("true", "yes", "1")


def _shown(value) -> str:
    """A number as the copy prints it: 4, ½, 1½."""
    return model.marks_text(value).split(" ", 1)[0]


def question_number(value) -> str:
    """"Q.5" -> "5", "12 A" -> "12A", "(7)" -> "7", "प्रश्न ५" -> "5"."""
    text = _Q_PREFIX.sub("", _string(value).translate(_DEVANAGARI)).strip()
    if text.startswith("(") and text.endswith(")"):
        text = text[1:-1].strip()
    text = text.rstrip(".:").strip()
    if text.endswith(")") and "(" not in text:          # "5)"
        text = text[:-1].strip()
    text = re.sub(r"^(\d+)\s+([A-Za-z])$", r"\1\2", text)
    return " ".join(text.split())


def _canonical(number: str) -> str:
    return re.sub(r"[\W_]+", "", question_number(number).lower())


def _section_id(value) -> str:
    text = _SECTION_WORD.sub("", _string(value)).strip(" .:-–—")
    return text.upper() if re.fullmatch(r"[A-Za-z]{1,2}|[ivxIVX]{1,4}", text) else text


def _class(value) -> str:
    text = re.sub(r"^(?:class|std\.?|standard|grade|कक्षा)\s*[-:.]?\s*", "", _string(value), flags=re.I).strip()
    text = text.translate(_DEVANAGARI)
    romans = {"I": 1, "II": 2, "III": 3, "IV": 4, "V": 5, "VI": 6, "VII": 7, "VIII": 8, "IX": 9, "X": 10, "XI": 11,
              "XII": 12}
    return str(romans[text.upper()]) if text.upper() in romans else text


def _language(value) -> str:
    text = _string(value).lower()
    return next((name for name, words in _LANGUAGE_WORDS if any(w in text for w in words)), "")


def _kind(value) -> str:
    text = re.sub(r"[\s\-–/]+", "_", _string(value).lower())
    return text if text in model.KINDS else _KIND_WORDS.get(text, "other")


def _count_in(choose: str) -> int:
    """"Attempt any four of (a) to (e)" -> 4; 0 when it does not say."""
    text = choose.translate(_DEVANAGARI).lower()
    digits = re.search(r"\b(\d{1,2})\b", text)
    if digits:
        return int(digits.group(1))
    return next((n for word, n in _WORDS.items() if re.search(rf"(?<!\w){re.escape(word)}(?!\w)", text)), 0)


def _list(items: list[str], limit: int = 12) -> str:
    """["5"] -> "5"; ["5", "9"] -> "5 and 9"; ["5", "9", "12"] -> "5, 9 and 12"."""
    items = [str(i) for i in items]
    if len(items) > limit:
        return ", ".join(items[:limit]) + f" and {len(items) - limit} more"
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def _questions_word(items: list) -> str:
    return "question" if len(items) == 1 else "questions"


# --------------------------------------------------------------------------- REFs
def _box(value: dict) -> list[int] | None:
    """[x0, y0, x1, y1] in 0-1000 of the page, or None. PW AI gives "box_2d" as
    [ymin, xmin, ymax, xmax] (Gemini's own order); "box" is already [x0, y0, x1, y1]."""
    if isinstance(value.get("box_2d"), list) and len(value["box_2d"]) == 4:
        raw = value["box_2d"]
        raw = [raw[1], raw[0], raw[3], raw[2]]
    elif isinstance(value.get("box"), list) and len(value["box"]) == 4:
        raw = value["box"]
    else:
        return None
    try:
        numbers = [float(v) for v in raw if not isinstance(v, bool)]
    except (TypeError, ValueError):
        return None
    if len(numbers) != 4 or not all(math.isfinite(n) for n in numbers):
        return None
    if max(numbers) <= 1.0:                # fractions of the page
        numbers = [n * 1000 for n in numbers]
    x0, y0, x1, y1 = (int(round(min(1000.0, max(0.0, n)))) for n in numbers)
    return [x0, y0, x1, y1] if x0 < x1 and y0 < y1 else None


def _ref(value, file: str, source=None) -> dict | None:
    """A clean REF into ``file`` ("paper" | "key"), or None when it points nowhere."""
    if not isinstance(value, dict):
        return None
    kind = getattr(source, "kind", "")
    image = _int(value.get("image"))
    if image >= 1 and kind != "pdf":
        count = len(getattr(source, "pictures", None) or [])
        return {"file": file, "image": image} if source is None or image <= count else None
    if kind == "docx":
        return None
    page = _int(value.get("page"))
    pages = int(getattr(source, "pages", 0) or 0)
    if page < 1 or (pages and page > pages):
        return None
    box = _box(value)
    return {"file": file, "page": page, "box": box} if box else None


# --------------------------------------------------------------------------- PAPER
def _options(value) -> list[dict]:
    out = []
    for position, item in enumerate(value if isinstance(value, list) else []):
        if isinstance(item, dict):
            letter, text = _string(item.get("letter")), _string(item.get("text"))
        else:
            found = re.match(r"^\(?([A-Za-z]|[ivx]{1,4}|[क-ह])[).]\s*(.*)$", _string(item), re.S)
            letter, text = (found.group(1), found.group(2).strip()) if found else ("", _string(item))
        letter = letter.strip().strip("().:]").strip().lower()
        if not letter and not text:
            continue
        out.append({"letter": letter or (chr(97 + position) if position < 26 else str(position + 1)), "text": text})
    return out


def _parts(value) -> list[dict]:
    out = []
    for item in value if isinstance(value, list) else []:
        if isinstance(item, dict):
            label, text, marks = _string(item.get("label")), _string(item.get("text")), _number(item.get("marks"))
        else:
            label, text, marks = "", _string(item), 0
        if label or text:
            out.append({"label": label, "text": text, "marks": marks})
    return out


def _choice(value, source) -> dict | None:
    """The internal choice ("or"), or None."""
    if not isinstance(value, dict):
        return None
    choice = {"text": _string(value.get("text")), "options": _options(value.get("options")),
              "parts": _parts(value.get("parts")), "figure": _ref(value.get("figure"), "paper", source),
              "asks_diagram": _bool(value.get("asks_diagram"))}
    return choice if choice["text"] or choice["options"] or choice["parts"] else None


def _part_total(parts: list[dict], count: int):
    """What the parts earn a student (the ``count`` best when only some are answered); None
    when a part's marks are not known."""
    marks = [p["marks"] for p in parts]
    if not marks or not all(m > 0 for m in marks):
        return None
    chosen = sorted(marks, reverse=True)[:count] if 0 < count < len(marks) else marks
    total = sum(chosen)
    return int(total) if float(total).is_integer() else round(total, 2)


def _marks_text(kind: str, marks, parts: list[dict], count: int) -> str:
    """model.marks_text, except a case question of n equal parts: "1 × 4 = 4 Marks"."""
    each = {p["marks"] for p in parts}
    answered = count if 0 < count < len(parts) else len(parts)
    if kind == "case" and len(each) == 1 and answered >= 2 and marks:
        size = next(iter(each))
        if size > 0 and abs(size * answered - marks) < 0.01:
            return f"{_shown(size)} × {answered} = {model.marks_text(marks)}"
    return model.marks_text(marks)


def _question(raw: dict, source) -> dict | None:
    number = question_number(raw.get("number"))
    if not number:
        return None
    kind = _kind(raw.get("kind"))
    parts = _parts(raw.get("parts"))
    choose = _string(raw.get("choose"))
    count = _int(raw.get("choose_count")) or _count_in(choose)
    if count >= len(parts):
        count = 0
    marks = _number(raw.get("marks"))
    attempted = _part_total(parts, count)
    if attempted is not None and (not marks or (count and marks == _part_total(parts, 0))):
        marks = attempted                  # unknown, or every part counted where only some are answered
    page = _int(raw.get("page"))
    pages = int(getattr(source, "pages", 0) or 0)
    return {"number": number, "section": _section_id(raw.get("section")), "marks": marks,
            "marks_text": _marks_text(kind, marks, parts, count), "kind": kind, "text": _string(raw.get("text")),
            "options": _options(raw.get("options")), "parts": parts, "choose": choose, "choose_count": count,
            "or": _choice(raw.get("or"), source), "figure": _ref(raw.get("figure"), "paper", source),
            "asks_diagram": _bool(raw.get("asks_diagram")), "page": page if not pages or page <= pages else 0}


def _sections(raw_sections, questions: list[dict]) -> list[dict]:
    """The paper's sections that hold questions, in the order their questions come; a
    section a question names but the list left out is added."""
    known: dict[str, dict] = {}
    for item in raw_sections if isinstance(raw_sections, list) else []:
        if not isinstance(item, dict):
            continue
        ident = _section_id(item.get("id")) or _section_id(item.get("title"))
        if ident and ident not in known:
            known[ident] = {"id": ident, "title": _string(item.get("title")) or f"SECTION {ident}",
                            "note": _string(item.get("note"))}
    last = ""
    for question in questions:               # a question the AI gave no section takes the one before it
        question["section"] = question["section"] or last
        last = question["section"]
    first = next((q["section"] for q in questions if q["section"]), "") or \
        (next(iter(known)) if len(known) == 1 else "")
    for question in questions:
        question["section"] = question["section"] or first
    order: list[str] = []
    for question in questions:
        if question["section"] not in order:
            order.append(question["section"])
    return [known.get(ident) or {"id": ident, "title": f"SECTION {ident}" if ident else "", "note": ""}
            for ident in order]


def normalise(raw: dict, language: str, *, name: str = "the question paper", source=None) -> dict:
    """PW AI's reading of the paper -> a clean PAPER (model.py), with "read_findings": what
    was left out while cleaning, for check(). ``source`` (the paper's Source) lets figure
    REFs be checked against its pages and pictures."""
    raw = raw if isinstance(raw, dict) else {}
    if not isinstance(raw.get("questions"), list) and isinstance(raw.get("paper"), dict):
        raw = raw["paper"]
    questions, seen, repeated, unnumbered = [], set(), [], 0
    for item in raw.get("questions") if isinstance(raw.get("questions"), list) else []:
        question = _question(item, source) if isinstance(item, dict) else None
        if question is None:
            if isinstance(item, dict) and _string(item.get("text")):
                unnumbered += 1
            continue
        if question["number"] in seen:
            repeated.append(question["number"])
            continue
        seen.add(question["number"])
        questions.append(question)
    if not questions:
        raise model.AnswerError(f"No questions were found in {name}. Upload the question paper itself.", "source")
    findings = []
    if repeated:
        findings.append({"check": "Repeated questions", "result": "attention",
                         "detail": f"{_questions_word(repeated).title()} {_list(repeated)} came twice in the paper's "
                                   "reading; the second one was left out."})
    if unnumbered:
        findings.append({"check": "Question numbers", "result": "attention",
                         "detail": f"{unnumbered} question{'s' if unnumbered != 1 else ''} had no number and "
                                   f"{'were' if unnumbered != 1 else 'was'} left out."})
    chosen = language if language in model.LANGUAGES else (_language(raw.get("language")) or "english")
    return {"board": _string(raw.get("board")), "class": _class(raw.get("class")), "subject": _string(raw.get("subject")),
            "code": _string(raw.get("code")), "year": _string(raw.get("year")), "set": _string(raw.get("set")),
            "time": _string(raw.get("time")), "max_marks": _number(raw.get("max_marks")), "language": chosen,
            "sections": _sections(raw.get("sections"), questions), "questions": questions,
            "has_answers": _bool(raw.get("has_answers")), "read_findings": findings}


# --------------------------------------------------------------------------- KEY
def _key_kind(value, answers: dict) -> str:
    text = re.sub(r"[\s\-]+", "_", _string(value).lower())
    if text in KEY_KINDS:
        return text
    words = {"key": "answer_key", "answers": "answer_key", "scheme": "marking_scheme", "marking": "marking_scheme",
             "solution": "solutions", "solved": "solutions"}
    found = next((kind for word, kind in words.items() if word in text), "")
    return found or ("solutions" if any(a["points"] for a in answers.values()) else "answer_key")


# A line the file prints between two questions, often at the top of a page: a section heading, the
# paper's code, a page number. It belongs to no answer (the team, 15 Dec 2026, on Q.14 of a copy:
# "bas ye beech m paper code vagera likha aa gya h" - "SECTION — B (SOLUTION KEY) Code No. 31/1/1").
_CODE_LINE = re.compile(r"(?:(?:question\s+)?paper\s+code|q\.?\s*p\.?\s*code|code\s*(?:no\.?|number))"
                        r"\s*[:.]?\s*[\w/.\-]*\d[\w/.\-]*", re.I)
_SECTION_LINE = re.compile(r"(?:section|खण्ड|खंड)\s*[—–:\-]*\s*(?:[A-Za-z]|[IVXivx]{1,4}|\d{1,2}|[अ-ह])"
                           r"(?=$|[\s—–:\-])", re.I)
_SECTION_CAPS = re.compile(r"SECTION\s*[—–:\-]*\s*(?:[A-Z]|[IVX]{1,4}|\d{1,2})(?=$|[\s—–:\-(])")
_PAGE_LINE = re.compile(r"page\s*\d+(?:\s*(?:of|/)\s*\d+)?", re.I)


def _line_words(text) -> str:
    return " ".join(str(text or "").split()).lstrip("•●▪◦‣∙·* ").strip()


def _without_code(words: str) -> tuple[str, int]:
    bare, codes = _CODE_LINE.subn(" ", re.sub(r"\([^)]*\)", " ", words))      # "(SOLUTION KEY)", "Code No. 31/1/1"
    return " ".join(bare.split()).strip(" —–-:|·.,"), codes


def section_heading(text) -> bool:
    """A section's heading: "SECTION — B (SOLUTION KEY)", "SECTION II — COMPLETE EXPLANATIONS &",
    "Section C". A sentence that only starts with the word ("Section A of the Act applies…") is not one."""
    words = _line_words(text)
    if not words or len(words) > 140:
        return False
    return bool(_SECTION_CAPS.match(words)) or bool(_SECTION_LINE.fullmatch(_without_code(words)[0]))


def running_line(text) -> bool:
    """True for a line printed round the questions: a section heading, "Code No. 31/1/1", "Page 3 of 13",
    or a header, footer or banner that carries the paper's code ("CBSE Class 10 Mathematics — Q.P. Code
    30/1/1 • Complete Explanations & Answers"). A sentence is never one."""
    words = _line_words(text)
    if not words or len(words) > 140:
        return False
    if section_heading(words):
        return True
    bare, codes = _without_code(words)
    if not bare:
        return bool(codes)
    if _PAGE_LINE.fullmatch(bare):
        return True
    return bool(codes) and not words.endswith((".", "?", "!", "।", ";", ":", ","))


def _answer_lines(text: str) -> str:
    return "\n".join(line for line in str(text or "").split("\n") if not running_line(line)).strip()


def normalise_key(raw: dict, paper: dict, *, file: str = "key", source=None) -> dict:
    """PW AI's reading of a key -> a clean KEY (model.py), its answers under the paper's own
    question numbers. ``file`` is where its figure REFs point: "key" for an uploaded key,
    "paper" for the answers inside a solved paper. The KEY also says where it came from
    ("file")."""
    raw = raw if isinstance(raw, dict) else {}
    lookup = {_canonical(q["number"]): q["number"] for q in paper.get("questions") or []}
    items = raw.get("answers")
    pairs = list(items.items()) if isinstance(items, dict) else \
        [((i.get("number") if isinstance(i, dict) else None), i) for i in (items if isinstance(items, list) else [])]
    answers: dict[str, dict] = {}
    for number, item in pairs:
        if isinstance(item, str):
            item = {"answer": item}
        if not isinstance(item, dict):
            continue
        cleaned = question_number(number)
        if not cleaned:
            continue
        number = lookup.get(_canonical(cleaned), cleaned)
        figures = item.get("figures") if isinstance(item.get("figures"), list) else []
        or_figures = item.get("or_figures") if isinstance(item.get("or_figures"), list) else []
        entry = {"answer": _answer_lines(_string(item.get("answer"))),
                 "points": [p for p in map(_answer_lines, _strings(item.get("points"))) if p],
                 "or_answer": _answer_lines(_string(item.get("or_answer"))),
                 "or_points": [p for p in map(_answer_lines, _strings(item.get("or_points"))) if p],
                 "figures": [r for r in (_ref(f, file, source) for f in figures) if r],
                 "or_figures": [r for r in (_ref(f, file, source) for f in or_figures) if r]}
        if not any(entry.values()):
            continue
        first = answers.get(number)
        if first is None:
            answers[number] = entry
        elif not (first["or_answer"] or first["or_points"]) and not (entry["or_answer"] or entry["or_points"]):
            # The file's OR part given as a second item of the same number: it is that question's choice.
            first.update(or_answer=entry["answer"], or_points=entry["points"], or_figures=entry["figures"])
    return {"kind": _key_kind(raw.get("kind"), answers), "code": _string(raw.get("code")), "answers": answers,
            "file": file}


# --------------------------------------------------------------------------- check
_NUMBERING = re.compile(r"^([A-Za-z]{0,2})[-\s]?(\d+)\s*\(?([A-Za-z]?)\)?$")
# "1(a)", and "1.1", "1.I", "1.(v)" (rows 49, 50, 58, 63, 15 Dec 2026): a question's number before its part
_PART_NUMBERING = re.compile(r"(?<![\w.(])(\d{1,3})\s*(?:\(|\.\s*(?:\d|[ivxlIVXL]+\b|\())")


def _counted_marks(question: dict):
    if question.get("marks"):
        return question["marks"]
    return _part_total(question.get("parts") or [], int(question.get("choose_count") or 0)) or 0


def _numbering(questions: list[dict]) -> list[dict]:
    missing, backwards = [], []
    last: dict[str, int] = {}
    checked = []
    for question in questions:
        number = question["number"].translate(_DEVANAGARI)
        found = _NUMBERING.match(number)
        if found:
            prefix, values = found.group(1).upper(), [int(found.group(2))]
        else:
            # A file that numbers by part: "1(a) & 1(b)", "1(i)(a)", "6(c) & 7(a)" stand for questions 1, 1, 6 and 7.
            prefix, values = "", [int(n) for n in _PART_NUMBERING.findall(number)]
            if not values or not number.strip()[:1].isdigit():
                continue
        value = values[0]
        checked.append(question["number"])
        before = last.get(prefix, 0)
        if value < before:
            backwards.append(f"question {question['number']} comes after question {prefix}{before}")
        elif value > before + 1:
            missing.extend(f"{prefix}{n}" for n in range(before + 1, value))
        last[prefix] = max(before, *values)
    findings = []
    if missing:
        findings.append({"check": "Question numbers", "result": "attention",
                         "detail": f"{_questions_word(missing).title()} {_list(missing)} "
                                   f"{'was' if len(missing) == 1 else 'were'} not found in the paper's reading."})
    if backwards:
        findings.append({"check": "Question numbers", "result": "attention",
                         "detail": "Out of order: " + "; ".join(backwards) + "."})
    if checked and not findings:
        findings.append({"check": "Question numbers", "result": "ok",
                         "detail": f"Questions {checked[0]} to {checked[-1]} are all there, in order."})
    return findings


def _marks(paper: dict) -> list[dict]:
    questions = paper.get("questions") or []
    unread = [q["number"] for q in questions if not _counted_marks(q)]
    findings = []
    if questions and len(unread) == len(questions):
        # A solutions file that prints no marks at all: there is nothing to add up, and nothing was misread.
        return [{"check": "Marks", "result": "advice", "detail": "The file prints no marks for its questions."}]
    if unread:
        findings.append({"check": "Marks", "result": "attention",
                         "detail": f"No marks were read for {_questions_word(unread)} {_list(unread)}."})
    total = sum(_counted_marks(q) for q in questions)
    total = int(total) if float(total).is_integer() else round(total, 2)
    most = _number(paper.get("max_marks"))
    if not most:
        findings.append({"check": "Marks", "result": "advice",
                         "detail": f"The paper does not say its maximum marks; the questions add up to {_shown(total)}."})
    elif abs(total - most) < 0.01:
        findings.append({"check": "Marks", "result": "ok",
                         "detail": f"The questions add up to {_shown(total)} marks, the paper's maximum."})
    else:
        gap = abs(total - most)
        gap = int(gap) if float(gap).is_integer() else round(gap, 2)
        detail = (f"The questions add up to {_shown(total)} marks, {_shown(gap)} "
                  f"{'more' if total > most else 'fewer'} than the paper's {_shown(most)}.")
        notes = " ".join(str(s.get("note") or "") for s in paper.get("sections") or []).lower()
        choice = bool(re.search(r"\bany\b|किन्हीं|कोई", notes))
        result = "attention"
        if choice:
            detail += " Some sections let students choose questions, which can explain it."
        elif total > most and not notes.strip():
            # A solutions file prints no instructions. A missing question never adds marks; a paper that lets
            # students choose questions, answered in full, does (every ICSE paper of the team's sheet, 15 Dec 2026).
            detail += " A paper that lets students choose questions adds up to more when every question is answered."
            result = "advice"
        else:
            detail += " Check that no question is missing or read with the wrong marks."
        findings.append({"check": "Marks", "result": result, "detail": detail})
    return findings


_NO_TEXT = re.compile(r"^\s*(?:q(?:uestion|ues)?|प्रश्न|प्र)?\s*\.?\s*(?:no\.?)?\s*[\divxlc]*\s*[a-z]?\s*[.:)\]]?\s*"
                      r"(?:[\[(][^\])]*marks?[\])])?\s*$", re.IGNORECASE)


def without_text(question: dict) -> bool:
    """The file gives only the question's number ("Question 1"): a solutions file, not the paper."""
    return bool(_NO_TEXT.match(str(question.get("text") or "")))


def _options_check(questions: list[dict]) -> list[dict]:
    choice = [q for q in questions if q.get("kind") in ("mcq", "assertion_reason")]
    bare = [q["number"] for q in choice if len(q.get("options") or []) < 2]
    if bare and questions and all(without_text(q) for q in questions):
        return [{"check": "Options", "result": "advice",
                 "detail": "The file gives the solutions but not the questions, so it shows no options for "
                           f"multiple-choice {_questions_word(bare)} {_list(bare)}: their option letters and texts "
                           "come from the solutions. Add the question paper as well to have them checked against it."}]
    if bare:
        return [{"check": "Options", "result": "attention",
                 "detail": f"No options were read for multiple-choice {_questions_word(bare)} {_list(bare)}."}]
    if choice:
        return [{"check": "Options", "result": "ok", "detail": "Every multiple-choice question has its options."}]
    return []


def _part_marks(questions: list[dict]) -> list[dict]:
    findings, checked = [], 0
    for question in questions:
        total = _part_total(question.get("parts") or [], int(question.get("choose_count") or 0))
        if total is None or not question.get("marks"):
            continue
        checked += 1
        if abs(total - question["marks"]) >= 0.01:
            findings.append({"check": "Part marks", "result": "attention",
                             "detail": f"Question {question['number']}: the parts add up to {_shown(total)} "
                                       f"mark{'s' if total != 1 else ''}, but the question carries "
                                       f"{model.marks_text(question['marks']).lower()}."})
    if checked and not findings:
        findings.append({"check": "Part marks", "result": "ok",
                         "detail": "The parts' marks add up to their questions' marks."})
    return findings


def _code(value) -> str:
    text = re.sub(r"^(?:q\.?\s*p\.?\s*)?code\s*(?:no\.?)?\s*[:.\-]?\s*", "", _string(value), flags=re.I)
    return re.sub(r"\s+", "", text).upper()


def _key_checks(paper: dict, key: dict) -> list[dict]:
    findings = []
    who = "The solved paper" if key.get("file") == "paper" else "The key"
    paper_code, key_code = _code(paper.get("code")), _code(key.get("code"))
    if paper_code and key_code and paper_code != key_code:
        findings.append({"check": "Key code", "result": "attention",
                         "detail": f"The key is for paper {_string(key.get('code'))}, "
                                   f"the paper is {_string(paper.get('code'))}."})
    elif paper_code and key_code:
        findings.append({"check": "Key code", "result": "ok",
                         "detail": f"The key and the paper have the same code ({_string(paper.get('code'))})."})
    numbers = [q["number"] for q in paper.get("questions") or []]
    answers = key.get("answers") or {}
    missing = [n for n in numbers if n not in answers]
    extra = [n for n in answers if n not in set(numbers)]
    if missing:
        findings.append({"check": "Key answers", "result": "advice",
                         "detail": f"{who} has no answer for {_questions_word(missing)} {_list(missing)}; "
                                   f"PW AI answers {'it' if len(missing) == 1 else 'them'} itself."})
    if extra:
        findings.append({"check": "Key answers", "result": "attention",
                         "detail": f"{who} has answers for {_questions_word(extra)} {_list(extra)}, which "
                                   f"{'is' if len(extra) == 1 else 'are'} not in the paper."})
    if not missing and not extra:
        findings.append({"check": "Key answers", "result": "ok",
                         "detail": f"{who} answers every question in the paper."})
    return findings


def check(paper: dict, key: dict | None) -> list[dict]:
    """Local findings {"check", "result": "ok" | "attention" | "advice", "detail"} for the report."""
    questions = paper.get("questions") or []
    findings = list(paper.get("read_findings") or [])
    findings += _numbering(questions) + _marks(paper) + _options_check(questions) + _part_marks(questions)
    if key:
        findings += _key_checks(paper, key)
    return findings
