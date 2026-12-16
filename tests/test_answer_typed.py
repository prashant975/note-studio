"""A typed solved file read from the file itself (answers/typed.py, 14 Dec 2026): what PW AI's reading
leaves out - the OR part, a fraction, a framed diagram - is put back in the file's own words with no
AI call. Run 32 took over twenty minutes asking PW AI for these again; the file had them all."""
from __future__ import annotations

from note_studio.answers import exact, sources, typed


def solved_pdf() -> bytes:
    """Two questions set as the team's solution files are: a label, EXPLANATION, dotted lines, a
    framed diagram, an OR badge with a printed fraction after it, and an ANSWER box."""
    import pymupdf

    with pymupdf.open() as document:
        page = document.new_page()
        y = 60.0

        def line(text, x=72.0, size=10.5, dot=False):
            nonlocal y
            if dot:
                page.draw_rect(pymupdf.Rect(x - 9, y - 5, x - 6, y - 2), color=None, fill=(0, 0, 0))
            page.insert_text((x, y), text, fontsize=size)
            y += 15

        line("Question 1 (Main & OR)", size=13)
        line("[3 Marks]")
        line("EXPLANATION")
        line("Main Question - Water:", dot=True)
        page.insert_text((72, y), "Formula: H", fontsize=10.5)                 # H2O with a printed subscript
        page.insert_text((72 + pymupdf.get_text_length("Formula: H", fontsize=10.5), y + 2.9), "2", fontsize=8.5)
        page.insert_text((72 + pymupdf.get_text_length("Formula: H", fontsize=10.5) + 5, y), "O is water.", fontsize=10.5)
        page.draw_rect(pymupdf.Rect(63, y - 5, 66, y - 2), color=None, fill=(0, 0, 0))
        y += 15
        line("(b) Labelled Diagram of a Cell:", dot=True)
        frame = pymupdf.Rect(60, y, 520, y + 80)
        page.draw_rect(frame, color=(0.8, 0.8, 0.8), width=0.75)
        page.draw_line((200, y + 20), (300, y + 60), color=(0, 0, 0))
        page.draw_circle((250, y + 40), 15, color=(1, 0, 0))
        page.insert_text((310, y + 44), "Nucleus", fontsize=7)
        y += 100
        line("OR PART", size=8.5)
        y -= 15
        line("Given u = 25 cm:", x=120)
        page.insert_text((72, y + 8), "Speed (v): v =", fontsize=10.5)        # a printed fraction: d over t
        start = 72 + pymupdf.get_text_length("Speed (v): v = ", fontsize=10.5)
        page.insert_text((start + 2, y + 1.5), "d", fontsize=9.5)
        page.draw_rect(pymupdf.Rect(start, y + 4.6, start + 10, y + 5.3), color=None, fill=(0, 0, 0))
        page.insert_text((start + 2, y + 14.2), "t", fontsize=9.5)
        page.insert_text((start + 14, y + 8), "metres per second.", fontsize=10.5)
        page.draw_rect(pymupdf.Rect(63, y + 3, 66, y + 6), color=None, fill=(0, 0, 0))
        y += 32
        line("ANSWER")
        line("Main: Water is a compound.", dot=True)
        line("OR: The speed is found by division.", dot=True)
        y += 10
        line("Question 2", size=13)
        line("[1 Mark]")
        line("EXPLANATION")
        line("Discovery: Found by Faraday in 1831.", dot=True)
        line("It is called induction because a current is induced", dot=True)
        y -= 2
        line("in the coil whenever the field changes.")
        line("ANSWER")
        line("Electromagnetic Induction", dot=True)
        for extra in range(6):
            line(f"Note line {extra} of the last answer.", dot=True)
        return document.tobytes()


def test_a_typed_file_gives_its_own_lines_or_part_fraction_and_diagram():
    source = sources.load("paper", "solved.pdf", solved_pdf())
    layout = typed.read(source)
    found = typed.questions(layout)
    first = found["1"]
    assert first["has_or"] and first["main"][:2] == ["• Main Question - Water:", "• Formula: H_2O is water."]
    assert first["or"] == ["Given u = 25 cm:", "• Speed (v): v = [[MATH_INLINE: \\frac{d}{t}]] metres per second."]
    assert first["answer"] == ["• Main: Water is a compound."]
    assert first["or_answer"] == ["• OR: The speed is found by division."]
    assert len(first["figures"]) == 1 and first["labels"] == ["Nucleus"]     # a frame's words are its labels
    assert first["figure_after"] == ["(b) Labelled Diagram of a Cell:"]
    x0, y0, x1, y1 = first["figures"][0]["box"]                              # cut closely round the drawing
    assert 300 < x0 < 340 and 560 < x1 < 600 and y0 < y1
    second = found["2"]                                                      # a wrapped line stays one line
    assert second["main"][1] == "• It is called induction because a current is induced in the coil whenever the field changes."
    assert not second["has_or"] and second["answer"][0] == "• Electromagnetic Induction"


