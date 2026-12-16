"""The answer copy's writing and checking (note_studio/answers: answer.py, checks.py, chem.py),
offline: a fake PW AI session answers by kind and records its calls; uploads are stand-ins."""
from __future__ import annotations

import contextvars
import copy as copying
import json
import re
import threading
from dataclasses import dataclass, field

import pytest

from note_studio.answers import answer, checks, chem, model
from note_studio.typeset import ai


# --------------------------------------------------------------------------- stand-ins
@dataclass
class FakeSource:
    role: str = "paper"
    name: str = "paper.pdf"
    kind: str = "pdf"
    pages: int = 4
    text: str = ""
    sha256: str = "0" * 64
    images: list = field(default_factory=list)

    def ai_parts(self):
        return [{"text": f"[the {self.role} file {self.name}]"}]


class FakeSession:
    """Answers each call with ``reply(kind, numbers, call_number)``; records every call."""

    def __init__(self, reply):
        self.reply = reply
        self.calls = []
        self.lock = threading.Lock()

    def json(self, kind, models, system, parts, schema, *, max_tokens=65000):
        text = parts[-1]["text"].split("The uploaded key")[0]
        numbers = re.findall(r'"number": "([^"]+)"', text)
        with self.lock:
            self.calls.append({"kind": kind, "numbers": numbers, "system": system, "parts": parts, "models": models})
            count = len(self.calls)
        return self.reply(kind, numbers, count)


OPTIONS = [{"letter": "a", "text": "Combination reaction"}, {"letter": "b", "text": "Displacement reaction"},
           {"letter": "c", "text": "Decomposition reaction"}, {"letter": "d", "text": "Double displacement reaction"}]


def _question(number, section, marks, kind, **more):
    base = {"number": number, "section": section, "marks": marks, "marks_text": model.marks_text(marks), "kind": kind,
            "text": f"Question {number}", "options": [], "parts": [], "choose": "", "or": None, "figure": None,
            "asks_diagram": False, "page": 1}
    base.update(more)
    return base


def _paper(language="english"):
    return {
        "board": "CBSE", "class": "10", "subject": "Science", "code": "31/1/1", "year": "2025", "set": "",
        "time": "3 hours", "max_marks": 80, "language": language, "has_answers": False,
        "sections": [{"id": "A", "title": "SECTION A", "note": ""}, {"id": "B", "title": "SECTION B", "note": ""}],
        "questions": [
            _question("1", "A", 1, "mcq", text="Zn + CuSO4 → ZnSO4 + Cu is a", options=OPTIONS),
            _question("2", "A", 1, "very_short", text="Name SO4 2−.", **{"or": {"text": "Name Cu 2+.", "options": [],
                                                                               "parts": []}}),
            _question("3", "B", 3, "numerical", text="Find v for u = −25 cm, f = −15 cm."),
            _question("4", "B", 4, "case", marks_text="1 × 4 = 4 Marks", asks_diagram=True,
                      parts=[{"label": f"({x})", "text": f"Part {x}", "marks": 1} for x in "abcd"]),
        ],
    }


def _good(number):
    """PW AI's answer for one question of _paper() (with a few faults the tidy step repairs)."""
    return {
        "1": {"number": "1", "ans": ["b) displacement reaction"],
              "blocks": [{"type": "bullet", "label": "Reason", "text": "Zinc is **more reactive** than copper."},
                         {"type": "equation", "text": "Zn(s) + CuSO_4(aq) → ZnSO_4(aq) + Cu(s)"},
                         {"type": "bullet", "label": "Why not (a), (c), (d):", "text": "No two substances combine."}]},
        "2": {"number": "2", "ans": ["SO_4^{2-} (sulphate ion)", "Cu^{2+} (copper ion)"],
              "blocks": [{"type": "subhead", "text": "Main Question — Sulphate Ion"},
                         {"type": "bullet", "text": "Charge: It carries a charge of 2−."},
                         {"type": "or"},
                         {"type": "subhead", "text": "OR Question — Copper Ion:"},
                         {"type": "bullet", "label": "Charge:", "text": "Copper loses two electrons."}]},
        "3": {"number": "Q.3", "ans": ["v = −37.5 cm"],
              "blocks": [{"type": "step", "marker": "1.", "label": "Given:", "text": "u = −25 cm, f = −15 cm"},
                         {"type": "step", "label": "Formula:", "text": "[[MATH_INLINE: \\frac{1}{v} + \\frac{1}{u} = \\frac{1}{f}]]"},
                         {"type": "final", "text": "∴ v = −37.5 cm"},
                         {"type": "figure", "figure": {"kind": "ray", "description": "Concave mirror, object beyond C",
                                                       "labels": ["P", "F", "C"], "caption": "Image by a concave mirror",
                                                       "ref": {"file": "paper", "page": 2, "box": [100, 200, 600, 700]}}}]},
        "4": {"number": "4", "ans": ["(a) Heart", "(b) Four", "(c) Aorta", "(d) Lungs"],
              "blocks": [{"type": "subhead", "text": "(a) Organ:"}, {"type": "bullet", "label": "Organ:", "text": "Heart."},
                         {"type": "subhead", "text": "(b) Chambers:"}, {"type": "bullet", "label": "Count:", "text": "Four."},
                         {"type": "subhead", "text": "(c) Vessel:"}, {"type": "bullet", "label": "Vessel:", "text": "Aorta."},
                         {"type": "subhead", "text": "(d) Oxygen:"}, {"type": "bullet", "label": "Organ:", "text": "Lungs."},
                         {"type": "figure", "figure": {"kind": "biology", "description": "Human heart, sectional view",
                                                       "labels": ["Aorta", "Left ventricle"], "caption": "Fig. 9: Human heart",
                                                       "ref": {"file": "paper", "page": 99, "box": [1, 2, 3, 4]}}},
                         {"type": "poem", "text": "A block of an unknown kind becomes text."},
                         {"type": "mystery"}]},
    }[number]


