"""Every picture of a solved file in its answer copy, with no AI.

PW AI's reading says which picture belongs to which solution, and it leaves some out: on the team's
sheet (15 Dec 2026) the map of a Geography answer, a picture-composition photograph and the figures of a
Maths solutions file were in the uploaded files and not in the copies. A picture no solution of the
reading points at is tied here to the solution it sits in, from the file itself:

- the question that the nearest label above it names ("Q13 Text Solution:", "Q40(or) Text Solution:",
  "5(i)", "Question 7"), read down each column of a two-column page;
- else the solution whose words are printed around it.

A picture inside a question's own statement is left alone (the copy prints answers), and so is a logo or
a watermark that the pages repeat.

    keep(paper, key, sources) -> (KEY, the numbers of the questions given a picture)

The picture is added to the solution's "figures" (or "or_figures") with the line it follows
("figure_after"; FIRST when it opens the solution). answer.py prints every such picture.
"""
from __future__ import annotations

import copy as copying
import re
import unicodedata

from .exact import FIRST

WINDOW = 45              # words read before and after a picture
MIN_SHARE = 0.5          # of those words that must be one solution's
MIN_WORDS = 4            # fewer words beside a picture decide nothing
LABEL = 24               # a line of only a number and its parts, this short, is a question's label
BACK = 80                # lines read back from a picture for the label of its question
NEAR = 14                # lines read after a picture
REPEATS = 3              # the same picture on this many pages is a logo or a watermark
EDGE = 0.08              # a picture wholly in the top or bottom strip of a page is a header or footer
MIN_SIDE = 45.0          # points (PDF) / pixels (Word): smaller is an icon
MIN_AREA = 6000.0        # points², PDF
COVERED = 0.3            # of a PDF picture inside a solution's REF box: the reading has it
GUTTER = 12.0            # points beside the middle of a page: where a second column starts

_WORD = re.compile(r"[A-Za-zऀ-ॿ]{2,}")
_MARK = re.compile(r"\[PICTURE[^\]]*\]|=== Page \d+ ===")
_PICTURE = "[PICTURE {}]"
_NAMED = re.compile(r"\s*(?:Q|Que|Ques|Question|Sol|Solution|प्रश्न|प्र)\s*[.:\-]?\s*\d", re.I)
_LINE = re.compile(r"\s*((?:Q|Que|Ques|Question|Sol|Solution|प्रश्न|प्र)\s*[.:\-]?\s*)?(\d{1,3})"
                   r"((?:\s*\(\s*[^\s()]{1,5}\s*\))*)\s*(.*)$", re.I | re.S)
_PART = re.compile(r"\(\s*([^\s()]{1,5})\s*\)")
_OR_WORDS = ("or", "अथवा")
_OR = re.compile(r"\s*[-–—:(]*\s*(?:OR\b|or\b|अथवा)")


def _words(text) -> list[str]:
    text = re.sub(r"\[\[\s*MATH_(?:INLINE|BLOCK)\s*:|\]\]|\\[A-Za-z]+", " ", str(text or ""))
    return [w.casefold() for w in _WORD.findall(text.replace("_", "").replace("^", ""))]