def test_what_the_reading_left_out_is_put_back_from_the_file():
    source = sources.load("paper", "solved.pdf", solved_pdf())
    key = {"kind": "solutions", "file": "paper", "code": "", "answers": {
        # PW AI's reading: no OR part, no diagram, the diagram's label as a line of text
        "1": {"answer": "Main: Water is a compound.", "or_answer": "", "or_points": [], "figures": [],
              "points": ["• Main Question - Water:\n• Formula: H_2O is water.\n• (b) Labelled Diagram of a Cell:\nNucleus"]},
        # only half of the explanation was read
        "2": {"answer": "Electromagnetic Induction", "points": ["Discovery: Found by Faraday in 1831."],
              "or_answer": "", "or_points": [], "figures": []}}}
    found = {"questions": [{"number": "1", "section": "A"}, {"number": "2", "section": "A"}]}
    _paper, completed, done = typed.complete(found, key, source)
    assert done == {"questions": [], "answers": [], "or_parts": ["1"], "lines": ["2"], "figures": ["1"],
                    "labels": ["1"], "unread": {}}
    first = completed["answers"]["1"]
    assert first["or_answer"] == "OR: The speed is found by division."
    assert first["or_points"][1].startswith("• Speed (v): v = [[MATH_INLINE: \\frac{d}{t}]]")
    assert "Nucleus" not in first["points"][0] and first["figures"][0]["page"] == 1
    assert len(completed["answers"]["2"]["points"]) >= 2                     # the file's own lines of the part

    made = exact.formatted({"number": "1"}, first, "english", first["figures"], first["or_figures"])
    assert made["ans"] == ["Main: Water is a compound.", "OR: The speed is found by division."]
    kinds = [block["type"] for block in made["blocks"]]
    assert kinds == ["subhead", "bullet", "subhead", "figure", "or", "subhead", "bullet"]
    assert key["answers"]["1"]["or_points"] == []                            # the reading itself is not changed


def test_a_question_the_reading_missed_is_taken_whole_from_the_file():
    # Run 31 (14 Dec 2026): a 30-question solved file was read as one question.
    source = sources.load("paper", "solved.pdf", solved_pdf())
    found = {"questions": [{"number": "2", "section": "A", "marks": 1, "kind": "very_short", "text": ""}]}
    key = {"kind": "solutions", "file": "paper", "code": "", "answers": {
        "2": {"answer": "Electromagnetic Induction", "or_answer": "", "or_points": [], "figures": [],
              "points": ["Discovery: Found by Faraday in 1831.", "It is called induction because a current is "
                         "induced in the coil whenever the field changes."]}}}
    paper_found, completed, done = typed.complete(found, key, source)
    assert done["questions"] == ["1"] and [q["number"] for q in paper_found["questions"]] == ["1", "2"]
    first = paper_found["questions"][0]
    assert first["marks"] == 3 and first["section"] == "A" and first["text"] == "" and first["page"] == 1
    assert list(completed["answers"]) == ["1", "2"]                          # in the file's order
    answer = completed["answers"]["1"]
    assert answer["answer"] == "Main: Water is a compound." and answer["or_answer"].startswith("OR: The speed")
    assert answer["points"][0] == "• Main Question - Water:" and len(answer["figures"]) == 1
    assert [q["number"] for q in found["questions"]] == ["2"]               # the reading itself is not changed


def test_a_thin_reading_without_answers_is_filled_from_the_file_and_a_question_paper_is_left_alone():
    # 14 Dec 2026: the same file read a second time came back with Q.1 empty and no board or code.
    source = sources.load("paper", "2020 CBSE Class 10 Science (31_1_1) - Answers.pdf", solved_pdf())
    found = {"board": "", "class": "", "code": "", "year": "", "subject": "Science", "has_answers": False,
             "questions": [{"number": "1", "section": "A", "marks": 3, "kind": "short", "text": ""},
                           {"number": "2", "section": "A", "marks": 1, "kind": "very_short", "text": ""}]}
    paper_found, key, done = typed.complete(found, None, source)
    assert done["answers"] == ["1", "2"] and key["kind"] == "solutions" and key["file"] == "paper"
    assert (paper_found["board"], paper_found["class"], paper_found["code"], paper_found["year"]) == \
        ("CBSE", "10", "31/1/1", "2020")
    assert paper_found["has_answers"] and key["answers"]["2"]["answer"].startswith("Electromagnetic Induction")
    assert exact.applies(key, "1")["or_points"]                              # ready to be formatted with no AI

    import pymupdf

    with pymupdf.open() as document:                                         # an unsolved paper: questions only
        page = document.new_page()
        for n in range(1, 13):
            page.insert_text((72, 40 + n * 50), f"Question {n}", fontsize=11)
            page.insert_text((72, 55 + n * 50), f"Explain why the sky looks blue, part {n}.", fontsize=11)
        unsolved = sources.load("paper", "paper.pdf", document.tobytes())
    question_paper = {"questions": [{"number": "1", "section": "A"}]}
    assert typed.complete(question_paper, None, unsolved)[:2] == (question_paper, None)


