"""Concise notes' checks for solved answer copies (14 Dec 2026): the reading checked against every page
of the file and repaired (coverage.py, after a 30-question solved paper was read as 1 question and
passed), the file's verified solutions kept word for word (exact.py), the printed PDF checked page by
page (final_check.py), and a long paper read a few pages at a time (paper.read_groups). PW AI is faked:
nothing is paid."""
from __future__ import annotations

import json
import re
import threading

import pytest

from note_studio.answers import answer, coverage, exact, final_check, model, paper, sources
from note_studio.typeset import ai

FIRST = ("Cyclic Unsaturated Hydrocarbon: A cyclic unsaturated carbon compound has carbon atoms arranged in a "
         "closed ring containing at least one double or triple covalent bond between carbon atoms.")
SECOND = ("Primary Example — Benzene (C_6H_6): Benzene consists of a hexagonal ring of six carbon atoms with "
          "alternating single and double bonds.")


def pdf_of(pages: list[str]) -> bytes:
    import pymupdf

    with pymupdf.open() as document:
        for text in pages:
            page = document.new_page()
            page.insert_text((72, 72), text, fontsize=11)
        return document.tobytes()


def solved_paper(questions: int = 6, per_page: int = 2) -> bytes:
    pages, text = [], []
    for number in range(1, questions + 1):
        text.append(f"Question {number}\n[1 Mark]\nEXPLANATION\nPoint of question {number}.\nANSWER\nAnswer {number}")
        if len(text) == per_page:
            pages.append("\n".join(text))
            text = []
    if text:
        pages.append("\n".join(text))
    return pdf_of(pages)


class Session:
    """A fake PW AI session: ``reply(kind, task text)`` answers each call; every call is recorded."""

    def __init__(self, reply):
        self.reply, self.calls, self.lock = reply, [], threading.Lock()

    def json(self, kind, models, system, parts, schema, *, max_tokens=65000):
        text = "\n".join(p.get("text", "") for p in parts if isinstance(p, dict) and "text" in p)
        with self.lock:
            self.calls.append({"kind": kind, "text": text, "system": system})
        return self.reply(kind, text)


def _question(number: str, page: int = 1) -> dict:
    return {"number": number, "section": "A", "marks": 1, "kind": "very_short", "text": f"Question {number}",
            "options": [], "parts": [], "or": None, "figure": None, "asks_diagram": False, "page": page}


def group_reader(per_page: int = 2, broken: set[str] = frozenset()):
    """PW AI reading the questions on an extract's pages (only those asked for), pages counted in the extract."""
    def read(kind, text):
        if kind == "coverage check":
            pages = int(re.search(r"The file has (\d+) page", text).group(1))
            return {"reviewed_pages": list(range(1, pages + 1)), "unreadable_pages": [], "issues": []}
        found = re.search(r"holds pages (\d+) to (\d+) of the file", text)
        first, last = int(found.group(1)), int(found.group(2))
        only = re.search(r"only questions ([\d, ]+)\)", text)
        wanted = {n.strip() for n in only.group(1).split(",")} if only else None
        questions, answers = [], []
        for page in range(first, last + 1):
            for number in range((page - 1) * per_page + 1, page * per_page + 1):
                if (wanted and str(number) not in wanted) or str(number) in broken:
                    continue
                questions.append({**_question(str(number)), "page": page - first + 1})
                answers.append({"number": str(number), "answer": f"Answer {number}",
                                "points": [f"Point of question {number}."]})
        return {"board": "CBSE", "subject": "Science", "language": "english", "has_answers": True,
                "sections": [{"id": "A", "title": "SECTION — A"}], "questions": questions, "answers": answers}
    return read


def first_reading(source) -> tuple[dict, dict]:
    """Run 31's reading: only Q.1 of the file."""
    found = paper.normalise({"subject": "Science", "language": "english", "has_answers": True,
                             "sections": [{"id": "A", "title": "SECTION — A"}], "questions": [_question("1")]},
                            "auto", source=source)
    key = paper.normalise_key({"kind": "", "answers": [{"number": "1", "answer": "Answer 1",
                                                        "points": ["Point of question 1."]}]},
                              found, file="paper", source=source)
    return found, key


