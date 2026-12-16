"""Every picture of a solved file is in its answer copy (answers/pictures.py, 15 Dec 2026).

The team's sheet: the map of a Geography answer, a picture-composition photograph and the figures of a
two-column Maths solutions file were in the uploads and not in the copies, because PW AI's reading did
not point at them. They are tied to their solutions from the file itself, with no AI call."""
from __future__ import annotations

from note_studio.answers import answer, exact, model, pictures, sources


def _png(shade: int = 0) -> bytes:
    import pymupdf

    pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 120, 90), False)
    pix.clear_with(200 - shade)
    return pix.tobytes("png")


def _key(**answers) -> dict:
    blank = {"answer": "", "points": [], "or_answer": "", "or_points": [], "figures": [], "or_figures": []}
    return {"kind": "solutions", "code": "", "file": "paper",
            "answers": {number: {**blank, **entry} for number, entry in answers.items()}}


def _paper(*numbers, **texts) -> dict:
    return {"language": "english", "sections": [], "questions": [
        {"number": n, "section": "", "marks": 0, "kind": "short", "text": texts.get(f"q{n}", ""), "options": [],
         "parts": []} for n in numbers]}


def _word(text: str, count: int = 1) -> sources.Source:
    shown = [sources.Picture(index=i, data=_png(), mime="image/png", page=1, width=600, height=400)
             for i in range(1, count + 1)]
    return sources.Source(role="paper", name="answers.docx", kind="docx", data=b"", pages=2, text=text,
                          pictures=shown)


# --------------------------------------------------------------------------- a Word file
def test_a_word_picture_under_a_label_goes_to_that_questions_solution_and_opens_it():
    """Run 48: "5(i)", then the photograph, then the answer. The reading had no picture for 5(i)."""
    text = ("4(ii)\nThe German army was restricted to 100,000 soldiers and conscription was abolished.\n"
            "5(i)\n[PICTURE 1]\n• Identification of Leader: The leader shown in the picture is Adolf Hitler.\n"
            "• Form of Dictatorship: The form practised by him in Germany was Nazism.\n"
            "5(ii)\nTwo similar ideologies shared by the Fascist and Nazi dictatorships were listed.\n")
    key = _key(**{"4(ii)": {"points": ["The German army was restricted to 100,000 soldiers and conscription was abolished."]},
                  "5(i)": {"points": ["Identification of Leader: The leader shown in the picture is Adolf Hitler.",
                                      "Form of Dictatorship: The form practised by him in Germany was Nazism."]},
                  "5(ii)": {"points": ["Two similar ideologies shared by the Fascist and Nazi dictatorships were listed."]}})
    made, given = pictures.keep(_paper("4(ii)", "5(i)", "5(ii)"), key, {"paper": _word(text), "key": None})
    assert given == ["5(i)"]
    assert made["answers"]["5(i)"]["figures"] == [{"file": "paper", "image": 1}]
    assert made["answers"]["5(i)"]["figure_after"] == [exact.FIRST]
    assert key["answers"]["5(i)"]["figures"] == []                      # the reading given is not changed
    assert all(not made["answers"][n]["figures"] for n in ("4(ii)", "5(ii)"))


def test_a_word_picture_in_the_middle_of_a_solution_follows_its_line_and_one_already_held_is_left():
    text = ("1\nThe map shows the places asked for.\n(j) Shaded over the Thar Desert.\n[PICTURE 1]\n"
            "(a) Nilgiris: marked at the junction of the Eastern and Western Ghats.\n"
            "2\nThe second answer explains the monsoon winds clearly.\n[PICTURE 2]\n")
    key = _key(**{"1": {"points": ["The map shows the places asked for.", "(j) Shaded over the Thar Desert.",
                                   "(a) Nilgiris: marked at the junction of the Eastern and Western Ghats."]},
                  "2": {"points": ["The second answer explains the monsoon winds clearly."],
                        "figures": [{"file": "paper", "image": 2}]}})
    made, given = pictures.keep(_paper("1", "2"), key, {"paper": _word(text, 2), "key": None})
    assert given == ["1"]
    assert made["answers"]["1"]["figures"] == [{"file": "paper", "image": 1}]
    assert made["answers"]["1"]["figure_after"] == ["(j) Shaded over the Thar Desert."]
    assert made["answers"]["2"]["figures"] == [{"file": "paper", "image": 2}]
    # Run 56: the map is drawn under the Ans lines, whose last one ends "(density < 100 persons/𝒌𝒎^𝟐)." on
    # the page and "persons/km²)." in the reading: it opens the explanation.
    key["answers"]["1"].update(answer="(a) Marked on the map.\n(j) Shaded over the Thar Desert.",
                               points=["(a) Nilgiris: marked at the junction of the Eastern and Western Ghats."])
    made, _given = pictures.keep(_paper("1", "2"), key, {"paper": _word(text, 2), "key": None})
    assert made["answers"]["1"]["figure_after"] == [exact.FIRST]
    assert pictures._ends_a_line("persons/𝒌𝒎^𝟐).", "(j) Shaded (density < 100 persons/km²).")
    assert not pictures._ends_a_line("(b)", "(a) One\n(b) Two") and not pictures._ends_a_line("another line", "(a) One")