def test_a_section_heading_at_the_top_of_the_next_page_is_not_put_in_the_answer_before_it():
    # The team, 15 Dec 2026: Q.14's answer ended with "SECTION — B (SOLUTION KEY) Code No. 31/1/1", the
    # heading the file prints at the top of the next page (and Q.24's with Section C's).
    import pymupdf

    with pymupdf.open() as document:
        page = document.new_page()
        y = 60.0

        def line(text, x=72.0, size=10.5, dot=False):
            nonlocal y
            if dot:
                page.draw_rect(pymupdf.Rect(x - 9, y - 5, x - 6, y - 2), color=None, fill=(0, 0, 0))
            page.insert_text((x, y), text, fontsize=size)
            y += 15

        page.insert_text((51, y), "SECTION - A (SOLUTION KEY)", fontsize=12)
        page.insert_text((474, y), "Code No. 31/1/1", fontsize=9.5)
        y += 18
        line("Question 14", size=13)
        line("[1 Mark]")
        line("EXPLANATION")
        for number in range(8):
            line(f"Reason {number}: fission of one nucleus releases energy.", dot=True)
        line("ANSWER")
        line("(a) Both A and R are true and R is correct explanation of the Assertion.", dot=True)
        page = document.new_page()
        y = 60.0
        page.insert_text((51, y), "SECTION - B (SOLUTION KEY)", fontsize=12)
        page.insert_text((474, y), "Code No. 31/1/1", fontsize=9.5)
        y += 18
        line("Question 15", size=13)
        line("[3 Marks]")
        line("EXPLANATION")
        for number in range(8):
            line(f"Step {number}: the salt is dissolved in water.", dot=True)
        line("ANSWER")
        line("Washing soda is made from sodium chloride.", dot=True)
        data = document.tobytes()
    source = sources.load("paper", "solved.pdf", data)
    layout = typed.read(source)
    read = [row["text"] for row in layout["lines"]]                          # the file's lines do have them
    assert "SECTION - B (SOLUTION KEY)" in read and read.count("Code No. 31/1/1") == 2
    found = typed.questions(layout)
    assert found["14"]["answer"] == ["• (a) Both A and R are true and R is correct explanation of the Assertion."]
    assert len(found["14"]["main"]) == 8 and len(found["15"]["main"]) == 8
    assert found["15"]["answer"] == ["• Washing soda is made from sodium chloride."]
    paper_found = {"questions": [{"number": "14", "section": "A", "marks": 1, "kind": "mcq", "text": ""},
                                 {"number": "15", "section": "B", "marks": 3, "kind": "short", "text": ""}]}
    _paper, key, _done = typed.complete(paper_found, None, source)
    assert all("SECTION" not in line and "Code No" not in line
               for answer in key["answers"].values()
               for line in [answer["answer"], answer["or_answer"], *answer["points"], *answer["or_points"]])


def layouts_pdf() -> bytes:
    """Three pages in the other layouts of the team's solution files (15 Dec 2026): a section banner, a
    footer with the paper's code and a page number on every page, a question in labelled parts
    ("Question 1 (a)", "Question 1 (b)"), a choice given as "Question 2 (A)" and "Question 2 (B) OR",
    and a matrix whose rows the page sets apart from the line."""
    import pymupdf

    with pymupdf.open() as document:
        y = 0.0
        page = None

        def new_page(number):
            nonlocal page, y
            page = document.new_page()
            y = 84.0
            page.insert_text((51, 806), "CBSE Class 10 Mathematics - Q.P. Code 30/1/1 - Complete Explanations & Answers",
                             fontsize=8)
            page.insert_text((497, 806), f"Page {number} of 3", fontsize=8)

        def line(text, x=74.0, size=10.5, dot=False):
            nonlocal y
            if dot:
                page.draw_rect(pymupdf.Rect(x - 9, y - 5, x - 6, y - 2), color=None, fill=(0, 0, 0))
            page.insert_text((x, y), text, fontsize=size)
            y += 15

        new_page(1)
        page.insert_text((51, 62), "SECTION A - COMPLETE EXPLANATIONS &", fontsize=12)
        page.insert_text((364, 62), "Q.P. Code 30/1/1 - Questions 1 to 3", fontsize=9.5)
        page.insert_text((51, 76), "ANSWERS", fontsize=12)
        y = 100.0
        line("Question 1 (a)", x=60, size=13)
        line("[2 Marks]", x=504)
        line("EXPLANATION", x=60)
        line("Cross-multiplying the two ratios gives the value of x.", dot=True)
        line("ANSWER", x=70)
        line("x = 4", x=82, dot=True)
        line("Question 1 (b)", x=60, size=13)
        line("EXPLANATION", x=60)
        line("Adding the two equations removes x and leaves y alone.", dot=True)
        line("ANSWER", x=70)
        line("y = 5", x=82, dot=True)
        new_page(2)
        line("Question 2 (A)", x=60, size=13)
        line("EXPLANATION", x=60)
        line("Basic proportionality theorem: the parallel line divides both sides alike.", dot=True)
        line("ANSWER", x=70)
        line("The side is 12 cm long.", x=82, dot=True)
        line("Question 2 (B) OR", x=60, size=13)
        line("EXPLANATION", x=60)
        line("Similar triangles: the corresponding sides are in proportion.", dot=True)
        line("The missing side follows from the ratio of the other two.", dot=True)
        line("ANSWER", x=70)
        line("The side is 15 cm long.", x=82, dot=True)
        new_page(3)
        line("Question 3", x=60, size=13)
        line("EXPLANATION", x=60)
        line("Computing the square of the given matrix:", dot=True)
        line("x 3 x 3", x=150)                                                  # a matrix: its rows set apart
        line("y 3 y 3", x=150)
        line("Comparing the entries of both sides gives two equations.", dot=True)
        line("Solving them gives the values of both unknowns together.", dot=True)
        line("ANSWER", x=70)
        line("x = -3 and y = -2", x=82, dot=True)
        return document.tobytes()