# --------------------------------------------------------------------------- coverage
def test_the_question_numbers_the_file_prints_are_counted_free():
    source = type("S", (), {"text": "=== Page 1 ===\nQuestion 1\nQuestion 2 (a) to (d)\n=== Page 2 ===\n"
                                    "Q.3 [1 Mark]\nIn Question 4 we saw\nQuestion 5 (Main & OR)\nQuestion 6 marks"})()
    assert coverage.printed_numbers(source) == {"1": 1, "2": 1, "3": 2, "5": 2}
    assert coverage.printed_numbers(type("S", (), {"text": "Q.1 only"})()) == {}     # one label is not a numbering


def test_a_reading_that_lost_questions_is_repaired_from_their_own_pages(tmp_path):
    source = sources.load("paper", "solved.pdf", solved_paper(6))
    found, key = first_reading(source)
    session = Session(group_reader())
    steps = []
    fixed, fixed_key, checks = coverage.ensure(lambda: session, ["m"], source, None, found, key, language="auto",
                                               rules="", folder=tmp_path, say=lambda *a: steps.append(a[0]))
    assert [q["number"] for q in fixed["questions"]] == ["1", "2", "3", "4", "5", "6"]
    assert [q["page"] for q in fixed["questions"]] == [1, 1, 2, 2, 3, 3]        # the file's pages, not the extract's
    assert set(fixed_key["answers"]) == {"1", "2", "3", "4", "5", "6"}
    assert fixed_key["answers"]["5"]["points"] == ["Point of question 5."]
    assert checks[0]["check"] == "Every question of the file read" and checks[0]["result"] == "ok"
    assert "2, 3, 4, 5, 6 read again from their pages" in checks[0]["detail"]
    assert checks[1] == {"check": "Reading checked against the file (PW AI)", "result": "ok",
                         "detail": "All 3 pages checked: nothing missing or changed after the repair."}
    kinds = [c["kind"] for c in session.calls]
    assert kinds[0] == "coverage check" and all(k.startswith("question paper, pages ") for k in kinds[1:])
    assert all("only questions" in c["text"] for c in session.calls[1:])
    # Each page is asked for on its own, and only for the questions that start on it (row 37, 15 Dec 2026:
    # asked for pages 6-9 and four numbers in one go, PW AI gave back the first and left Q.18 and Q.19 out).
    asked = {c["kind"]: re.search(r"\(only questions ([\d, ]+)\)", c["text"]).group(1) for c in session.calls[1:]}
    assert asked == {"question paper, pages 1-1": "2", "question paper, pages 2-2": "3, 4",
                     "question paper, pages 3-3": "5, 6"}
    saved = json.loads((tmp_path / "paper.json").read_text("utf-8"))         # Try again reuses the repaired reading
    assert len(saved["paper"]["questions"]) == 6

    again = Session(lambda kind, text: pytest.fail("nothing should be asked again"))
    reused, _key, checks = coverage.ensure(lambda: again, ["m"], source, None, fixed, fixed_key, language="auto",
                                           rules="", folder=tmp_path, say=lambda *a: None)
    assert len(reused["questions"]) == 6 and checks[0]["result"] == "ok" and not again.calls


def test_questions_still_missing_need_attention_and_try_again_reads_them_again(tmp_path):
    source = sources.load("paper", "solved.pdf", solved_paper(6))
    found, key = first_reading(source)
    still = Session(group_reader(broken={"4", "5"}))
    found, key, checks = coverage.ensure(lambda: still, ["m"], source, None, found, key, language="auto", rules="",
                                         folder=tmp_path, say=lambda *a: None)
    assert [q["number"] for q in found["questions"]] == ["1", "2", "3", "6"]
    assert checks[0]["result"] == "attention" and "questions 4, 5" in checks[0]["detail"]
    assert "the copy has only 4" in checks[0]["detail"] and "Try again" in checks[0]["detail"]
    later = Session(group_reader())
    found, key, checks = coverage.ensure(lambda: later, ["m"], source, None, found, key, language="auto", rules="",
                                         folder=tmp_path, say=lambda *a: None)
    assert [q["number"] for q in found["questions"]] == ["1", "2", "3", "4", "5", "6"] and checks[0]["result"] == "ok"
    # only what is missing is paid for, each page on its own
    assert sorted(c["kind"] for c in later.calls) == ["question paper, pages 2-2", "question paper, pages 3-3"]