def test_a_picture_in_a_questions_own_statement_and_an_icon_are_left_alone():
    text = ("Q1 In the figure, a ladder leans against a wall at sixty degrees to the ground.\n[PICTURE 1]\n"
            "Find the height the ladder reaches on the wall.\n"
            "Sol 1: The height reached is found with the sine of the angle given.\n[PICTURE 2]\n")
    paper = _paper("1", q1="In the figure, a ladder leans against a wall at sixty degrees to the ground. "
                           "Find the height the ladder reaches on the wall.")
    key = _key(**{"1": {"points": ["The height reached is found with the sine of the angle given."]}})
    source = _word(text, 2)
    made, given = pictures.keep(paper, key, {"paper": source, "key": None})
    assert made["answers"]["1"]["figures"] == [{"file": "paper", "image": 2}] and given == ["1"]
    source.pictures[1].width = source.pictures[1].height = 24            # an icon
    assert pictures.keep(paper, key, {"paper": source, "key": None})[1] == []


def test_a_numbered_step_is_not_a_label_and_the_words_around_decide():
    text = ("Solution to the first problem about triangles and their equal sides.\n"
            "The triangle drawn has two equal sides and one right angle inside.\n"
            "2. Join the points and measure the equal sides of the triangle.\n[PICTURE 1]\n")
    key = _key(**{"1": {"points": ["Solution to the first problem about triangles and their equal sides.",
                                   "The triangle drawn has two equal sides and one right angle inside.",
                                   "2. Join the points and measure the equal sides of the triangle."]},
                  "2": {"points": ["A different answer on rivers, soils and the crops grown beside them."]}})
    made, given = pictures.keep(_paper("1", "2"), key, {"paper": _word(text), "key": None})
    assert given == ["1"] and made["answers"]["2"]["figures"] == []
    assert made["answers"]["1"]["figure_after"] == ["2. Join the points and measure the equal sides of the triangle."]