def test_a_footer_a_banner_labelled_parts_and_an_or_label_are_read_as_the_page_means_them():
    source = sources.load("paper", "maths.pdf", layouts_pdf())
    layout = typed.read(source)
    assert "Page 2 of 3" in layout["running"] and any("Q.P. Code 30/1/1 - Complete" in t for t in layout["running"])
    found = typed.questions(layout)
    assert list(found) == ["1", "2", "3"]
    every = [line for q in found.values() for part in ("main", "or", "answer", "or_answer") for line in q[part]]
    assert not any("Q.P. Code" in line or "Page " in line or "SECTION" in line or line == "ANSWERS" for line in every)
    first = found["1"]                                   # one question in two labelled parts
    assert first["main"] == ["(a)", "• Cross-multiplying the two ratios gives the value of x.",
                             "(b)", "• Adding the two equations removes x and leaves y alone."]
    assert first["answer"] == ["• (a) x = 4", "• (b) y = 5"] and not first["has_or"]
    second = found["2"]                                  # "(B) OR" is the choice, with its own answer
    assert second["has_or"] and second["or_page"] == 2 and len(second["main"]) == 1 and len(second["or"]) == 2
    assert second["answer"] == ["• The side is 12 cm long."] and second["or_answer"] == ["• The side is 15 cm long."]
    assert found["3"]["rough"] == {"main": True, "or": False, "answer": False}
    assert not any(first["rough"].values()) and not any(second["rough"].values())


def test_the_file_fills_only_what_it_can_set_and_sends_the_rest_back_to_pw_ai():
    source = sources.load("paper", "maths.pdf", layouts_pdf())
    footer = "CBSE Class 10 Mathematics - Q.P. Code 30/1/1 - Complete Explanations & Answers"
    paper_found = {"questions": [{"number": n, "section": "A", "marks": 2, "kind": "short", "text": ""}
                                 for n in ("1", "2", "3")]}
    key = {"kind": "solutions", "file": "paper", "code": "", "answers": {
        "1": {"answer": "(a) x = 4\n(b) y = 5", "or_answer": "", "or_points": [], "figures": [],
              "points": ["(a) Cross-multiplying the two ratios gives the value of x.", "Page 1 of 3", footer,
                         "(b) Adding the two equations removes x and leaves y alone."]},
        # the reading has no OR part
        "2": {"answer": "The side is 12 cm long.", "or_answer": "", "or_points": [], "figures": [],
              "points": ["Basic proportionality theorem: the parallel line divides both sides alike."]},
        # the reading has only the first line of a solution with a matrix
        "3": {"answer": "x = -3 and y = -2", "or_answer": "", "or_points": [], "figures": [],
              "points": ["Computing the square of the given matrix:"]}}}
    _paper, completed, done = typed.complete(paper_found, key, source)
    answers = completed["answers"]
    assert answers["1"]["points"] == ["(a) Cross-multiplying the two ratios gives the value of x.",
                                      "(b) Adding the two equations removes x and leaves y alone."]   # no footer
    assert done["or_parts"] == ["2"] and answers["2"]["or_answer"] == "The side is 15 cm long."
    assert answers["2"]["or_points"] == ["• Similar triangles: the corresponding sides are in proportion.",
                                         "• The missing side follows from the ratio of the other two."]
    # a matrix is not set from the file's lines: the reading stays, and its page goes back to PW AI
    assert answers["3"]["points"] == ["Computing the square of the given matrix:"]
    assert done["unread"] == {"3": 3} and done["lines"] == [] and done["questions"] == []


def test_a_reading_numbered_by_part_has_the_question_and_keeps_no_words_the_file_does_not_print():
    # Row 4 of the team's sheet, 15 Dec 2026: an 11-question ICSE paper read as "1 (a)", "1 (b)" …; the
    # file's "Question 1" was taken to be missing, printed a second time, and 11 pages were read again.
    from note_studio.answers import coverage

    source = sources.load("paper", "maths.pdf", layouts_pdf())
    paper_found = {"questions": [
        {"number": "1 (a)", "section": "A", "marks": 2, "kind": "short",
         "text": "Solve the pair of linear equations by elimination and verify graphically."},
        {"number": "1 (b)", "section": "A", "marks": 2, "kind": "short", "text": "",
         "parts": [{"label": "(b)", "marks": 2, "text": "Determine the unknown quantity using substitution carefully."}]},
        {"number": "2", "section": "A", "marks": 2, "kind": "short", "text": ""},
        {"number": "3", "section": "A", "marks": 2, "kind": "short", "text": ""}]}
    key = {"kind": "solutions", "file": "paper", "code": "", "answers": {
        "1 (a)": {"answer": "x = 4", "points": ["Cross-multiplying the two ratios gives the value of x."]},
        "1 (b)": {"answer": "y = 5", "points": ["Adding the two equations removes x and leaves y alone."]},
        "2": {"answer": "The side is 12 cm long.", "or_answer": "The side is 15 cm long.",
              "points": ["Basic proportionality theorem: the parallel line divides both sides alike."],
              "or_points": ["Similar triangles: the corresponding sides are in proportion.",
                            "The missing side follows from the ratio of the other two."]},
        "3": {"answer": "x = -3 and y = -2", "points": [
            "Computing the square of the given matrix:", "Comparing the entries of both sides gives two equations.",
            "Solving them gives the values of both unknowns together."]}}}
    paper_done, completed, done = typed.complete(paper_found, key, source)
    assert [q["number"] for q in paper_done["questions"]] == ["1 (a)", "1 (b)", "2", "3"]      # question 1 is not added
    assert done["questions"] == [] and done["unread"] == {} and list(completed["answers"]) == ["1 (a)", "1 (b)", "2", "3"]
    assert paper_done["questions"][0]["text"] == "" and paper_done["questions"][1]["parts"][0]["text"] == ""
    assert coverage.missing_numbers(source, paper_done) == {}
    assert coverage.base_number("10 (a) & 10 (b)") == "10" and coverage.base_number("Q5b") == "5"
    # a part of question 1 the reading does not hold: its page is read again
    del key["answers"]["1 (b)"]
    _paper, _key, done = typed.complete(paper_found, key, source)
    assert done["unread"] == {"1 (a)": 1, "1 (b)": 1}