def _strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for key, item in value.items():
            if key not in ("figure", "figures", "or_figures", "figure_after", "or_figure_after", "ref", "number",
                           "section", "page"):
                yield from _strings(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from _strings(item)


def _plain(number) -> str:
    return re.sub(r"[\s().\[\]]", "", str(number or "")).casefold()


def _base(number) -> str:
    found = re.match(r"\s*(\d+)", str(number or ""))
    return found.group(1) if found else ""


# --------------------------------------------------------------------------- where the pictures are
def _word_spots(source) -> list[dict]:
    text = str(getattr(source, "text", "") or "")
    spots = []
    for picture in getattr(source, "pictures", None) or []:
        width, height = int(getattr(picture, "width", 0) or 0), int(getattr(picture, "height", 0) or 0)
        if (width and width < MIN_SIDE) or (height and height < MIN_SIDE):
            continue
        mark = _PICTURE.format(picture.index)
        at = text.find(mark)
        if at < 0:
            continue
        before = [line.strip() for line in _MARK.sub("\n", text[:at]).split("\n") if line.strip()]
        after = [line.strip() for line in _MARK.sub("\n", text[at + len(mark):][:6000]).split("\n") if line.strip()]
        spots.append({"ref": {"image": picture.index}, "before": before[-BACK:], "after": after[:NEAR]})
    return spots


def _reading_order(lines: list[dict], widths: dict) -> list[tuple[int, int, dict]]:
    """(page, column, line) down each column, the left column of a two-column page first. A file set in
    two columns is read so on every page that no line crosses the middle of, even one whose second
    column is nearly empty."""
    by_page: dict[int, list[dict]] = {}
    for line in lines:
        by_page.setdefault(int(line["page"]), []).append(line)
    split: dict[int, tuple[bool, bool]] = {}
    for page, rows in by_page.items():
        middle = widths.get(page, 595.0) / 2
        right = sum(1 for r in rows if r["x0"] >= middle - GUTTER)
        across = sum(1 for r in rows if r["x0"] < middle - 2 * GUTTER and r["x1"] > middle + 2 * GUTTER)
        clear = across <= len(rows) * 0.08
        split[page] = (clear and right >= len(rows) * 0.25 and len(rows) - right >= len(rows) * 0.25,
                       clear and right > 0)
    columned = sum(1 for two, _clear in split.values() if two) >= max(1, len(split) * 0.5)
    order = []
    for page in sorted(by_page):
        rows, middle = by_page[page], widths.get(page, 595.0) / 2
        two, clear = split[page]
        down = lambda r: (round(r["y0"], 1), r["x0"])                    # noqa: E731
        if two or (columned and clear):
            order += [(page, 0, r) for r in sorted((r for r in rows if r["x0"] < middle - GUTTER), key=down)]
            order += [(page, 1, r) for r in sorted((r for r in rows if r["x0"] >= middle - GUTTER), key=down)]
        else:
            order += [(page, 0, r) for r in sorted(rows, key=down)]
    return order


def _pdf_spots(source) -> list[dict]:
    import pymupdf

    from . import typed

    layout = typed.read(source) or {}
    # (a label at the top of every page, "Q9 Text Solution:", repeats like a running line: it is kept)
    lines = [line for line in layout.get("lines") or [] if str(line.get("text") or "").strip()
             and (not line.get("running") or _NAMED.match(str(line["text"])))]
    if not lines:
        return []
    try:
        document = pymupdf.open(stream=source.data, filetype="pdf")
    except Exception:                       # noqa: BLE001 - a file that cannot be opened has no pictures to keep
        return []
    found, widths = [], {}
    with document:
        for number, page in enumerate(document, start=1):
            width, height = page.rect.width or 1.0, page.rect.height or 1.0
            widths[number] = width
            try:
                images = page.get_image_info(hashes=True)
            except Exception:               # noqa: BLE001
                images = []
            for image in images:
                x0, y0, x1, y1 = (float(v) for v in image["bbox"])
                if x1 - x0 < MIN_SIDE or y1 - y0 < MIN_SIDE or (x1 - x0) * (y1 - y0) < MIN_AREA:
                    continue
                if y1 <= height * EDGE or y0 >= height * (1 - EDGE) or (y1 - y0) >= height * 0.9:
                    continue
                found.append({"page": number, "rect": (x0, y0, x1, y1), "size": (width, height),
                              "same": image.get("digest") or (round(x0), round(y0), round(x1), round(y1))})
    seen: dict = {}
    for item in found:
        seen.setdefault(item["same"], set()).add(item["page"])
    order = _reading_order(lines, widths)
    two_columns = {page for page, column, _line in order if column == 1}
    spots = []
    for item in found:
        if len(seen[item["same"]]) >= REPEATS:
            continue
        x0, y0, x1, y1 = item["rect"]
        width, height = item["size"]
        column = 1 if item["page"] in two_columns and (x0 + x1) / 2 >= width / 2 else 0
        here, middle = (item["page"], column), (y0 + y1) / 2
        at = next((i for i, (page, col, line) in enumerate(order)
                   if (page, col) > here or ((page, col) == here and (line["y0"] + line["y1"]) / 2 >= middle)),
                  len(order))
        spots.append({"ref": {"page": item["page"],
                              "box": [round(max(0.0, x0) / width * 1000, 1), round(max(0.0, y0) / height * 1000, 1),
                                      round(min(width, x1) / width * 1000, 1), round(min(height, y1) / height * 1000, 1)]},
                      "before": [str(line["text"]).strip() for _p, _c, line in order[max(0, at - BACK):at]],
                      "after": [str(line["text"]).strip() for _p, _c, line in order[at:at + NEAR]]})
    return spots


def _held(ref: dict, known: list[dict]) -> bool:
    """Whether a solution of the reading already points at this picture."""
    if "image" in ref:
        return any(int(k.get("image") or 0) == ref["image"] for k in known if "image" in k)
    x0, y0, x1, y1 = ref["box"]
    area = max(1.0, (x1 - x0) * (y1 - y0))
    for k in known:
        try:
            if int(k.get("page") or 0) != ref["page"]:
                continue
            a0, b0, a1, b1 = (float(v) for v in k.get("box") or [])
        except (TypeError, ValueError):
            continue
        if max(a0, b0, a1, b1) <= 1.0:
            a0, b0, a1, b1 = a0 * 1000, b0 * 1000, a1 * 1000, b1 * 1000
        a0, a1 = sorted((a0, a1))
        b0, b1 = sorted((b0, b1))
        shared = max(0.0, min(x1, a1) - max(x0, a0)) * max(0.0, min(y1, b1) - max(y0, b0))
        if shared / area >= COVERED:
            return True
    return False


# --------------------------------------------------------------------------- whose picture it is
def _share(window: list[str], bag: set[str]) -> float:
    words = set(window)
    if len(words) < MIN_WORDS or not bag:
        return 0.0
    return sum(1 for w in words if w in bag) / len(words)


def _best(window: list[str], bags: list[dict]) -> tuple[float, int, str]:
    """(share, position in ``bags``, "solved" | "or" | "asked") of the part these words are most of."""
    top = (0.0, -1, "")
    for position, bag in enumerate(bags):
        for side in ("solved", "or", "asked"):
            share = _share(window, bag[side])
            if share > top[0]:
                top = (share, position, side)
    return top


def _named(line: str, bags: list[dict], after: list[str]) -> tuple[int, bool]:
    """(the position of the question this line labels, whether it labels its OR part), or (-1, False).

    A label is "Q13 Text Solution:", "Q40(or) Text Solution:", "Question 7", a line of only a number and
    its parts ("5(i)", "1 (v)", "2:"), or a line that opens with the number the reading gives a question
    ("3(x) (A) Prayagraj and Haldia"). A numbered step of a solution ("2. Join AD") is none of these."""
    found = _LINE.match(line)
    if not found:
        return -1, False
    prefix, number, rest = bool(found.group(1)), found.group(2), found.group(4).strip()
    parts = _PART.findall(found.group(3))
    other = any(part.casefold() in _OR_WORDS for part in parts) or bool(_OR.match(rest))
    parts = [part for part in parts if part.casefold() not in _OR_WORDS]
    bare = not rest.strip(" .:)-–—") and len(line.strip()) <= LABEL
    for count in range(len(parts), 0, -1):
        whole = _plain(number + "".join(parts[:count]))
        same = [i for i, bag in enumerate(bags) if _plain(bag["number"]) == whole]
        if len(same) == 1:
            return same[0], other
    if not (prefix or bare):
        return -1, False
    same = [i for i, bag in enumerate(bags) if _plain(bag["number"]) == number]
    if len(same) == 1:
        return same[0], other
    based = [i for i, bag in enumerate(bags) if _base(bag["number"]) == number]
    if not based or (parts and not prefix):
        return -1, False
    return max(based, key=lambda i: max(_share(after, bags[i]["solved"]), _share(after, bags[i]["or"]))), other


def _owner(spot: dict, bags: list[dict]) -> tuple[int, str, str] | None:
    """(position in ``bags``, "figures" | "or_figures", the line the picture follows or FIRST), or None."""
    before, after = spot["before"], _words(" ".join(spot["after"]))[:WINDOW]
    last = before[-1] if before else ""
    for back in range(len(before) - 1, -1, -1):
        position, other = _named(before[back], bags, after)
        if position < 0:
            continue
        bag = bags[position]
        own = _words(_LINE.match(before[back]).group(4))        # what the label's line says after the number
        between = (own + _words(" ".join(before[back + 1:])))[-WINDOW:]
        near = between if len(set(between)) >= MIN_WORDS else after
        solved, choice, asked = (_share(near, bag[side]) for side in ("solved", "or", "asked"))
        if not (bag["solved"] or bag["or"]) or (asked >= MIN_SHARE and asked > max(solved, choice)):
            return None                          # an unsolved question, or inside a question's own statement
        other = bool(bag["or"]) and (other or choice > solved)
        opens = back == len(before) - 1 and len(own) <= 3       # right under "5(i)" or "Q13 Text Solution:"
        return position, "or_figures" if other else "figures", FIRST if opens else last
    ahead, behind = _best(_words(" ".join(before))[-WINDOW:], bags), _best(after, bags)
    if ahead[0] >= MIN_SHARE:
        if ahead[2] == "asked":
            return None                          # inside a question's own statement
        return ahead[1], "or_figures" if ahead[2] == "or" else "figures", last
    if behind[0] >= MIN_SHARE and behind[2] != "asked":
        return behind[1], "or_figures" if behind[2] == "or" else "figures", FIRST
    return None


def _letters(text) -> str:
    return re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", str(text or ""))).casefold()


def _ends_a_line(line: str, answer) -> bool:
    """Whether ``line`` (the page's line just above a picture) is the end of one of the Ans lines."""
    wanted = _letters(line)
    if len(wanted) < 4:
        return False
    return any(len(have) >= 4 and (have.endswith(wanted) or wanted.endswith(have))
               for have in (_letters(part) for part in str(answer or "").split("\n")))


def keep(paper: dict, key: dict | None, sources: dict) -> tuple[dict | None, list[str]]:
    """(KEY, the question numbers given a picture): the file's pictures that no solution of the reading
    points at, tied to the solutions they sit in."""
    answers = key.get("answers") if isinstance(key, dict) and isinstance(key.get("answers"), dict) else None
    if not answers:
        return key, []
    file = str(key.get("file") or "paper")
    source = (sources or {}).get(file)
    kind = getattr(source, "kind", "")
    if source is None or kind not in ("pdf", "docx"):
        return key, []
    spots = _pdf_spots(source) if kind == "pdf" else _word_spots(source)
    if not spots:
        return key, []
    from .answer import key_answer

    key = copying.deepcopy(key)
    known = [ref for entry in key["answers"].values() if isinstance(entry, dict)
             for name in ("figures", "or_figures") for ref in entry.get(name) or []
             if isinstance(ref, dict) and ref.get("file", file) == file]
    bags, entries = [], []
    for question in paper.get("questions") or []:
        entry = key_answer(key, question["number"])
        solved = set(_words(" ".join([str((entry or {}).get("answer") or ""),
                                      *map(str, (entry or {}).get("points") or [])])))
        other = set(_words(" ".join([str((entry or {}).get("or_answer") or ""),
                                     *map(str, (entry or {}).get("or_points") or [])])))
        asked = set(_words(" ".join(_strings(question))))
        bags.append({"number": str(question["number"]), "asked": asked - solved - other, "solved": solved, "or": other})
        entries.append(entry)
    given: list[str] = []
    for spot in spots:
        if _held(spot["ref"], known):
            continue
        owner = _owner(spot, bags)
        if owner is None or entries[owner[0]] is None:
            continue
        position, name, after = owner
        entry = entries[position]
        follows = "figure_after" if name == "figures" else "or_figure_after"
        if after != FIRST and _ends_a_line(after, entry.get("answer" if name == "figures" else "or_answer")):
            after = FIRST                        # drawn under the Ans lines: it opens the explanation
        refs = list(entry.get(name) or [])
        lines = list(entry.get(follows) or [])
        lines += [""] * (len(refs) - len(lines))
        refs.append({"file": file, **spot["ref"]})
        lines.append(after)
        entry[name], entry[follows] = refs, lines
        if bags[position]["number"] not in given:
            given.append(bags[position]["number"])
    return key, given