def _replying(skip=(), doubts=(), change=None):
    """A reply that answers every asked number except ``skip``; ``change(number, answer)`` edits one."""
    def reply(kind, numbers, count):
        found = []
        for number in numbers:
            if number in skip:
                continue
            given = copying.deepcopy(_good(number))
            if change:
                change(number, given)
            found.append(given)
        return {"questions": found, "doubts": [d for d in doubts if d["number"] in numbers]}
    return reply


def _write(tmp_path, session, paper=None, key=None, key_source=None, rules="", said=None):
    paper = paper or _paper()
    sources = {"paper": FakeSource(), "key": key_source}

    def get_session():
        if session is None:
            raise AssertionError("no PW AI session should be needed")
        return session
    return answer.write(get_session, ["gemini-3.7-flash"], paper, key, sources, rules=rules, diagrams="draw",
                        folder=tmp_path, say=(said.append if said is not None else lambda text: None))


# --------------------------------------------------------------------------- answer.write
def test_batches_follow_sections_and_size():
    many = {"questions": [_question(str(n), "A", 1, "mcq") for n in range(1, 13)]
            + [_question(str(n), "B", 3, "short") for n in range(13, 16)]
            + [_question(str(n), "C", 5, "long") for n in range(16, 25)]}
    sizes = [[q["number"] for q in group] for group in answer.batches(many)]
    assert [len(g) for g in sizes] == [10, 2, 3, 8, 1]          # 10 questions; a new section; 40 marks
    assert sizes[0][0] == "1" and sizes[2] == ["13", "14", "15"]
    assert answer.batches({"questions": []}) == []


def test_every_question_answered_in_the_reference_grammar(tmp_path):
    session = FakeSession(_replying())
    copy = _write(tmp_path, session)
    assert model.validate_copy(copy) == []
    assert [c["kind"] for c in sorted(session.calls, key=lambda c: c["kind"])] == ["answers A", "answers B"]
    assert all(c["parts"][0] == {"text": "[the paper file paper.pdf]"} for c in session.calls)
    assert (tmp_path / "answers-01.json").is_file() and (tmp_path / "answers-02.json").is_file()
    assert copy["header"] == "CBSE Class 10 · Science · Code No. 31/1/1"
    assert copy["subtitle"] == "Solved Answer Copy" and copy["meta"] == "Time: 3 hours · Max. Marks: 80"
    assert [s["heading"] for s in copy["sections"]] == ["SECTION — A", "SECTION — B"]
    q1, q2, q3, q4 = model.copy_questions(copy)
    assert q1["ans"] == ["(b) displacement reaction"] and q1["blocks"][0]["label"] == "Reason:"
    assert q2["suffix"] == " (Main & OR)" and q2["ans"] == ["Main: SO_4^{2-} (sulphate ion)", "OR: Cu^{2+} (copper ion)"]
    assert q2["blocks"][0] == {"type": "subhead", "text": "Main Question — Sulphate Ion:"}
    assert q2["blocks"][1] == {"type": "bullet", "label": "Charge:", "text": "It carries a charge of 2−."}
    assert q3["number"] == "3" and q3["suffix"] == "" and q3["marks"] == "3 Marks"
    assert [b.get("marker") for b in q3["blocks"] if b["type"] == "step"] == ["1.", "2."]
    assert q4["suffix"] == " (a) to (d)" and q4["marks"] == "1 × 4 = 4 Marks"
    assert {"type": "text", "text": "A block of an unknown kind becomes text."} in q4["blocks"]
    assert not any(b["type"] == "mystery" for b in q4["blocks"])
    # figures: numbered across the copy in question order; a REF kept only when it points at a real page
    assert [b["id"] for q in (q3, q4) for b in q["blocks"] if b["type"] == "figure"] == ["f1", "f2"]
    assert copy["figures"]["f1"]["ref"] == {"file": "paper", "page": 2, "box": [100, 200, 600, 700]}
    assert copy["figures"]["f1"]["caption"] == "Fig. 1: Image by a concave mirror"
    assert copy["figures"]["f1"]["question"] == "3"
    assert copy["figures"]["f2"]["ref"] is None and copy["figures"]["f2"]["caption"] == "Fig. 2: Human heart"
    assert copy["doubts"] == []