def test_a_scan_and_a_word_file_are_left_as_pw_ai_read_them():
    import pymupdf

    with pymupdf.open() as document:
        document.new_page()
        scan = document.tobytes()
    source = sources.load("paper", "scan.pdf", scan)
    assert typed.read(source) is None
    key = {"kind": "solutions", "answers": {"1": {"answer": "A", "points": ["B"]}}}
    nothing = {"questions": [], "answers": [], "or_parts": [], "lines": [], "figures": [], "labels": [], "unread": {}}
    assert typed.complete({"questions": []}, key, source) == ({"questions": []}, key, nothing)
    assert typed.complete({}, None, source)[1] is None


def test_a_typed_solved_file_is_made_with_one_reading_and_no_other_writing_by_pw_ai(tmp_path, monkeypatch):
    """The engine end to end: PW AI's reading is thin (no answer for Q.1, no OR part, no diagram), and
    the copy is still whole, with nothing asked again."""
    from note_studio.engines import answers as answers_engine

    asked = []

    class Session:
        cost, calls = 0.0, []

        def json(self, kind, models, system, parts, schema, *, max_tokens=65000):
            asked.append(kind)
            if kind == "question paper":
                return {"subject": "Science", "language": "english", "has_answers": True,
                        "sections": [{"id": "A", "title": "SECTION — A"}],
                        "questions": [{"number": "1", "section": "A", "marks": 3, "kind": "short", "text": ""},
                                      {"number": "2", "section": "A", "marks": 1, "kind": "very_short", "text": ""}],
                        "answers": [{"number": "2", "answer": "Electromagnetic Induction",
                                     "points": ["Discovery: Found by Faraday in 1831."]}]}
            if kind == "coverage check":                   # only a file of very few words is looked at by PW AI
                return {"reviewed_pages": [1], "unreadable_pages": [], "issues": []}
            raise AssertionError(f"PW AI was asked for {kind}")

    session = Session()

    def get(paid):
        paid.session = session
        return session
    monkeypatch.setattr(answers_engine._Paid, "get", get)
    said = []
    settings = answers_engine.Settings(models={"paper": ["m"], "notes": ["m"], "qc": ["m"], "figures": ["m"]})
    result = answers_engine.make(("2020 CBSE Class 10 Science (31_1_1) - Answers.pdf", solved_pdf()), None, tmp_path,
                                 settings, token_provider=lambda: (lambda: "token"),
                                 step=lambda text, pct=None: said.append(text))
    assert result.state == "complete", result.message
    assert set(asked) <= {"question paper", "coverage check"} and asked.count("question paper") == 1
    assert any(line.startswith("Taken from the file itself (no AI needed): the answers of 1 question") for line in said)
    assert "Formatting the file's own solutions for 2 questions" in " ".join(said)
    [docx] = [o for o in result.outputs if o["kind"] == "docx"]
    assert docx["label"] == "CBSE_Class10_Science_31-1-1_2020_Answer_Copy.docx"      # the name from the file's own
    assert result.questions == 2 and result.figures.get("file") == 1 and not result.figures.get("ai")
    taken = [c for c in result.report["checks"] if c["check"] == "Taken from the file itself"]
    assert taken and taken[0]["result"] == "ok" and "the diagrams of 1 question" in taken[0]["detail"]


def cards_pdf(numbers=("1", "2", "3")) -> bytes:
    """The team's "Complete Explanations & Answers" layout (15 Dec 2026): every question in a bordered
    card of its own; in the card, above EXPLANATION, a bordered panel with the question's figure - line
    work, or only typed symbols; the answer in a tinted box."""
    import pymupdf

    with pymupdf.open() as document:
        page = document.new_page()

        def card(top, number, panel=None):
            y = top + 24
            page.insert_text((62, y), f"Question {number}", fontsize=13)
            page.insert_text((500, y), "[2 Marks]", fontsize=9)
            if panel:
                box = pymupdf.Rect(60, y + 10, 535, y + 80)
                page.draw_rect(box, color=(0.8, 0.8, 0.8), width=0.75)
                panel(box)
                y += 88
            y += 20
            page.insert_text((62, y), "EXPLANATION", fontsize=9)
            page.draw_line((62, y + 5), (535, y + 5), color=(0.8, 0.8, 0.8))
            for n in range(3):
                y += 16
                page.insert_text((70, y), f"Step {n + 1} of question {number} is worked out on this line.", fontsize=10.5)
            y += 14
            page.draw_rect(pymupdf.Rect(60, y, 535, y + 40), color=None, fill=(0.93, 0.97, 0.93))
            page.insert_text((70, y + 14), "ANSWER", fontsize=9)
            page.insert_text((82, y + 30), f"The result of question {number}.", fontsize=10.5)
            page.draw_line((62, y + 46), (535, y + 46), color=(0.8, 0.8, 0.8))
            page.draw_rect(pymupdf.Rect(51, top, 544, y + 54), color=(0.75, 0.75, 0.75), width=1)
            return y + 66

        def triangle(box):
            page.draw_line((box.x0 + 180, box.y0 + 12), (box.x0 + 180, box.y0 + 58), color=(0, 0, 1))
            page.draw_line((box.x0 + 180, box.y0 + 12), (box.x0 + 260, box.y0 + 36), color=(0, 0, 1))
            page.draw_line((box.x0 + 180, box.y0 + 58), (box.x0 + 260, box.y0 + 36), color=(0, 0, 1))
            page.insert_text((box.x0 + 264, box.y0 + 39), "C(3, 4)", fontsize=7)

        def symbols(box):
            page.insert_text((box.x0 + 190, box.y0 + 40), "H : O : H", fontsize=11)

        after = card(40, numbers[0])
        after = card(after, numbers[1], triangle)
        card(after, numbers[2], symbols)
        return document.tobytes()