def test_a_part_the_reading_lost_is_read_again_and_changed_words_are_only_reported(tmp_path):
    source = sources.load("paper", "solved.pdf", solved_paper(4))
    found = paper.normalise({"language": "english", "questions": [_question(str(n), page=(n + 1) // 2)
                                                                    for n in range(1, 5)]}, "auto", source=source)

    def reply(kind, text):
        if kind == "coverage check":
            return {"reviewed_pages": [1, 2], "unreadable_pages": [], "issues": [
                {"page": 2, "kind": "missing_part", "number": "3", "detail": "Its OR part is not in the reading."}]}
        return group_reader()(kind, text)
    session = Session(reply)
    found, _key, checks = coverage.ensure(lambda: session, ["m"], source, None, found, None, language="auto",
                                          rules="", folder=tmp_path, say=lambda *a: None)
    assert [c["kind"] for c in session.calls] == ["coverage check", "question paper, pages 2-2"]
    assert checks[1]["result"] == "ok"                                    # repaired: nothing left to look at

    # 15 Dec 2026: a part the file itself shows the reading is short of, which the file's lines cannot
    # give (a matrix, stacked maths), is read again from its page the same way (typed.complete's "unread").
    def clean(kind, text):
        if kind == "coverage check":
            return {"reviewed_pages": [1, 2], "unreadable_pages": [], "issues": []}
        return group_reader()(kind, text)
    session = Session(clean)
    again = paper.normalise({"language": "english", "questions": [_question(str(n), page=(n + 1) // 2)
                                                                    for n in range(1, 5)]}, "auto", source=source)
    coverage.ensure(lambda: session, ["m"], source, None, again, None, language="auto", rules="",
                    folder=tmp_path / "short", say=lambda *a: None, also={"2": 1, "9": 2})
    assert [c["kind"] for c in session.calls] == ["coverage check", "question paper, pages 1-1"]   # Q.9 is not read
    assert "only questions 2" in session.calls[1]["text"]

    # Words the check thinks were changed are said, never read again: on 14 Dec 2026 that second
    # reading of 12 pages out of 13 took eleven minutes and changed nothing.
    def changed(kind, text):
        return {"reviewed_pages": [1, 2], "unreadable_pages": [], "issues": [
            {"page": 2, "kind": "source_mismatch", "number": "3", "detail": "\"Point\" was changed."}]}
    session = Session(changed)
    _found, _key, checks = coverage.ensure(lambda: session, ["m"], source, None, found, None, language="auto",
                                           rules="", folder=tmp_path / "said", say=lambda *a: None)
    assert [c["kind"] for c in session.calls] == ["coverage check"]
    assert checks[1]["result"] == "attention" and "Point" in checks[1]["detail"]

    def partial(kind, text):
        return {"reviewed_pages": [1], "unreadable_pages": [], "issues": []}
    _found, _key, checks = coverage.ensure(lambda: Session(partial), ["m"], source, None, found, None,
                                           language="auto", rules="", folder=tmp_path / "x", say=lambda *a: None)
    assert checks[1] == {"check": "Reading checked against the file (PW AI)", "result": "advice",
                         "detail": "PW AI did not check every page of the file."}


def test_a_paper_too_long_to_read_at_once_is_read_a_few_pages_at_a_time(tmp_path, monkeypatch):
    monkeypatch.setattr(ai, "RETRY_PAUSE", 0.0)
    source = sources.load("paper", "solved.pdf", solved_paper(12))        # 6 pages: groups 1-4 and 5-6
    reader = group_reader()

    def reply(kind, text):
        if kind == "question paper":
            raise ai.AIError("PW AI's answer was cut off")
        return reader(kind, text)
    session = Session(reply)
    found, key = paper.read(lambda: session, ["m"], source, None, language="auto", rules="", folder=tmp_path,
                            say=lambda *a: None)
    assert [q["number"] for q in found["questions"]] == [str(n) for n in range(1, 13)]
    assert [q["page"] for q in found["questions"]] == [1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6]
    assert sorted(c["kind"] for c in session.calls) == ["question paper", "question paper, pages 1-4",
                                                        "question paper, pages 5-6"]
    assert "its page 5 (the file's page 5) is there only to finish a question" in session.calls[1]["text"] or \
        "its page 5 (the file's page 5) is there only to finish a question" in session.calls[2]["text"]
    assert len(key["answers"]) == 12 and key["file"] == "paper"
    assert paper.groups_of([9, 1, 2, 3, 4, 5, 7]) == [(1, 4), (5, 5), (7, 7), (9, 9)]


def test_a_page_group_nobody_answers_is_asked_once_more(tmp_path, monkeypatch):
    monkeypatch.setattr(ai, "RETRY_PAUSE", 0.0)
    source = sources.load("paper", "solved.pdf", solved_paper(12))
    reader = group_reader()
    asked = []

    def reply(kind, text):
        asked.append(kind)
        if kind == "question paper" or (kind.endswith("5-6") and asked.count(kind) == 1):
            raise ai.AIError("PW AI did not answer")
        return reader(kind, text)
    session = Session(reply)
    found, _key = paper.read(lambda: session, ["m"], source, None, language="auto", rules="", folder=tmp_path,
                             say=lambda *a: None)
    assert asked.count("question paper, pages 5-6") == 2
    assert [q["number"] for q in found["questions"]] == [str(n) for n in range(1, 13)]
    assert [q["page"] for q in found["questions"]] == [1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6]


def test_a_slow_page_group_is_asked_a_second_time_beside_the_first(tmp_path, monkeypatch):
    import time

    monkeypatch.setattr(paper, "HEDGE_AFTER", 0.2)
    source = sources.load("paper", "solved.pdf", solved_paper(12))
    reader = group_reader()
    asked = []

    def reply(kind, text):
        asked.append(kind)
        if kind.endswith("5-6") and asked.count(kind) == 1:
            time.sleep(4.0)                                                # the first asking hangs
        return reader(kind, text)
    start = time.monotonic()
    raw = paper.read_groups(lambda: Session(reply), ["m"], source, [(1, 4), (5, 6)], language="auto", rules="")
    assert time.monotonic() - start < 3.5                                 # the hung asking is not waited for
    assert asked.count("question paper, pages 5-6") == 2 and raw["unread_pages"] == []
    assert len(raw["questions"]) == 12


# --------------------------------------------------------------------------- exact
KEY = {"kind": "solutions", "file": "paper", "code": "", "answers": {
    "1": {"answer": "Benzene (C_6H_6)", "points": [FIRST, SECOND], "or_answer": "", "or_points": [], "figures": []}}}
PAPER = {"board": "CBSE", "class": "10", "subject": "Science", "code": "31/1/1", "year": "2020", "language": "english",
         "sections": [{"id": "A", "title": "SECTION — A"}], "questions": [_question("1")], "has_answers": True}
REWORDED = {"number": "1", "ans": ["Benzene (C_6H_6)"], "blocks": [
    {"type": "subhead", "text": "Cyclic Unsaturated Carbon Compound:"},
    {"type": "bullet", "label": "Definition:", "text": "A cyclic unsaturated carbon compound consists of carbon atoms "
     "arranged in a closed ring containing at least one double or triple covalent bond between carbon atoms."},
    {"type": "bullet", "label": "Example:", "text": SECOND.split(": ", 1)[1]}]}
FORMATTED = {"number": "1", "ans": ["Benzene (C_6H_6)"], "blocks": [
    {"type": "bullet", "label": "Cyclic Unsaturated Hydrocarbon:", "text": FIRST.split(": ", 1)[1]},
    {"type": "bullet", "label": "Primary Example — Benzene ([[MATH_INLINE: C_6H_6]]):", "text": SECOND.split(": ", 1)[1]}]}


def test_only_the_format_may_change_in_a_verified_answer():
    found = exact.applies(KEY, "1")
    assert exact.differences(FORMATTED, found) == ([], [])                 # labels, bullets and maths tags: format
    missing, added = exact.differences(REWORDED, found)
    assert {"definition", "consists"} <= set(added) and {"has", "hydrocarbon", "primary"} <= set(missing)
    said = exact.problem_words(missing, added)
    assert said.startswith('added "') and '"definition"' in said and 'left out or changed "' in said
    printed = exact.from_key(REWORDED, PAPER["questions"][0], found, "english")
    assert printed["blocks"][0] == {"type": "bullet", "label": "Cyclic Unsaturated Hydrocarbon:",
                                    "text": FIRST.split(": ", 1)[1]}
    assert exact.differences(printed, found) == ([], [])
    assert exact.applies({**KEY, "kind": "answer_key"}, "1") is None      # final answers only: PW AI explains


def _write(tmp_path, replies):
    calls = []

    def reply(kind, text):
        calls.append(kind)
        return {"questions": [replies[len(calls) - 1]], "doubts": []}
    session = Session(reply)
    copy = answer.write(lambda: session, ["m"], PAPER, KEY, {"paper": type("P", (), {
        "ai_parts": lambda self: [{"text": "[the paper]"}], "role": "paper", "kind": "pdf", "pages": 1})(), "key": None},
        rules="", diagrams="draw", folder=tmp_path, say=lambda *a: None)
    return copy, session


def test_a_solved_answer_is_formatted_from_the_file_with_no_pw_ai_call(tmp_path):
    copy, session = _write(tmp_path, [])
    assert not session.calls                               # the file has it: nothing is asked or waited for
    assert copy["exact"] == {"checked": ["1"], "asked_again": [], "from_file": [], "formatted": ["1"]}
    [question] = model.copy_questions(copy)
    assert question["ans"] == ["Benzene (C_6H_6)"]
    assert question["blocks"][0] == {"type": "bullet", "label": "Cyclic Unsaturated Hydrocarbon:",
                                     "text": FIRST.split(": ", 1)[1]}
    assert exact.differences(question, KEY["answers"]["1"]) == ([], [])


def test_the_file_s_lines_are_set_by_the_dot_number_or_label_they_are_printed_with():
    found = {"answer": "• Main Question: (d) Both\n", "or_answer": "OR Question: (b) Displacement",
             "points": ["• Main Question — Lime:\n• Two reactants combine.\n1. Sodium Hydroxide (NaOH): Used in soaps.\n"
                        "Na_2CO_3 + 10H_2O → Na_2CO_3·10H_2O"],
             "or_points": ["Given u = −25 cm:", "• (i) Distance (v): [[MATH_INLINE: \\frac{1}{v}]] = 2"],
             "figures": [], "or_figures": [{"file": "paper", "page": 1, "box": [100, 100, 500, 300]}],
             "or_figure_after": ["Given u = −25 cm:"]}
    made = exact.formatted({"number": "5"}, found, "english", [], found["or_figures"])
    assert made["ans"] == ["Main: (d) Both", "OR: (b) Displacement"]      # the copy's own labels, printed once
    kinds = [(b["type"], b.get("label") or b.get("marker") or "") for b in made["blocks"]]
    assert kinds == [("subhead", ""), ("bullet", ""), ("step", "Sodium Hydroxide (NaOH):"), ("equation", ""),
                     ("or", ""), ("subhead", ""), ("figure", ""), ("bullet", "(i) Distance (v):")]
    assert made["blocks"][1]["text"] == "Two reactants combine." and made["blocks"][2]["marker"] == "1."
    assert exact.differences(made, found) == ([], [])


def test_an_answer_pw_ai_wrote_from_a_solution_is_printed_from_the_file_with_no_second_asking(tmp_path, monkeypatch):
    # A solution without its final answer line is written by PW AI; its words are still the file's. A
    # reworded answer is printed from the file at once: row 24 (15 Dec 2026) asked PW AI again for 18
    # answers, 6 at a time, for over twenty minutes, and printed them from the file in the end anyway.
    monkeypatch.setitem(KEY["answers"], "1", {**KEY["answers"]["1"], "answer": ""})
    copy, session = _write(tmp_path, [REWORDED])
    assert [c["kind"] for c in session.calls] == ["answers A"]
    assert "THE FILE'S SOLUTIONS ARE VERIFIED: FORMAT THEM, NEVER CHANGE THEM" in session.calls[0]["system"]
    assert copy["exact"] == {"checked": ["1"], "asked_again": [], "from_file": ["1"], "formatted": []}
    [question] = model.copy_questions(copy)
    assert question["blocks"][0]["label"] == "Cyclic Unsaturated Hydrocarbon:"
    copy, again = _write(tmp_path, [])                                   # Try again: both answers are reused
    assert not again.calls and copy["exact"]["from_file"] == ["1"]


# --------------------------------------------------------------------------- final check
def _copy(lines: list[str], number: str = "1") -> dict:
    return {"header": "", "title": "T", "subtitle": "S", "language": "english", "figures": {}, "sections": [
        {"heading": "SECTION — A", "questions": [{"number": number, "ans": ["Benzene"],
                                                  "blocks": [{"type": "text", "text": t} for t in lines]}]}]}


def test_a_final_correction_may_repair_notation_never_words():
    artifacts, _chemistry, _rules = final_check._concise()
    copy = _copy(["Water boils at 100 circtextC.", "Benzene has six carbon atoms."])
    words = [{"path": "/sections/0/questions/0/blocks/1/text", "before": "Benzene has six carbon atoms.",
              "after": "Benzene consists of six carbon atoms."}]
    assert final_check.apply_edits(copy, words, artifacts) == 0 and "has six" in copy["sections"][0]["questions"][0]["blocks"][1]["text"]
    notation = [{"path": "/sections/0/questions/0/blocks/0/text", "before": "Water boils at 100 circtextC.",
                 "after": "Water boils at 100 °C."}]
    assert final_check.apply_edits(copy, notation, artifacts) == 1
    assert copy["sections"][0]["questions"][0]["blocks"][0]["text"] == "Water boils at 100 °C."
    number = [{"path": "/sections/0/questions/0/blocks/0/text", "before": "Water boils at 100 °C.",
               "after": "Water boils at 90 °C."}]
    assert final_check.apply_edits(copy, number, artifacts) == 0


def test_concise_notes_local_findings_run_on_the_printed_pdf():
    artifacts, chemistry, _rules = final_check._concise()
    copy = _copy(["Pb(s)+CuCl_2(aq)→PbCl_2(aq)+Cu(s)"])
    copy["sections"][0]["questions"].append({"number": "2", "ans": ["x"], "blocks": []})
    pages, found = final_check.local_findings(copy, pdf_of(["Q.1 Benzene at 25 circtextC", ""]), artifacts, chemistry)
    assert pages == 2
    assert {"page": 1, "kind": "formula_render", "detail": "Printed notation artifact: circtextC"} in found
    assert {"page": 2, "kind": "unreadable", "detail": "The page has no text."} in found
    assert {"page": 0, "kind": "missing_content", "detail": "Not on any page: Q.2"} in found
    assert any(f["detail"].startswith("Chemistry at /sections/0/questions/0/blocks/0/text") for f in found)


def test_the_free_check_reports_changed_words_only_in_what_the_copy_prints():
    # row 4, 15 Dec 2026: PW AI's guess of a solutions file's question words was reported, though the copy never
    # prints a question's words; row 16: an answer holding the file's map named what the map's key shows.
    said = {n: f"alpha{n} beta{n} gamma{n} delta{n} epsilon{n} zeta{n} theta{n} kappa{n} lambda{n} sigma{n} "
               f"omega{n} tau{n} " * 2 for n in range(1, 11)}
    text = "=== Page 1 ===\n" + "\n".join(f"Question {n}\n{said[n]}" for n in range(1, 11))
    source = type("S", (), {"text": text, "pages": 1})()
    questions = [{"number": str(n), "page": 1, "text": ""} for n in range(1, 11)]
    questions[0]["text"] = "Describe the orchard harvest window clearly"           # guessed question words
    answers = {str(n): {"answer": said[n]} for n in range(1, 11)}
    answers["2"] = {"answer": said[2] + " mangrove estuary lagoon delta", "figures": [{"file": "paper"}]}
    answers["3"] = {"answer": said[3] + " invented reasons nobody printed anywhere"}
    answers["4"] = {"answer": said[4] + " alpha4beta"}                                # glued to a longer file word
    found = coverage.free_check(source, {"questions": questions}, {"file": "paper", "answers": answers})
    assert found and found["free"] and [i["number"] for i in found["issues"]] == ["3"]
    assert "invented" in found["issues"][0]["detail"]


def test_a_saved_free_check_is_made_again_with_todays_rules(tmp_path):
    # row 4, 15 Dec 2026: Try again reused the old free check, whose notes were about question words the copy
    # never prints. A check made from the file's text costs nothing, so it is made again.
    said = {n: " ".join(f"word{n}x{k}" for k in range(30)) for n in range(1, 11)}
    text = "=== Page 1 ===\n" + "\n".join(f"Question {n}\n{said[n]}" for n in range(1, 11))
    source = type("S", (), {"text": text, "pages": 1, "sha256": "f"})()
    found = {"questions": [{"number": str(n), "page": 1, "text": ""} for n in range(1, 11)]}
    key = {"file": "paper", "answers": {str(n): {"answer": said[n]} for n in range(1, 11)}}
    stale = {"done": True, "free": True, "problem": "", "reviewed_pages": [1], "unreadable_pages": [], "share": 1,
             "issues": [{"page": 1, "kind": "source_mismatch", "number": "1", "detail": "words the file does not print: x"}]}
    (tmp_path / coverage.CACHE).write_text(json.dumps({"version": coverage.VERSION, "review": stale, "repaired": [],
                                                       "identity": coverage._identity(source, found, key)}), "utf-8")
    never = Session(lambda kind, text: pytest.fail("a free check asks PW AI nothing"))
    _found, _key, checks = coverage.ensure(lambda: never, ["m"], source, None, found, key, language="auto",
                                           rules="", folder=tmp_path, say=lambda *a: None)
    check = next(c for c in checks if c["check"] == "Reading checked against the file's own text")
    assert check["result"] == "ok" and not never.calls


def test_a_missing_character_pw_ai_reports_on_a_page_that_has_none_is_not_kept():
    note = {"page": 1, "kind": "rendering", "detail": "Missing glyph in 'high-value'"}
    import pymupdf

    assert final_check._no_bad_glyph(note, pdf_of(["A high-value answer"]))
    with pymupdf.open() as document:                  # a page that prints an empty box where a character was
        document.new_page().insert_text((72, 72), "A high□value answer", fontname="china-s")
        boxed = document.tobytes()
    assert not final_check._no_bad_glyph(note, boxed)
    assert not final_check._no_bad_glyph({**note, "detail": "Fraction overlaps the text"}, pdf_of(["A high-value"]))
    assert not final_check._no_bad_glyph(note, b"not a pdf")


def test_the_final_check_prints_one_correction_again_and_checks_it_again(tmp_path):
    copy = _copy(["Water boils at 100 circtextC."])
    first = tmp_path / "copy.pdf"
    first.write_bytes(pdf_of(["Q.1 Benzene Water boils at 100 circtextC."]))
    reviews = [
        {"reviewed_pages": [1], "unreadable_pages": [], "issues": [
            {"page": 1, "kind": "formula_render", "detail": "circtextC printed"}],
         "edits": [{"path": "/sections/0/questions/0/blocks/0/text", "before": "Water boils at 100 circtextC.",
                    "after": "Water boils at 100 °C."}]},
        {"reviewed_pages": [1], "unreadable_pages": [], "issues": [], "edits": []}]
    session = Session(lambda kind, text: reviews[len(session.calls) - 1])
    printed = []

    def reprint(corrected):
        printed.append(corrected["sections"][0]["questions"][0]["blocks"][0]["text"])
        target = tmp_path / "again.pdf"
        target.write_bytes(pdf_of(["Q.1 Benzene Water boils at 100 C."]))
        return target

    outcome = final_check.run(lambda: session, ["m"], copy, first, reprint, folder=tmp_path, say=lambda *a: None)
    assert printed == ["Water boils at 100 °C."] and copy["sections"][0]["questions"][0]["blocks"][0]["text"] == printed[0]
    assert outcome["verdict"] == "passed" and outcome["corrections"] == 1 and [c["kind"] for c in session.calls] == [
        "final check", "final check"]
    assert "CHEMICAL FORMULAS" in session.calls[0]["system"]                  # concise notes' chemistry rules
    [check] = final_check.findings(outcome)
    assert check["result"] == "ok" and "1 notation fix made and the copy printed again" in check["detail"]

    again = Session(lambda kind, text: pytest.fail("the same copy is not checked twice"))
    final_check.run(lambda: again, ["m"], copy, tmp_path / "again.pdf", reprint, folder=tmp_path, say=lambda *a: None)
    assert not again.calls


def test_a_copy_whose_words_are_the_same_but_print_differently_is_checked_again(tmp_path):
    # row 41, 15 Dec 2026: a new version printed "\textpi" as π; the copy's words were the same, so the old
    # review's "extpi" was reused for a page that no longer has it.
    copy = _copy(["Area = \\textpi r squared."])
    old = tmp_path / "old.pdf"
    old.write_bytes(pdf_of(["Q.1 Benzene Area = extpi r squared."]))
    first = Session(lambda kind, text: {"reviewed_pages": [1], "unreadable_pages": [], "edits": [], "issues": [
        {"page": 1, "kind": "formula_render", "detail": "extpi printed"}]})
    outcome = final_check.run(lambda: first, ["m"], copy, old, lambda c: None, folder=tmp_path, say=lambda *a: None)
    assert outcome["blocking"] and len(first.calls) == 1
    new = tmp_path / "new.pdf"
    new.write_bytes(pdf_of(["Q.1 Benzene Area = pi r squared."]))
    second = Session(lambda kind, text: {"reviewed_pages": [1], "unreadable_pages": [], "edits": [], "issues": []})
    outcome = final_check.run(lambda: second, ["m"], copy, new, lambda c: None, folder=tmp_path, say=lambda *a: None)
    assert len(second.calls) == 1 and outcome["verdict"] == "passed" and not outcome["blocking"]
    same = Session(lambda kind, text: pytest.fail("a copy that prints the same is not checked twice"))
    final_check.run(lambda: same, ["m"], copy, new, lambda c: None, folder=tmp_path, say=lambda *a: None)
    assert not same.calls


def test_a_final_check_that_did_not_see_every_page_is_said_and_problems_need_attention(tmp_path):
    copy = _copy(["Benzene has six carbon atoms."])
    printed = tmp_path / "copy.pdf"
    printed.write_bytes(pdf_of(["Q.1 Benzene has six carbon atoms.", "more"]))
    session = Session(lambda kind, text: {"reviewed_pages": [1], "unreadable_pages": [], "issues": []})
    outcome = final_check.run(lambda: session, ["m"], copy, printed, lambda c: None, folder=tmp_path,
                              say=lambda *a: None)
    [check] = final_check.findings(outcome)
    assert outcome["verdict"] == "unreviewed" and check["result"] == "advice"
    assert check["detail"] == "PW AI did not inspect every page of the printed copy."

    layout = Session(lambda kind, text: {"reviewed_pages": [1, 2], "unreadable_pages": [], "issues": [
        {"page": 2, "kind": "layout", "detail": "Text runs past the right edge."},
        {"page": 1, "kind": "clarity", "detail": "An odd phrase."}]})
    outcome = final_check.run(lambda: layout, ["m"], copy, printed, lambda c: None, folder=tmp_path / "y",
                              say=lambda *a: None)
    checks = final_check.findings(outcome)
    assert checks[0]["result"] == "attention" and "page 2: Text runs past the right edge." in checks[0]["detail"]
    assert checks[1]["result"] == "advice" and "the content was not changed" in checks[1]["check"]


def test_a_number_that_goes_on_is_no_step_and_a_wrapped_line_is_joined_back():
    """Row 36 (15 Dec 2026) printed "0." as a step number and then "6990 = …"; row 37 printed
    "(x + 7)(x −" and, under it, an auto-numbered "3. = 0", where the file wraps one line in two."""
    block = exact._block("0.6990 = \\frac{E_a}{19.147} ⇒ E_a = 15.62 kJ")
    assert block["type"] != "step" and block["text"].startswith("0.6990 = ")
    assert exact._block("12.5 cm is the side")["type"] == "text"
    assert exact._block("1. Draw a circle of radius 4 cm.") == {"type": "step", "marker": "1.", "label": "",
                                                                 "text": "Draw a circle of radius 4 cm."}
    assert exact._block("2) Find x")["marker"] == "2." and exact._block("Step 3: Add them")["marker"] == "3."
    blocks = exact._point_blocks(["• (xiii) Determinant Equation: 2x^2 + 8x − 42 = 0 ⇒ (x + 7)(x −",
                                  "3) = 0 ⇒ x = 3, −7.", "• (xiv) Principal Value: π − π/4"])
    assert [(b["label"], b["text"]) for b in blocks] == [
        ("(xiii) Determinant Equation:", "2x^2 + 8x − 42 = 0 ⇒ (x + 7)(x − 3) = 0 ⇒ x = 3, −7."),
        ("(xiv) Principal Value:", "π − π/4")]
    # a line that ends a sentence, or a numbered step after it, stays its own line
    assert len(exact._point_blocks(["Given: a = 2.", "So the area is 4."])) == 2
    assert len(exact._point_blocks(["Use the formula (area of a circle =", "1. Draw it"])) == 2


def test_a_text_symbol_written_with_one_backslash_in_the_json_answer_is_kept():
    """Run 141 (15 Dec 2026): "\\textpi" in PW AI's JSON read as a tab and "extpi", printed "extpi"."""
    assert ai.loads(r'{"t": "\\frac{\\text{\textpi} R^2}{\\text{\textsum} f_i} \textsurd 3"}')["t"] == \
        r"\frac{\text{\textpi} R^2}{\text{\textsum} f_i} \textsurd 3"
    assert ai.loads('{"t": "a\\tb"}')["t"] == "a\tb"                     # a real tab before a word stays one