def test_try_again_reuses_saved_answers_without_a_session(tmp_path):
    first = _write(tmp_path, FakeSession(_replying()))
    said = []
    again = _write(tmp_path, None, said=said)
    assert again == first
    assert "Reusing answers for questions 1–2 from the previous attempt" in said
    assert "Reusing answers for questions 3–4 from the previous attempt" in said
    changed = FakeSession(_replying())
    _write(tmp_path, changed, rules="Show the mark split.")                # a changed rule: written again
    assert len(changed.calls) == 2
    assert changed.calls[0]["system"].rstrip().endswith("Show the mark split.")


def test_a_question_left_out_is_asked_once_more(tmp_path):
    def reply(kind, numbers, count):
        return _replying(skip={"2"} if numbers == ["1", "2"] else ())(kind, numbers, count)
    session = FakeSession(reply)
    copy = _write(tmp_path, session)
    asked = [c["numbers"] for c in session.calls if c["kind"] == "answers A"]
    assert asked == [["1", "2"], ["2"]]
    assert model.copy_questions(copy)[1]["number"] == "2"


def test_questions_still_missing_stop_in_plain_words_and_keep_the_rest(tmp_path):
    with pytest.raises(model.AnswerError) as failed:
        _write(tmp_path, FakeSession(_replying(skip={"3", "4"})))
    assert str(failed.value) == ("Questions 3–4 could not be answered. Press Try again: "
                                 "answers already written are reused.")
    assert (tmp_path / "answers-01.json").is_file() and not (tmp_path / "answers-02.json").exists()
    session = FakeSession(_replying())
    _write(tmp_path, session)
    assert [c["kind"] for c in session.calls] == ["answers B"]              # section A was not paid for again


def test_an_uploaded_key_is_followed_exactly(tmp_path):
    key = {"kind": "answer_key", "code": "", "answers": {"1": {"answer": "(c)", "points": [], "or_answer": "",
                                                                "or_points": [], "figures": []}}}
    doubt = {"number": "3", "doubt": "The key's value looks wrong."}
    session = FakeSession(_replying(doubts=[doubt]))
    copy = _write(tmp_path, session, key=key, key_source=FakeSource(role="key", name="key.docx", kind="docx"))
    q1 = model.copy_questions(copy)[0]
    assert q1["ans"] == ["(c) Decomposition reaction"] and q1["blocks"] == []
    numbers = [d["number"] for d in copy["doubts"]]
    assert numbers == ["1", "3"]
    assert "(b)" in copy["doubts"][0]["doubt"] and "(c)" in copy["doubts"][0]["doubt"]
    first = next(c for c in session.calls if c["kind"] == "answers A")
    assert first["parts"][1] == {"text": "[the key file key.docx]"}
    assert '"answer": "(c)"' in first["parts"][-1]["text"] and "FOLLOW IT EXACTLY" in first["system"]
    assert "Word file" in first["parts"][-1]["text"]
    assert model.validate_copy(copy) == []


def test_a_hindi_paper_gets_hindi_words(tmp_path):
    copy = _write(tmp_path, FakeSession(_replying()), paper=_paper("hindi"))
    assert copy["subtitle"] == "हल सहित उत्तर पुस्तिका" and copy["language"] == "hindi"
    q2 = model.copy_questions(copy)[1]
    assert q2["ans"][0].startswith("मुख्य: ") and q2["ans"][1].startswith("अथवा: ")
    assert q2["suffix"] == " (मुख्य एवं अथवा)"
    assert copy["figures"]["f1"]["caption"].startswith("चित्र 1: ")
    assert model.validate_copy(copy) == []


def test_batches_run_in_the_runs_context(tmp_path):
    marker = contextvars.ContextVar("run_marker", default="none")
    marker.set("run-42")
    seen = []

    def reply(kind, numbers, count):
        seen.append((marker.get(), threading.current_thread().name))
        return _replying()(kind, numbers, count)
    _write(tmp_path, FakeSession(reply))
    assert [value for value, _ in seen] == ["run-42", "run-42"]
    assert all(name.startswith("answers") for _, name in seen)


def test_a_cut_off_batch_is_asked_again_in_halves(tmp_path):
    """The user, 12 Dec 2026: maths copies "did not finish". A batch whose answer comes back cut off
    or unreadable is asked again in halves, down to one question, instead of stopping the copy."""
    asked = []

    def reply(kind, numbers, count):
        asked.append(list(numbers))
        if kind == "answers B" and len(numbers) > 1:
            raise ai.AIError("PW AI's answer was cut off")
        return _replying()(kind, numbers, count)
    copy = _write(tmp_path, FakeSession(reply))
    assert [q["number"] for q in model.copy_questions(copy)] == ["1", "2", "3", "4"]
    assert ["3", "4"] in asked and ["3"] in asked and ["4"] in asked
    saved = json.loads((tmp_path / "answers-02.json").read_text(encoding="utf-8"))
    assert [q["number"] for q in saved["questions"]] == ["3", "4"]