def test_a_questions_card_is_not_a_diagram_and_the_panel_inside_it_is():
    # Run 61: "Question 32"'s whole card was printed as a figure of Q.31, and Q.32's label was not seen.
    source = sources.load("paper", "cards.pdf", cards_pdf())
    layout = typed.read(source)
    assert sum(1 for frame in layout["frames"] if frame.get("card")) == 3
    found = typed.questions(layout)
    assert list(found) == ["1", "2", "3"]
    for number, entry in found.items():
        assert entry["main"] == [f"Step {n} of question {number} is worked out on this line." for n in (1, 2, 3)]
        assert entry["answer"] == [f"The result of question {number}."] and entry["marks"] == "[2 Marks]"
    assert not found["1"]["figures"] and not found["1"]["labels"]
    second, third = found["2"], found["3"]
    assert len(second["figures"]) == 1 and second["labels"] == ["C(3, 4)"]
    assert second["figure_after"] == [exact.FIRST]                # drawn above the explanation: it opens the answer
    x0, y0, x1, y1 = second["figures"][0]["box"]                  # cut round the drawing, inside the panel
    assert 380 < x0 < 420 and 560 < x1 < 620 and (y1 - y0) < 90
    assert len(third["figures"]) == 1 and third["labels"] == ["H : O : H"]      # a panel of typed symbols only
    assert third["figure_after"] == [exact.FIRST]
    made = exact.formatted({"number": "2"}, {"answer": "The result of question 2.", "points": second["main"],
                                              "figures": [{"file": "paper", "page": 1, "box": second["figures"][0]["box"]}],
                                              "figure_after": second["figure_after"]}, "english",
                           [{"file": "paper", "page": 1, "box": second["figures"][0]["box"]}], [])
    assert [block["type"] for block in made["blocks"]][0] == "figure"


def test_a_saved_reading_loses_the_card_and_the_diagram_of_another_question():
    # Row 44, 15 Dec 2026: Try again reused a reading saved before the card was known, so Q.10 was still
    # printed with the whole card of Q.11 as its figure, and with Q.11's diagram.
    source = sources.load("paper", "cards.pdf", cards_pdf())
    found = typed.questions(typed.read(source))
    panel = {"file": "paper", "page": 1, "box": list(found["2"]["figures"][0]["box"])}
    card = {"file": "paper", "page": 1, "box": [90.0, 215.0, 910.0, 520.0]}          # the whole card of Question 2
    key = {"kind": "solutions", "file": "paper", "code": "", "answers": {
        "1": {"answer": "The result of question 1.", "points": list(found["1"]["main"]), "or_answer": "",
              "or_points": [], "figures": [card, panel], "or_figures": [], "figure_after": ["", ""]},
        "2": {"answer": "The result of question 2.", "points": list(found["2"]["main"]), "or_answer": "",
              "or_points": [], "figures": [], "or_figures": []},
        "3": {"answer": "The result of question 3.", "points": list(found["3"]["main"]), "or_answer": "",
              "or_points": [], "or_figures": [],
              "figures": [{"file": "paper", "page": 1, "box": list(found["3"]["figures"][0]["box"])}]}}}
    paper_found = {"questions": [{"number": n, "section": "A"} for n in ("1", "2", "3")]}
    _paper, completed, done = typed.complete(paper_found, key, source)
    assert completed["answers"]["1"]["figures"] == [] and completed["answers"]["1"]["figure_after"] == []
    assert completed["answers"]["2"]["figures"] == [panel] and completed["answers"]["2"]["figure_after"] == [exact.FIRST]
    assert len(completed["answers"]["3"]["figures"]) == 1                    # its own diagram stays
    assert done["figures"] == ["2"] and len(key["answers"]["1"]["figures"]) == 2   # the reading itself is not changed