# --------------------------------------------------------------------------- a PDF
def _two_columns() -> bytes:
    """A two-column solutions file as QBG prints it: "Q<n> Text Solution:" labels, a logo on every page,
    a figure under a label in the second column, one in the middle of a solution, and one at the top of a
    page that belongs to the OR part begun on the page before."""
    import pymupdf

    logo, figure = _png(120), _png()
    with pymupdf.open() as document:
        def page_with(left: list, right: list):
            page = document.new_page()
            page.insert_text((250, 20), "Foundation DPP", fontsize=8)
            page.insert_image(pymupdf.Rect(40, 780, 160, 830), stream=logo)
            for x, rows in ((40, left), (310, right)):
                y = 70.0
                for row in rows:
                    if row is None:
                        page.insert_image(pymupdf.Rect(x + 10, y, x + 170, y + 110), stream=_png(int(y) % 50 + x // 10))
                        y += 125
                    else:
                        page.insert_text((x, y), row, fontsize=9)
                        y += 14
            return page

        page_with(["Q1 Text Solution:", "The mean of the first n natural numbers", "is half of n plus one, so n is 29.",
                   "Q2 Text Solution:", "In triangle BCA we have ED parallel", "to CA by the basic theorem.", None,
                   "Hence the two ratios are equal."],
                  ["Q3 Text Solution:", None, "BD equals DC equals a in the triangle", "so AD squared is three a squared.",
                   "Q4(or) Text Solution:", "Let f of x be a cubic polynomial", "which is divisible by x minus four."])
        page_with([None, "Quotient is x squared plus x minus six", "so the other zeroes are two and minus three.",
                   "Q5 Text Solution:", "Probability of a consonant is", "twenty one over twenty six."],
                  ["Q6 Text Solution:", "Total outcomes are six on a die", "and two of them are less than three."])
        page_with(["Q7 Text Solution:", "The speed of the aircraft is", "six hundred kilometres an hour."], [])
        del figure
        return document.tobytes()


def test_pdf_pictures_follow_the_label_above_them_down_each_column():
    data = _two_columns()
    source = sources.load("paper", "solutions.pdf", data)
    numbers = [str(n) for n in range(1, 8)]
    points = {"1": ["The mean of the first n natural numbers is half of n plus one, so n is 29."],
              "2": ["In triangle BCA we have ED parallel to CA by the basic theorem.", "Hence the two ratios are equal."],
              "3": ["BD equals DC equals a in the triangle so AD squared is three a squared."],
              "4": ["A main answer about another cubic and its three real roots."],
              "5": ["Probability of a consonant is twenty one over twenty six."],
              "6": ["Total outcomes are six on a die and two of them are less than three."],
              "7": ["The speed of the aircraft is six hundred kilometres an hour."]}
    key = _key(**{n: {"points": points[n]} for n in numbers})
    key["answers"]["4"].update(or_answer="x is two and minus three",
                               or_points=["Let f of x be a cubic polynomial which is divisible by x minus four.",
                                          "Quotient is x squared plus x minus six so the other zeroes are two and minus three."])
    made, given = pictures.keep(_paper(*numbers), key, {"paper": source, "key": None})
    assert given == ["2", "3", "4"]                                     # the logo of every page is no one's
    two, three, four = (made["answers"][n] for n in ("2", "3", "4"))
    assert [ref["page"] for ref in two["figures"]] == [1] and two["figure_after"] == ["to CA by the basic theorem."]
    assert [ref["page"] for ref in three["figures"]] == [1] and three["figure_after"] == [exact.FIRST]
    assert three["figures"][0]["box"][0] > 500                          # the second column's picture
    assert four["figures"] == [] and [ref["page"] for ref in four["or_figures"]] == [2]
    assert four["or_figure_after"] == ["which is divisible by x minus four."]
    for entry in (two, three):
        assert answer.clean_ref(entry["figures"][0], {"paper": source}) is not None
    again, given = pictures.keep(_paper(*numbers), made, {"paper": source, "key": None})
    assert given == [] and again == made                                # a picture a solution holds is not added twice


# --------------------------------------------------------------------------- printed in the copy
class _Source:
    kind, pages, role = "docx", 3, "paper"
    images = [object(), object(), object()]


def _block(text: str) -> dict:
    return {"type": "bullet", "label": "", "text": text}


def test_the_copy_prints_every_picture_of_the_files_solution():
    one, two, three = ({"file": "paper", "image": n} for n in (1, 2, 3))
    found = {"figures": [one, two], "figure_after": [exact.FIRST, "The second line."], "or_figures": [three]}
    ask = {"type": "figure", "figure": {"kind": "graph", "description": "A graph", "labels": [], "caption": "",
                                        "new_drawing": True}}
    blocks = [_block("The first line."), _block("The second line."), _block("The third line."), {"type": "or"},
              _block("The other answer.")]
    made = answer._file_pictures(blocks, found, {"paper": _Source()})
    kinds = [b["figure"]["ref"]["image"] if b["type"] == "figure" else b.get("text", "OR") for b in made]
    assert kinds == [1, "The first line.", "The second line.", 2, "The third line.", "OR", "The other answer.", 3]
    # a drawing the answer asks for without pointing at the file is the file's own picture, not a new one
    asked = answer._file_pictures([_block("The first line."), ask], {"figures": [one]}, {"paper": _Source()})
    assert [b["type"] for b in asked] == ["bullet", "figure"]
    assert asked[1]["figure"]["ref"] == one and asked[1]["figure"]["new_drawing"] is False
    # nothing is printed twice, and an answer with no pictures in the file is left as it is
    assert answer._file_pictures(made, found, {"paper": _Source()}) == made
    assert answer._file_pictures(blocks, {"figures": []}, {"paper": _Source()}) == blocks
    assert answer._file_pictures(blocks, None, {"paper": _Source()}) is blocks


def test_two_boxes_over_one_drawing_are_one_picture():
    near = {"file": "paper", "page": 2, "box": [100, 100, 500, 400]}
    assert answer._same_picture(near, {"file": "paper", "page": 2, "box": [120, 110, 480, 420]})
    assert not answer._same_picture(near, {"file": "paper", "page": 3, "box": [120, 110, 480, 420]})
    assert not answer._same_picture(near, {"file": "paper", "page": 2, "box": [600, 500, 900, 800]})
    assert not answer._same_picture(near, {"file": "paper", "image": 1}) and not answer._same_picture(near, None)


# --------------------------------------------------------------------------- unprintable characters
def test_a_character_no_page_prints_never_stops_the_word_file(tmp_path):
    """Runs 70 and 77: a PDF glyph with no letter behind it read as NUL, and "the Word file could not
    be made"."""
    import copy as copying

    from note_studio.answers import docx_writer, paper

    assert model.printable("√11 \x00 (− 3)\x0b\x1f") == "√11  (− 3)"
    assert model.printable("line one\n\tline two\r\n") == "line one\n\tline two\r\n"
    assert paper._string("  |b|^2 = 144 \x00 |b| = 12.  ") == "|b|^2 = 144  |b| = 12."
    broken = copying.deepcopy(model.SAMPLE_COPY)
    question = broken["sections"][0]["questions"][0]
    question["ans"] = [str(question["ans"][0]) + " \x00 \x01"]
    out = tmp_path / "copy.docx"
    docx_writer.build(broken, {}, out)
    assert out.stat().st_size > 1000