def test_one_question_that_is_still_cut_off_stops_with_the_reason(tmp_path):
    def reply(kind, numbers, count):
        if kind == "answers B":
            raise ai.AIError("PW AI's answer was cut off")
        return _replying()(kind, numbers, count)
    with pytest.raises(ai.AIError, match="cut off"):
        _write(tmp_path, FakeSession(reply))


def test_latex_with_one_backslash_in_the_json_answer_is_read():
    """Gemini sometimes writes "\\frac" for "\\\\frac" inside its JSON: "\\left" made the whole answer
    unreadable, and "\\frac", "\\times", "\\right" became a form feed, a tab and a return."""
    one = r'{"t": "\frac{1}{2} \left( x \right) \times \theta \beta \neq \to \sqrt{3}"}'
    assert ai.loads(one)["t"] == r"\frac{1}{2} \left( x \right) \times \theta \beta \neq \to \sqrt{3}"
    two = r'{"t": "\\frac{1}{2} \\left( x \\right)"}'
    assert ai.loads(two)["t"] == r"\frac{1}{2} \left( x \right)"
    real = '```json\n{"t": "one\\nThe next\\tcell \\u00b0 \\"q\\" a\\\\b \\ne) \\ni)"}\n```'
    assert ai.loads(real)["t"] == 'one\nThe next\tcell ° "q" a\\b \ne) \ni)'
    with pytest.raises(ValueError):
        ai.loads("not json")


def test_a_spent_budget_stops_the_answers(tmp_path):
    def reply(kind, numbers, count):
        raise ai.AIError(ai.BUDGET_WORDS, "budget")
    with pytest.raises(ai.AIError) as failed:
        _write(tmp_path, FakeSession(reply))
    assert failed.value.code == "budget"


def test_the_prompt_asks_for_the_better_copy():
    text = answer.system(_paper(), rules="Team rule last.", key_kind="", diagrams="box")
    for words in ('"Main: <final answer>", "OR: <final answer>"', "(b) Displacement reaction", "about 4 eV",
                  "British spelling", "[[MATH_BLOCK: latex]]", "—(Heat)→", "never repeats the Ans text",
                  "5 marks: 80–120", "answer ALL the parts", "labels", "Reason (R) is the correct explanation"):
        assert words in text, words
    assert "FOLLOW IT EXACTLY" not in text
    assert text.endswith("Team rule last.")
    assert text == answer.system(_paper(), rules="Team rule last.", key_kind="", diagrams="draw")
    assert "oneOf" not in json.dumps(answer.schema()) and "anyOf" not in json.dumps(answer.schema())


def test_refs_are_checked_against_the_uploads():
    sources = {"paper": FakeSource(pages=4), "key": FakeSource(role="key", kind="docx", images=[b"1", b"2"])}
    assert answer.clean_ref({"file": "paper", "page": 4, "box": [0.1, 0.2, 0.5, 0.6]}, sources)["box"] == [100, 200, 500, 600]
    assert answer.clean_ref({"file": "paper", "page": 5, "box": [1, 2, 3, 4]}, sources) is None
    assert answer.clean_ref({"file": "paper", "page": 1, "box": [500, 2, 300, 4]}, sources) is None
    assert answer.clean_ref({"file": "key", "image": 2}, sources) == {"file": "key", "image": 2}
    assert answer.clean_ref({"file": "key", "image": 3}, sources) is None
    assert answer.clean_ref({"file": "key", "image": 1}, {"paper": FakeSource(), "key": None}) is None
    assert answer.clean_ref("page 2", sources) is None


def test_answer_lines_are_read_the_way_teams_write_them():
    assert answer.option_letter("(b) Displacement reaction") == ("b", "Displacement reaction")
    assert answer.option_letter("Option (B)") == ("b", "")
    assert answer.option_letter("c. Decomposition") == ("c", "Decomposition")
    assert answer.option_letter("(ख) दूसरा विकल्प") == ("ख", "दूसरा विकल्प")
    assert answer.option_letter("A is true but R is false")[0] == ""
    assert answer.split_choice("Main Question: x") == ("main", "x")
    assert answer.split_choice("अथवा: y") == ("or", "y")
    assert answer.split_choice("Orange juice") == ("", "Orange juice")
    assert answer.number_key("Q.12A.") == answer.number_key("12a") == "12a"
    assert answer.numbers_words(["12", "13", "15", "16", "17", "20A"]) == "12–13, 15–17, 20A"
    one_line = answer._ans_lines(["Main Question: Sulphate ion OR Question: Copper ion"], {"or": {"text": ""}}, "english")
    assert one_line == ["Main: Sulphate ion", "OR: Copper ion"]


def test_a_letter_or_essay_is_judged_by_the_papers_own_word_limit(written):
    copy = copying.deepcopy(written)
    _question_of(copy, "4")["blocks"].append({"type": "text", "text": "Dear Sir, " + "word " * 300})
    assert _results(checks.local(_paper(), None, copy))["Length by marks"]["result"] == "ok"
    paper = _paper()
    paper["questions"][0]["kind"] = "very_short"               # a short answer is never an essay
    _question_of(copy, "1")["blocks"].append({"type": "text", "text": "word " * 300})
    assert "Q.1 (" in _results(checks.local(paper, None, copy))["Length by marks"]["detail"]