def test_a_reading_that_names_each_part_a_question_gets_the_diagram_drawn_in_that_part():
    """Rows 6, 30, 31 and 41 (15 Dec 2026): an ICSE solutions file prints "Question 3 (iii)" in a card with its
    construction drawn in a panel; the reading named the part "3(iii)", and only a question read whole was given
    the file's diagrams, so the copy had none. A part the file solves with no diagram is marked so."""
    source = sources.load("paper", "cards.pdf", cards_pdf(("3 (i)", "3 (ii)", "3 (iii)")))
    numbers = ("3(i)", "3(ii)", "3(iii)")
    paper = {"questions": [{"number": n, "text": "", "asks_diagram": True, "page": 1} for n in numbers]}
    key = {"kind": "solutions", "file": "paper", "answers": {
        n: {"answer": f"The result of question {n.replace('(', ' (')}.",
            "points": [f"Step {s} of question {n.replace('(', ' (')} is worked out on this line." for s in (1, 2, 3)]}
        for n in numbers}}
    found, completed, done = typed.complete(paper, key, source)
    answers = completed["answers"]
    assert not answers["3(i)"].get("figures")
    assert len(answers["3(ii)"]["figures"]) == 1 and answers["3(ii)"]["figure_after"] == [exact.FIRST]
    assert len(answers["3(iii)"]["figures"]) == 1 and answers["3(iii)"]["figures"][0]["page"] == 1
    assert {"3(ii)", "3(iii)"} <= set(done["figures"])
    assert {q["number"]: q.get("file_draws") for q in found["questions"]} == {"3(i)": False, "3(ii)": True,
                                                                               "3(iii)": True}


def test_a_part_label_with_words_after_it_and_another_questions_heading_decide_a_diagrams_part():
    """Row 52 (15 Dec 2026): "Question 1 (a) The Tempest — Passage (a)" names part (a); a later "Question 3 Dr.
    A.P.J. Abdul Kalam's …" is no label the reader takes, so a picture after it is no part of question 1's."""
    assert typed._lead_part("Question 1 (a) The Tempest — Passage (a): Prospero") == "(a)"
    assert typed._lead_part("Question 2.(i)") == "" and typed._lead_part("Question 4 (iv)") == "(iv)"
    assert typed._HEADING.match("Question 3 Dr. A.P.J. Abdul Kalam's three visions").group(1) == "3"
    file = {"figures": [{"page": 1, "box": [1, 2, 3, 4]}] * 2, "or_figures": [], "labels": [],
            "figure_parts": [(None, "anything"), ("", "the line printed above it.")]}
    answers = {"2(a)": {"points": ["Something else."]}, "2(b)": {"points": ["Words and the line printed above it."]}}
    done = {"figures": [], "labels": []}
    typed._part_figures(file, ["2(a)", "2(b)"], answers, done)
    assert "figures" not in answers["2(a)"] and answers["2(b)"]["figure_after"] == ["the line printed above it."]


def numbered_or_pdf() -> bytes:
    """A solutions file that numbers its answers "30. (a) …" and prints each choice as "(b) [OR] …" (row 55)."""
    import pymupdf

    with pymupdf.open() as document:
        page = document.new_page()
        y = 50
        lines = ["SECTION C (SOLUTION KEY)"]
        for n in range(1, 9):
            lines.append(f"{n}. (a) Answer & Explanation: The main answer of question {n}, word for word.")
            lines.append(f"Some more words that explain question {n} in full.")
            if n in (3, 5):
                lines += [f"(b) [OR] Answer & Explanation: The other choice of question {n},",
                          "printed over two lines of the file."]
                if n == 5:
                    lines.append("Figure for Q.5(a): the caption of the first choice's figure.")
        for line in lines:
            page.insert_text((60, y), line, fontsize=10)
            y += 18
        return document.tobytes()


def test_an_or_choice_printed_as_b_or_in_a_numbered_solutions_file_is_taken_from_the_file():
    source = sources.load("paper", "numbered.pdf", numbered_or_pdf())
    paper = {"questions": [{"number": str(n), "text": "", "page": 1} for n in range(1, 9)]}
    key = {"kind": "solutions", "file": "paper", "answers": {
        str(n): {"answer": f"The main answer of question {n}, word for word.",
                 "points": [f"(a) Answer & Explanation: The main answer of question {n}, word for word."]}
        for n in range(1, 9)}}
    _paper, completed, done = typed.complete(paper, key, source)
    third = completed["answers"]["3"]
    assert third["or_points"] == ["(b) Answer & Explanation: The other choice of question 3, printed over two lines "
                                  "of the file."]
    assert third["or_answer"] == "The other choice of question 3, printed over two lines of the file."
    assert completed["answers"]["5"]["or_points"][-1].endswith("lines of the file.")     # the caption is its figure's
    assert not completed["answers"]["4"].get("or_points") and done["or_parts"] == ["3", "5"]


def test_a_stacked_fraction_keeps_its_whole_denominator_and_its_scripts():
    """Rows 37, 46 and 47 (15 Dec 2026): a raised "2" of the line under the bar was taken for the denominator,
    and the full-size line printed outside the fraction ("\\frac{2 tan θ}{2} _{1 + tan}_θ")."""
    import pymupdf

    with pymupdf.open() as document:
        page = document.new_page()
        for n in range(25):
            page.insert_text((60, 40 + n * 14), f"Line {n} of the worked solution.", fontsize=10)
        y = 450
        page.insert_text((60, y + 8), "u =", fontsize=11)
        page.insert_text((92, y + 1), "2 tan x", fontsize=10)
        page.draw_rect(pymupdf.Rect(88, y + 4.4, 150, y + 5.0), color=None, fill=(0, 0, 0))
        page.insert_text((90, y + 16), "1 + tan", fontsize=10)
        page.insert_text((90 + pymupdf.get_text_length("1 + tan", fontsize=10), y + 12), "2", fontsize=7)
        page.insert_text((90 + pymupdf.get_text_length("1 + tan", fontsize=10) + 4, y + 16), "x", fontsize=10)
        data = document.tobytes()
    layout = typed.read(sources.load("paper", "fraction.pdf", data))
    line = next(line["text"] for line in layout["lines"] if line["text"].startswith("u ="))
    assert "\\frac{2 tan x}{1 + tan^2x}" in line.replace("^{2}", "^2"), line