# --------------------------------------------------------------------------- checks.tidy
def _copy_with(blocks, ans=("Answer",)):
    return {"header": "H", "title": "T", "subtitle": "Solved Answer Copy", "meta": "", "language": "english",
            "figures": {}, "sections": [{"heading": "SECTION — A", "questions": [
                {"number": "7", "suffix": "", "marks": "3 Marks", "ans": list(ans), "blocks": blocks}]}]}


def test_why_not_lines_go_where_the_paper_shows_no_options():
    """Run 29 (9 Dec 2026): the file showed no options, yet the copy said "Why not (a), (c), (d): 9 is a
    common factor …, 6 and 36 …": PW AI made those options up."""
    blocks = [{"type": "bullet", "label": "Reason:", "text": "The HCF is the product of the common primes."},
              {"type": "bullet", "label": "Why not (a), (c), (d):", "text": "9 is a factor, but not the highest."}]
    copy = _copy_with(copying.deepcopy(blocks), ans=("(b) 18",))
    bare = {"questions": [{"number": "7", "kind": "mcq", "options": [], "text": "Question 7"}]}
    fixed, notes = checks.tidy(copy, bare)
    assert [b["label"] for b in model.copy_questions(fixed)[0]["blocks"]] == ["Reason:"]
    assert notes == ['A "Why not" line about the other options was taken out in Q.7: the file does not show '
                     "those options, so it could only have guessed them."]
    assert model.copy_questions(copy)[0]["blocks"] == blocks              # the copy given is not changed
    shown = {"questions": [{"number": "7", "kind": "mcq", "options": OPTIONS, "text": "Pick one"}]}
    assert len(model.copy_questions(checks.tidy(copy, shown)[0])[0]["blocks"]) == 2       # options shown: kept
    assert len(model.copy_questions(checks.tidy(copy)[0])[0]["blocks"]) == 2              # no paper: as before
    # The Main question shows no options, the OR question shows its own: only the Main part's line goes.
    either = _copy_with(blocks + [{"type": "or"}] + copying.deepcopy(blocks), ans=("Main: (b) 18", "OR: (c) 5"))
    paper_ = {"questions": [{"number": "7", "kind": "mcq", "options": [], "text": "Question 7",
                             "or": {"text": "Pick one", "options": OPTIONS}}]}
    kept = model.copy_questions(checks.tidy(either, paper_)[0])[0]["blocks"]
    assert [b.get("label") for b in kept] == ["Reason:", None, "Reason:", "Why not (a), (c), (d):"]


def test_mcq_letters_are_not_called_checked_when_the_paper_shows_no_options():
    paper_ = {"questions": [{"number": "7", "kind": "mcq", "marks": 1, "options": [], "text": "Question 7"}]}
    copied = {answer.number_key("7"): model.copy_questions(_copy_with([], ans=("(b) 18",)))[0]}
    [found] = checks._mcq(paper_, copied)
    assert found == {"check": "MCQ answers name a paper option", "result": "advice",
                     "detail": "The file shows no options, so the option letters of Q.7 could not be checked "
                               "against the paper; they come from the solutions."}


def test_questions_without_options_are_told_not_to_guess_them():
    group = [_question("1", "A", 1, "mcq", text="Question 1"), _question("2", "A", 1, "mcq", options=OPTIONS)]
    text = answer._parts([], {}, None, group)[-1]["text"]
    assert ("Question(s) 1: the file does not show the options. Give the right option's letter and text exactly "
            "as the key or the solutions give them, and write no \"Why not\" bullet") in text
    assert "Question(s) 2" not in text
    assert "Question(s)" not in answer._parts([], {}, None, group[1:])[-1]["text"]


def test_assembly_reuses_the_source_figure_for_each_answer():
    def ref(role, page):
        return {"file": role, "page": page, "box": [100, 200, 800, 600]}

    paper_ref, key_ref, alternative_ref = ref("paper", 1), ref("key", 1), ref("paper", 2)
    questions = [_question("1", "A", 2, "short", figure=paper_ref),
                 _question("2", "A", 2, "short", figure=paper_ref)]
    questions[1]["or"] = {"figure": alternative_ref, "text": "Draw."}
    paper_ = {"questions": questions, "language": "english"}
    key = {"answers": {"1": {"figures": [key_ref]}}}
    sources = {"paper": FakeSource(), "key": FakeSource(role="key")}
    figure = {"type": "figure", "figure": {"kind": "ray", "description": "Ray diagram", "labels": []}}
    entries = {"1": {"ans": ["See the figure."], "blocks": [figure]},
               "2": {"ans": ["Main: See the figure.", "OR: See the figure."], "blocks": [
                   figure, {"type": "or"}, {**figure, "figure": {**figure["figure"], "new_drawing": True}}]}}
    result = answer.assemble(paper_, entries, key, sources, [])
    assert [item["ref"] for item in result["figures"].values()] == [key_ref, paper_ref, None]
    entries["2"]["blocks"][-1] = figure
    result = answer.assemble(paper_, entries, key, sources, [])
    assert result["figures"]["f3"]["ref"] == alternative_ref


def test_tidy_makes_the_safe_fixes():
    copy = _copy_with([
        {"type": "bullet", "label": "Hydrate:", "text": "• Na_2CO_3· 10H_2O loses water , slowly ( on  heating )."},
        {"type": "bullet", "label": "Water:", "text": "It is H2O; [[MATH_INLINE: H2O]] stays; 2H2O and CuSO4·5H2O too."},
        {"type": "equation", "text": "2 NaCl + H2SO4 —(473 K)→ Na2SO4 + 2 HCl"},
        {"type": "step", "marker": "2.", "label": "", "text": "2. Substitute"},
        {"type": "text", "text": "Session 2024-25, ratio 1 : 2, a : b, self-pollination."},
    ], ans=["v = -37.5 cm; m = - 1.5 at (-3, 4)"])
    before = copying.deepcopy(copy)
    fixed, notes = checks.tidy(copy)
    assert copy == before                                                    # the copy given is not changed
    q = model.copy_questions(fixed)[0]
    assert q["ans"] == ["v = −37.5 cm; m = −1.5 at (−3, 4)"]
    assert q["blocks"][0]["text"] == "Na_2CO_3·10H_2O loses water, slowly (on heating)."
    assert q["blocks"][1]["text"] == "It is H_2O; [[MATH_INLINE: H2O]] stays; 2H_2O and CuSO_4·5H_2O too."
    assert q["blocks"][2]["text"] == "2NaCl + H_2SO_4 —(473 K)→ Na_2SO_4 + 2HCl"
    assert q["blocks"][3]["text"] == "Substitute"
    assert q["blocks"][4]["text"] == "Session 2024-25, ratio 1 : 2, a : b, self-pollination."
    joined = " ".join(notes)
    for words in ("true minus sign", "Stray spaces", "Bullet marks", "subscripts", "coefficients"):
        assert words in joined, words
    assert all("Q.7" in note for note in notes)
    assert checks.tidy(fixed)[1] == []                                       # nothing left to fix


# --------------------------------------------------------------------------- checks.local
@pytest.fixture
def written(tmp_path):
    copy = _write(tmp_path, FakeSession(_replying()))
    return checks.tidy(copy)[0]


def _results(findings):
    return {f["check"]: f for f in findings}


def test_a_sound_copy_passes_every_local_check(written):
    findings = checks.local(_paper(), None, written)
    assert all(f["result"] == "ok" for f in findings), [f for f in findings if f["result"] != "ok"]
    names = set(_results(findings))
    assert {"Every question answered", "Both choices answered (Main & OR)", "Every part answered",
            "MCQ answers name a paper option", "Length by marks", "Chemical equations balanced",
            "Diagrams where the question asks"} <= names


def _question_of(copy, number):
    return next(q for q in model.copy_questions(copy) if q["number"] == number)


@pytest.mark.parametrize("change, check, words, result", [
    (lambda c: c["sections"][1]["questions"].pop(0), "Every question answered", "Q.3", "attention"),
    (lambda c: _question_of(c, "2")["ans"].pop(), "Both choices answered (Main & OR)", "no OR answer line", "attention"),
    (lambda c: (_question_of(c, "4").update(ans=["(a) Heart", "(b) Four", "(d) Lungs"]),
                _question_of(c, "4")["blocks"].pop(4)), "Every part answered", "part (c)", "attention"),
    (lambda c: _question_of(c, "1").update(ans=["(e) Something"]), "MCQ answers name a paper option",
     "not one of the paper's options", "attention"),
    (lambda c: _question_of(c, "1").update(ans=["(b) Combination of metals"]), "MCQ answers name a paper option",
     "does not match option (b)", "attention"),
    (lambda c: _question_of(c, "1").update(ans=["(b)"]), "MCQ answers name a paper option", "only the letter",
     "attention"),
    (lambda c: _question_of(c, "3")["blocks"][0].update(text="Water is H2O."), "Formulas written with subscripts",
     "Q.3 (H2O)", "attention"),
    (lambda c: _question_of(c, "1")["blocks"][1].update(text="H_2 + O_2 → H_2O"), "Chemical equations balanced",
     "2 O on the left, 1 on the right", "attention"),
    (lambda c: _question_of(c, "4")["blocks"].pop(8), "Diagrams where the question asks", "Q.4 asks for a diagram",
     "attention"),
    (lambda c: (_question_of(c, "3").update(ans=["v = −37.5 cm for this mirror"]),
                _question_of(c, "3")["blocks"].append({"type": "text", "text": "So v = −37.5 cm for this mirror."})),
     "Ans not repeated in the explanation", "Q.3", "advice"),
    (lambda c: _question_of(c, "1")["blocks"].append({"type": "text", "text": "word " * 60}), "Length by marks",
     "Q.1 (", "advice"),
    (lambda c: c.update(doubts=[{"number": "2", "doubt": "The question looks misprinted."}]), "Question doubt",
     "Q.2: The question looks misprinted.", "attention"),
])
def test_local_checks_name_each_problem(written, change, check, words, result):
    broken = copying.deepcopy(written)
    change(broken)
    found = _results(checks.local(_paper(), None, broken))[check]
    assert found["result"] == result and words in found["detail"], found