def test_a_greek_letter_the_file_never_prints_in_that_part_is_taken_from_the_file():
    # row 46, 15 Dec 2026: the reading had f(2θ/3) where the file prints f(2π/3); the words were the same
    printed = ["One-One Check: period 2π, f( [[MATH_INLINE: \\frac{2π}{3}]] ) = sin 2."]
    assert typed._other_letters(printed, ["period 2π, f([[MATH_INLINE: \\frac{2\\theta}{3}]]) = sin 2."]) == {"θ"}
    assert not typed._other_letters(printed, ["period 2\\pi, f([[MATH_INLINE: \\frac{2π}{3}]]) = sin 2."])
    # a part whose text prints no Greek letter at all may draw them as pictures: the reading is kept
    assert not typed._other_letters(["Angle shown in the figure."], ["The angle θ in the figure."])
    assert not typed._other_letters(printed, ["\\pin and \\phiX are no letters"])


def test_a_fraction_the_file_prints_otherwise_in_that_part_is_taken_from_the_file():
    # row 37, 15 Dec 2026: an older reading kept "ex over x2" with "1 + (e)" as a subscript, where the file
    # prints eˣ over 1 + (eˣ)²; row 39: "OA = OB" was read into the fraction 70°/2
    printed = ["• ∫ [[MATH_INLINE: \\frac{e^x}{1 + (e^x)^2}]] dx = ∫ [[MATH_INLINE: \\frac{dt}{1 + t^2}]] = tan^{−1}(t) + C."]
    broken = ["• ∫ [[MATH_INLINE: \\frac{ex}{x2}]] _{1 + (e)} dx = ∫ [[MATH_INLINE: \\frac{dt}{2}]] _{1 + t} = tan^{−1}(t) + C."]
    assert typed._other_fractions(printed, broken)
    # the same fractions written two ways are the same
    assert not typed._other_fractions(["x = [[MATH_INLINE: \\frac{3}{√3}]] × 2 and 60° over [[MATH_INLINE: \\frac{60°}{360°}]]"],
                                      ["x = [[MATH_INLINE: \\frac{3}{\\sqrt{3}}]] \\times 2 and 60° over "
                                       "[[MATH_INLINE: \\frac{60^\\circ}{360^\\circ}]]"])
    assert not typed._other_fractions(["[[MATH_INLINE: \\frac{î + 2k̂}{√5}]] is the unit vector along it"],
                                      ["[[MATH_INLINE: \\frac{\\hat{\\imath} + 2\\hat{k}}{\\sqrt{5}}]] is the unit vector along it"])
    # a part whose words differ is another part, not a fraction read wrongly: the reading is kept
    assert not typed._other_fractions(
        ["The electric field of an infinite plane sheet of charge is [[MATH_INLINE: \\frac{σ}{2ε_0}]] everywhere "
         "outside it, directed away from the sheet for a positive charge density."],
        ["In a balanced Wheatstone bridge no current flows through the galvanometer, so [[MATH_INLINE: \\frac{P}{Q}]] "
         "equals the ratio of the remaining two resistances in the network."])


def test_an_answer_heading_on_the_answers_own_line_marks_the_question_solved_and_keeps_its_diagram():
    """Row 68 (16 Dec 2026): the "Verified Solutions" files print "ANSWER: (a) … (b) Ray diagram above" on one
    line, so no question counted as solved and the ray diagram the file frames never reached the copy."""
    import pymupdf

    with pymupdf.open() as document:
        page = document.new_page()
        y = 60.0
        for text in ("Question 38", "(b) Concave Lens Ray Diagram: a ray parallel to the axis diverges."):
            page.insert_text((72, y), text, fontsize=11)
            y += 16
        frame = pymupdf.Rect(60, y, 520, y + 90)
        page.draw_rect(frame, color=(0.8, 0.8, 0.8), width=0.75)
        page.draw_line((120, y + 45), (460, y + 45), color=(0, 0, 0))
        page.draw_line((250, y + 15), (250, y + 75), color=(0, 0, 1))
        page.insert_text((260, y + 30), "Object", fontsize=7)
        y += 110
        page.insert_text((72, y), "ANSWER: (a) At 40 cm, real; (b) Ray diagram above.", fontsize=11)
        for extra in range(24):                       # a typed file has at least typed.MIN_LINES lines
            y += 16
            page.insert_text((72, y), f"Question {39 + extra}" if extra % 2 == 0 else
                             f"ANSWER: Line {extra} of the next answer.", fontsize=11)
        pdf = document.tobytes()
    source = sources.load("paper", "verified.pdf", pdf)
    found = typed.questions(typed.read(source))["38"]
    assert found["solved"] and found["answer"] == ["(a) At 40 cm, real; (b) Ray diagram above."]
    assert len(found["figures"]) == 1 and found["labels"] == ["Object"]
    key = {"kind": "solutions", "file": "paper", "code": "", "answers": {"38": {
        "answer": "(a) At 40 cm, real; (b) Ray diagram above.", "figures": [], "or_answer": "", "or_points": [],
        "points": ["(b) Concave Lens Ray Diagram: a ray parallel to the axis diverges."]}}}
    _paper, completed, done = typed.complete({"questions": [{"number": "38", "section": "A"}]}, key, source)
    assert done["figures"] == ["38"] and completed["answers"]["38"]["figures"][0]["page"] == 1