def test_local_checks_against_the_key(written):
    key = {"kind": "solutions", "code": "", "answers": {
        "1": {"answer": "(c) Decomposition reaction", "points": [], "or_answer": "", "or_points": [], "figures": []},
        "3": {"answer": "v = −30 cm", "points": [], "or_answer": "", "or_points": [], "figures": []}}}
    copy = copying.deepcopy(written)
    copy["doubts"] = [{"number": "1", "doubt": "PW AI thinks (b) is right."}]
    found = _results(checks.local(_paper(), key, copy))
    agreement = found["Agrees with the answer key"]
    assert agreement["result"] == "attention"
    assert "the key gives (c), the copy prints (b)" in agreement["detail"] and "key's −30" in agreement["detail"]
    assert "printed as in the key" in found["Answer key doubt"]["detail"]
    key["answers"]["1"]["answer"], key["answers"]["3"]["answer"] = "(b)", "v = −37.5 cm"
    assert _results(checks.local(_paper(), key, written))["Agrees with the answer key"]["result"] == "ok"


def test_a_choose_question_must_answer_every_part(written):
    paper = _paper()
    paper["questions"][3].update(choose="Attempt any four of (a) to (e)",
                                 parts=[{"label": f"({x})", "text": "", "marks": 1} for x in "abcde"])
    found = _results(checks.local(paper, None, written))["Every part answered"]
    assert found["result"] == "attention"
    assert "every part must be answered" in found["detail"] and "(e)" in found["detail"]


def test_a_part_labelled_with_its_questions_number_is_found_under_its_letter(written):
    """Run 37 (15 Dec 2026): "Q.10 (a) & 10 (b): no answer found for part (10a), (10b)", though the copy
    printed "Solution to 10 (a)" and "Solution to 10 (b)"."""
    paper = _paper()
    paper["questions"][3].update(parts=[{"label": "4 (a)", "text": "", "marks": 1},
                                        {"label": "4(b)", "text": "", "marks": 1}])
    assert _results(checks.local(paper, None, written))["Every part answered"]["result"] == "ok"
    paper["questions"][3]["parts"].append({"label": "4 (f)", "text": "", "marks": 1})
    found = _results(checks.local(paper, None, written))["Every part answered"]
    assert found["result"] == "attention" and "part (f)" in found["detail"]
    # Run 46 (a Hindi paper): a part of a part, "(क)(a)", is answered under "(क)" and "(a)" printed apart.
    assert checks._label_answered("(क)(a)", {"क", "a", "b"}) and checks._label_answered("(a)", {"a"})
    assert not checks._label_answered("(ख)(a)", {"क", "a", "b"}) and not checks._label_answered("(c)", {"a"})
    # Row 54: parts I to VIII answered on lines that open with "I.", "II." … (no brackets)
    lines = {"ans": [], "blocks": [{"type": "bullet", "text": f"{label}. The answer to part {label}."}
                                   for label in ("I", "II", "III", "IV")]}
    assert checks._labels_found(lines) >= {"i", "ii", "iii", "iv"}
    assert "v" not in checks._labels_found(lines)


def test_parts_answered_as_a_i_numbered_lines_and_a_first_inner_part_under_its_outer_label_are_found():
    """15 Dec 2026, all answered in the copies: row 54 "(A) I. Correct Option: …", row 53 "1. On his return …"
    for parts (1) to (10), row 13 "6.(क)" then the first advert with no "(a)", then "(क) (b)"."""
    pairs = {"ans": ["(A) I. Correct Option: (C) conflicted.", "(B) IV. Explanation: Oop guesses they are hats."],
             "blocks": []}
    assert {"ai", "biv"} <= checks._labels_found(pairs)
    numbered = {"ans": [f"{n}. A sentence rewritten." for n in range(1, 11)], "blocks": []}
    assert {str(n) for n in range(1, 11)} <= checks._labels_found(numbered)
    assert checks._label_answered("(क)(a)", {"क", "b"}) and not checks._label_answered("(क)(b)", {"क"})
    assert not checks._label_answered("(ख)(a)", {"क", "b"})


def test_a_choice_the_solutions_file_answers_is_enough_but_pw_ai_must_answer_every_part(written):
    """Row 20 (15 Dec 2026): "write on any one topic" - the solutions file answers one topic, and the copy
    cannot give the others without words the file never printed."""
    paper = _paper()
    paper["questions"][3].update(choose="Attempt any four of (a) to (e)",
                                 parts=[{"label": f"({x})", "text": "", "marks": 1} for x in "abcde"])
    solved = {"answers": {"4": {"answer": "From the file."}}}
    assert _results(checks.local(paper, solved, written))["Every part answered"]["result"] == "ok"
    assert _results(checks.local(paper, None, written))["Every part answered"]["result"] == "attention"


def test_an_internal_choice_the_solutions_answer_once_is_printed_as_they_have_it():
    """Row 87 (16 Dec 2026): "explain any one of these passages" - the answers book explains the first
    passage only, so the copy has no OR line and no words of its own for it."""
    paper = {"questions": [{"number": "9", "kind": "long", "or": {"text": "The other passage."}}]}
    copied = {"9": {"number": "9", "ans": ["The explanation of the first passage."]}}
    one = {"9": {"number": "9", "answer": "The explanation of the first passage.", "points": []}}
    assert checks._choices(paper, copied, one)[0]["result"] == "ok"
    both = {"9": {**one["9"], "or_answer": "The explanation of the other passage."}}
    assert checks._choices(paper, copied, both)[0]["result"] == "attention"         # the file has the OR too
    assert checks._choices(paper, copied)[0]["result"] == "attention"               # no solutions file


def test_two_parts_printed_as_the_questions_two_choices_are_both_answered():
    """Row 54 (15 Dec 2026): Q.10's parts I and II are its two choices, printed "Main: …" and "OR: …"."""
    paper = {"questions": [{"number": "10", "kind": "long", "parts": [{"label": "I"}, {"label": "II"}]}]}
    as_choices = {"10": {"number": "10", "ans": ["Main: Both poems explore creatures.", "OR: Both works reflect."]}}
    assert checks._parts(paper, as_choices) == [{"check": "Every part answered", "result": "ok",
                                                 "detail": "Every part of the 1 questions with parts is answered."}]
    one_line = {"10": {"number": "10", "ans": ["Both poems explore creatures."]}}
    assert checks._parts(paper, one_line)[0]["result"] == "attention"


def test_a_diagram_the_file_itself_never_draws_is_no_diagram_the_copy_lost(written):
    """Row 41 (15 Dec 2026): Q.5(iv) asks for a histogram that the solutions file only describes."""
    paper = _paper()
    asked = next(q for q in paper["questions"] if q.get("asks_diagram"))
    copied = checks._by_number(written)
    entry = copied[answer.number_key(asked["number"])]
    entry["blocks"] = [b for b in entry.get("blocks") or [] if b.get("type") != "figure"]
    assert _results(checks._diagrams(paper, copied))["Diagrams where the question asks"]["result"] == "attention"
    asked["file_draws"] = False
    assert checks._diagrams(paper, copied) == []


# --------------------------------------------------------------------------- chem.balance
@pytest.mark.parametrize("equation", [
    "2H_2 + O_2 → 2H_2O",
    "Zn(s) + CuSO_4(aq) → ZnSO_4(aq) + Cu(s)",
    "Na₂CO₃ + 2HCl → 2NaCl + H₂O + CO₂↑",
    "2Cu(s) [Reddish-brown] + O_2(g) —(Heat)→ 2CuO(s) [Black]",
    "N_2 + 3H_2 ⇌ 2NH_3",
    "Cu → Cu^{2+} + 2e^-",
    "MnO_4^- + 8H^+ + 5e^- → Mn^{2+} + 4H_2O",
    "SO_4^{2-} + Ba^{2+} → BaSO_4↓",
    "H^+(aq) + OH^-(aq) → H_2O(l)",
    "CuSO_4·5H_2O —(Heat)→ CuSO_4 + 5H_2O",
    "CaSO_4·½H_2O + 1½H_2O → CaSO_4·2H_2O",
    "Al_2(SO_4)_3 + 6NaOH → 2Al(OH)_3 + 3Na_2SO_4",
    "K_4[Fe(CN)_6] → 4K^+ + [Fe(CN)_6]^{4-}",
    "CH_3CH_2OH + 2[O] —(Alkaline KMnO_4, Heat)→ CH_3COOH + H_2O",
    "CH_4 + 2O_2 → CO_2 + 2H_2O + Heat energy",
    "[[MATH_BLOCK: 2H_2 + O_2 \\rightarrow 2H_2O]]",
])
def test_balanced_equations(equation):
    assert chem.balance(equation) == (True, "Atoms and charges match on both sides.")


@pytest.mark.parametrize("equation, words", [
    ("H_2 + O_2 → H_2O", "2 O on the left, 1 on the right"),
    ("Pb(NO_3)_2 —(Heat)→ PbO + NO_2 + O_2", "2 N on the left, 1 on the right"),
    ("Fe^{3+} → Fe^{2+}", "total charge 3+ on the left, 2+ on the right"),
    ("CuSO_4·5H_2O → CuSO_4 + H_2O", "10 H on the left, 2 on the right"),
    ("Cu → Cu^{2+} + e^-", "total charge 0 on the left, 1+ on the right"),
])
def test_unbalanced_equations_say_what_differs(equation, words):
    ok, detail = chem.balance(equation)
    assert ok is False and words in detail


@pytest.mark.parametrize("equation", [
    "Zinc + Copper sulphate → Zinc sulphate + Copper", "x + y → z", "H_2O", "^{235}U + n → X",
    "A → B → C", "SO42- + Ba2+ → BaSO4", "[[MATH_BLOCK: \\frac{1}{2}]]", "",
])
def test_what_cannot_be_judged_is_left_alone(equation):
    assert chem.balance(equation) == (None, "")


