"""A typed PDF read from the file itself, with no AI: its lines (subscripts, superscripts and
fractions kept), where each question's solution starts and ends, its OR part, and the framed
diagrams it draws.

PW AI's reading of a solved file is quick, but it leaves things out: on the user's file of
14 Dec 2026 it dropped the OR part of nine questions and every diagram. Whatever the reading left
out of a question is put back from here, in the file's own words (``complete``), so the copy is
whole after one reading and nothing is asked a second time.

Only a PDF with a text layer is read this way; a scan gives nothing here and stays as PW AI read it.
"""
from __future__ import annotations

import re

from . import model
from . import paper as paper_step
from .exact import FIRST

MIN_LINES = 20                     # fewer lines of text: a scan, nothing to take from the file
MISSING_SHARE = 0.12                # more of a part's words missing from the reading: the file's lines are used
ROUGH_SHARE = 0.25                  # a part the file reader cannot set, with this much missing: PW AI reads its page
EDGE = 0.10                         # the top and the foot of a page, where a header and a footer are printed
RUNNING_PAGES = 3                   # the same line at the same height on this many pages: a header or a footer
_LABEL = re.compile(r"^\s*(?:question|ques\.?|q\.?|प्रश्न)\s*(?:no\.?\s*)?(\d{1,3}[A-Za-z]?)"
                    r"(?=\s*(?:[.:)\]([–—-]|$|OR\b|अथवा))", re.I)
_OTHER = re.compile(r"(?:question|ques\.?|प्रश्न)\s*(?:no\.?\s*)?(\d{1,3})", re.I)
_CARD = re.compile(r"^\s*(?:Question\s+\d|प्रश्न\s*\d|EXPLANATION\s*$|ANSWER\s*$)")
_OR_LABEL = re.compile(r"(?:^|(?<=[\s)\]]))[\[(]?(?:OR|अथवा)[\])]?\s*$")
_PART = re.compile(r"\(\s*([A-Za-z]|[ivxIVX]{1,5}|\d{1,2})\s*\)")
_NUMBERS = re.compile(r"\d+")
_EQUATION = re.compile(r"\S\s*(?:=|→|⇌|⟶|⇒)\s*\S")
_LONG_WORD = re.compile(r"[A-Za-zऀ-ॿ]{3,}")
_MISREAD = re.compile(r"\\frac\{[^{}]*[A-Z]{6,}")
_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")
_OR = re.compile(r"^\s*(?:OR\s+PART\b|OR\s+QUESTION\b|OR\s*[:：]?\s*$|Or\s*[:：]?\s*$|अथवा\s*[:：]?\s*$)\s*[:：—–-]?\s*")
_ANSWER = re.compile(r"^\s*(?:final\s+)?(?:answer|ans\.?|उत्तर)\s*[:：]?\s*$", re.I)
_EXPLAIN = re.compile(r"^\s*(?:explanation|solution|working|हल|व्याख्या)\s*[:：]?\s*$", re.I)
_MARKS = re.compile(r"^\s*[\[(]?\s*[\d×x*=+½ .]*\d\s*marks?\s*[\])]?\s*$", re.I)
_BULLET = re.compile(r"^\s*[•●▪◦‣∙·■□➤➢]\s*")
_OR_ANSWER = re.compile(r"^\s*(?:(?:OR|Or)(?:\s+(?:question|part))?|अथवा)\s*[:：]\s*\S", re.I)
_STARTS = re.compile(r"^\s*(?:[•●▪◦‣∙·■□➤➢]|\(\w{1,4}\)|\d{1,2}[.)]\s|step\s*\d"
                     r"|(?:(?:or|main)(?:\s+(?:question|part))?|अथवा|मुख्य)\s*[:：]\s*\S)", re.I)
_WORD = re.compile(r"[A-Za-zऀ-ॿ]{2,}")


def _number(text: str) -> str:
    found = _LABEL.match(str(text or "").translate(_DIGITS))
    return found.group(1).casefold() if found else ""


def _marked(spans: list[dict]) -> tuple[str, float]:
    """(a line's words with the file's subscripts and superscripts written as _ and ^, its baseline)."""
    shown = [s for s in spans if str(s.get("text") or "").strip()]
    if not shown:
        return "", 0.0
    base = max(float(s["size"]) for s in shown)
    full = sorted(float(s["origin"][1]) for s in shown if float(s["size"]) >= 0.93 * base)
    line_y = full[len(full) // 2]
    pieces: list[list[str]] = []
    for span in spans:
        text = str(span.get("text") or "")
        if not text:
            continue
        kind = ""
        if text.strip() and float(span["size"]) < 0.9 * base:
            shift = float(span["origin"][1]) - line_y
            kind = "_" if shift > 0.6 else "^" if shift < -1.2 else ""
        if pieces and pieces[-1][0] == kind:
            pieces[-1][1] += text
        else:
            pieces.append([kind, text])
    pieces = [piece for n, piece in enumerate(pieces)
              if piece[0] or piece[1].strip() or not (0 < n < len(pieces) - 1 and pieces[n - 1][0] and pieces[n + 1][0])]
    out = []
    for kind, text in pieces:
        core = text.strip()
        if not kind or not core:
            out.append(text)
            continue
        lead, trail = text[:len(text) - len(text.lstrip())], text[len(text.rstrip()):]
        out.append(f"{lead}{kind}{core if len(core) == 1 else '{' + core + '}'}{trail}")
    return re.sub(r"[ \t]+", " ", "".join(out)).strip(), line_y


def _frames(page, drawings: list[dict]) -> list[tuple[float, float, float, float]]:
    """The framed diagrams a page draws: a bordered box holding line work, or a placed picture."""
    width, height = float(page.rect.width), float(page.rect.height)
    found = []
    for drawing in drawings:
        rect = drawing["rect"]
        if "s" not in str(drawing.get("type") or "") or rect.width < 0.4 * width or rect.height < 40 \
                or rect.height > 0.85 * height:
            continue
        inside = [d for d in drawings if d is not drawing and rect.contains(d["rect"])
                  and max(d["rect"].width, d["rect"].height) > 6
                  and ("s" in str(d.get("type") or "") or any(item[0] != "re" for item in d["items"]))]
        if len(inside) >= 2:
            found.append((rect.x0, rect.y0, rect.x1, rect.y1))
    for image in page.get_image_info():
        x0, y0, x1, y1 = image["bbox"]
        if min(x1 - x0, y1 - y0) >= 50 and (x1 - x0) * (y1 - y0) < 0.6 * width * height:
            found.append((x0, y0, x1, y1))
    kept: list[tuple[float, float, float, float]] = []
    for frame in sorted(found, key=lambda f: (f[1], f[0])):
        if not any(abs(frame[1] - other[1]) < 4 and abs(frame[3] - other[3]) < 4 for other in kept):
            kept.append(frame)
    return kept


def _fractions(spans: list[dict], drawings: list[dict]) -> tuple[set[int], list[dict]]:
    """(ids of the spans a printed fraction is made of, the fractions as rows): a short rule with
    words above and below it is \\frac{above}{below}."""
    bars = sorted((d["rect"] for d in drawings if "f" in str(d.get("type") or "")
                   and d["rect"].height <= 1.6 and 3 <= d["rect"].width <= 160), key=lambda r: (r.y0, r.x0))
    used: set[int] = set()
    rows = []
    for bar in bars:
        def over(span) -> bool:
            middle = (span["bbox"][0] + span["bbox"][2]) / 2
            return id(span) not in used and bool(str(span["text"]).strip()) and bar.x0 - 1.5 <= middle <= bar.x1 + 1.5

        top = [s for s in spans if over(s)
               and bar.y0 - 1.4 * s["size"] <= s["origin"][1] <= bar.y0 - 0.25 * s["size"]]
        bottom = [s for s in spans if over(s)
                  and bar.y1 + 0.45 * s["size"] <= s["origin"][1] <= bar.y1 + 1.15 * s["size"]]
        if not top or not bottom:
            continue

        def words(group) -> str:
            text = "".join(str(s["text"]) for s in sorted(group, key=lambda s: s["bbox"][0]))
            return re.sub(r"\s+", " ", text).strip().replace("−", "-")

        if any(_EXPLAIN.match(words(group)) or _ANSWER.match(words(group)) for group in (top, bottom)):
            continue                       # a rule under a heading (a table's first line), not a fraction's bar
        used.update(id(s) for s in top + bottom)
        size = max(s["size"] for s in top + bottom)

        rows.append({"text": f"[[MATH_INLINE: \\frac{{{words(top)}}}{{{words(bottom)}}}]]", "x0": bar.x0, "x1": bar.x1,
                     "y0": bar.y0 - size, "y1": bar.y1 + size, "base": bar.y1 + 0.24 * size})
    return used, rows


def _page_rows(page, index: int, frames: list[dict]) -> list[dict]:
    """One page's printed lines, top to bottom, the pieces of one printed line joined."""
    width, height = float(page.rect.width), float(page.rect.height)
    drawings = page.get_drawings()
    here = []
    for rect in _frames(page, drawings):
        here.append(len(frames))
        frames.append({"page": index, "rect": rect,
                       # a REF's box: x0, y0, x1, y1, each 0-1000 of the page (figures.crop_pdf)
                       "box": [round((rect[0] + 2) / width * 1000, 1), round((rect[1] + 2) / height * 1000, 1),
                               round((rect[2] - 2) / width * 1000, 1), round((rect[3] - 2) / height * 1000, 1)]})
    bullets = [d["rect"] for d in drawings if "f" in str(d.get("type") or "")
               and 1.5 <= d["rect"].width <= 6 and 1.5 <= d["rect"].height <= 6]
    lines = [line.get("spans") or [] for block in page.get_text("dict").get("blocks") or []
             for line in block.get("lines") or []]
    for spans in lines:
        for span in spans:                      # a glyph with no letter behind it reads as NUL: not a word
            span["text"] = model.printable(span.get("text"))
    used, pieces = _fractions([s for spans in lines for s in spans], drawings)
    for spans in lines:
        spans = [s for s in spans if id(s) not in used]
        text, base = _marked(spans)
        if text:
            shown = [s for s in spans if str(s["text"]).strip()]
            pieces.append({"text": text, "base": base, "x0": min(s["bbox"][0] for s in shown),
                           "x1": max(s["bbox"][2] for s in shown), "y0": min(s["bbox"][1] for s in shown),
                           "y1": max(s["bbox"][3] for s in shown)})
    pieces.sort(key=lambda p: p["base"])
    rows: list[dict] = []
    start = 0
    for end in range(1, len(pieces) + 1):
        if end < len(pieces) and pieces[end]["base"] - pieces[start]["base"] < 2.2:
            continue
        for piece in sorted(pieces[start:end], key=lambda p: p["x0"]):
            last = rows[-1] if rows else None
            if last and abs(last["base"] - piece["base"]) < 2.2 and -3 <= piece["x0"] - last["x1"] <= 40:
                last["text"] = f'{last["text"]} {piece["text"]}'
                last["x1"], last["y0"], last["y1"] = piece["x1"], min(last["y0"], piece["y0"]), max(last["y1"], piece["y1"])
            else:
                rows.append({**piece, "page": index})
        start = end
    def within(row: dict, n: int) -> bool:
        middle = (row["y0"] + row["y1"]) / 2
        return (frames[n]["rect"][1] <= middle <= frames[n]["rect"][3]
                and frames[n]["rect"][0] <= row["x0"] <= frames[n]["rect"][2])

    # A bordered box that holds a question's label or its EXPLANATION / ANSWER heading is that question's
    # card, not a diagram (run 61, 15 Dec 2026: "Question 32"'s whole card was printed as a figure of Q.31,
    # and the label inside it was not seen). The diagram is the box inside the card.
    for n in list(here):
        if not any(within(row, n) and _CARD.match(row["text"]) for row in rows):
            continue
        frames[n]["card"] = True
        # The card's own figure panel is a bordered box inside it, whatever it holds: line work, or only
        # typed symbols (an electron-dot diagram, a structural formula).
        x0, y0, x1, y1 = frames[n]["rect"]
        for drawing in drawings:
            rect = drawing["rect"]
            if "s" not in str(drawing.get("type") or "") or rect.width < 0.4 * width or rect.height < 30:
                continue
            if rect.x0 < x0 + 2 or rect.y0 < y0 + 2 or rect.x1 > x1 - 2 or rect.y1 > y1 - 2:
                continue
            if any(abs(frames[m]["rect"][1] - rect.y0) < 4 and abs(frames[m]["rect"][3] - rect.y1) < 4 for m in here):
                continue
            here.append(len(frames))
            frames.append({"page": index, "rect": (rect.x0, rect.y0, rect.x1, rect.y1),
                           "box": [round((rect.x0 + 2) / width * 1000, 1), round((rect.y0 + 2) / height * 1000, 1),
                                   round((rect.x1 - 2) / width * 1000, 1), round((rect.y1 - 2) / height * 1000, 1)]})
            if any(within(row, here[-1]) and _CARD.match(row["text"]) for row in rows):
                frames[here[-1]]["card"] = True
    here = [n for n in here if not frames[n].get("card")]
    for row in rows:
        row["frame"] = next((n for n in here if within(row, n)), None)
        dotted = any(row["y0"] - 1 <= (b.y0 + b.y1) / 2 <= row["y1"] + 1 and 0 <= row["x0"] - b.x1 <= 18 for b in bullets)
        if dotted and row["frame"] is None and not _BULLET.match(row["text"]):
            row["text"] = "• " + row["text"]
    for n in here:
        # The picture is the drawing and its labels, not the empty box around them: cut closely, so
        # it prints as large as the copy allows.
        x0, y0, x1, y1 = frames[n]["rect"]
        inner = [(d["rect"].x0, d["rect"].y0, d["rect"].x1, d["rect"].y1) for d in drawings
                 if d["rect"].x0 >= x0 + 3 and d["rect"].y0 >= y0 + 3 and d["rect"].x1 <= x1 - 3 and d["rect"].y1 <= y1 - 3]
        inner += [(r["x0"], r["y0"], r["x1"], r["y1"]) for r in rows if r["frame"] == n]
        if not inner:
            continue
        tight = (max(x0 + 2, min(i[0] for i in inner) - 8), max(y0 + 2, min(i[1] for i in inner) - 6),
                 min(x1 - 2, max(i[2] for i in inner) + 8), min(y1 - 2, max(i[3] for i in inner) + 6))
        if tight[2] - tight[0] >= 30 and tight[3] - tight[1] >= 20:
            frames[n]["box"] = [round(tight[0] / width * 1000, 1), round(tight[1] / height * 1000, 1),
                                round(tight[2] / width * 1000, 1), round(tight[3] / height * 1000, 1)]
    return rows


def read(source) -> dict | None:
    """{"lines": [...], "frames": [...]} of a typed PDF, in reading order, or None for a scan or a
    Word file. A line: {"page", "x0", "y0", "y1", "text", "frame" (index of the frame it is inside,
    or None)}. A frame: {"page", "rect", "box" (REF box, 0-1000)}."""
    if getattr(source, "kind", "") != "pdf" or not getattr(source, "data", b""):
        return None
    import pymupdf

    lines: list[dict] = []
    frames: list[dict] = []
    heights: dict[int, float] = {}
    sizes: dict[int, tuple[float, float]] = {}
    try:
        with pymupdf.open(stream=source.data, filetype="pdf") as doc:
            for index, page in enumerate(doc, start=1):
                heights[index] = float(page.rect.height)
                sizes[index] = (float(page.rect.width), float(page.rect.height))
                lines += _page_rows(page, index, frames)
    except Exception:                      # noqa: BLE001 - a file that cannot be read this way stays as PW AI read it
        return None
    if len(lines) < MIN_LINES:
        return None
    return {"lines": lines, "frames": frames, "running": _mark_running(lines, heights), "sizes": sizes}


def _same(text) -> str:
    """A line's words with its numbers taken out: "Page 3 of 10" and "Page 4 of 10" are one line."""
    return _NUMBERS.sub("#", " ".join(str(text or "").split())).casefold()


def _structural(text: str) -> bool:
    bare = _BULLET.sub("", str(text or ""))
    return bool(_label(bare) or _EXPLAIN.match(bare) or _ANSWER.match(bare) or _MARKS.match(bare) or _OR.match(bare))


def _mark_running(lines: list[dict], heights: dict[int, float]) -> list[str]:
    """Sets line["running"] on what a file prints round its questions and returns those words: a header or
    footer (the same line at the same height, at the top or foot of RUNNING_PAGES pages or more), a page
    number, a section heading, the paper's code. The team, 15 Dec 2026: "beech m paper code vagera likha
    aa gya h" - such a line had been printed inside the answer before it."""
    edge: dict[str, list[dict]] = {}
    for line in lines:
        line["running"] = False
        if line["frame"] is not None or _structural(line["text"]):
            continue
        if paper_step.running_line(_BULLET.sub("", line["text"])):
            line["running"] = True
            continue
        height = heights.get(line["page"]) or 842.0
        if line["y0"] < EDGE * height or line["y1"] > (1 - EDGE) * height:
            edge.setdefault(_same(line["text"]), []).append(line)
    for group in edge.values():
        for line in group:
            if len({other["page"] for other in group if abs(other["y0"] - line["y0"]) <= 3.0}) >= RUNNING_PAGES:
                line["running"] = True
    return sorted({" ".join(line["text"].split()) for line in lines if line["running"]})


def _paragraphs(lines: list[dict]) -> list[str]:
    """Printed lines joined into the paragraphs and bullets they wrap."""
    out: list[str] = []
    last = None
    for line in lines:
        text = line["text"]
        height = max(1.0, min(line["y1"] - line["y0"], 14.0))
        new = last is None or line["page"] != last["page"] or bool(_STARTS.match(text)) \
            or line["y0"] - last["y1"] > 0.6 * height
        if new:
            out.append(text)
        else:
            out[-1] = f"{out[-1]} {text}"
        last = line
    return [p for p in out if p.strip()]


def _label(text) -> dict | None:
    """What a question's label line says: its number, any other question it also names ("Question 6 (c)
    & Question 7 (a)"), whether it is the OR choice ("Question 22 (B) OR", "Question 22 OR") and the one
    part it is ("Question 1 (b)" -> "(b)"). None for a line that is no label."""
    text = str(text or "").translate(_DIGITS)
    found = _LABEL.match(text)
    if not found:
        return None
    number = found.group(1).casefold()
    rest = " ".join(text[found.end():].split())
    is_or = "main" not in rest.casefold() and bool(_OR_LABEL.search(rest))
    part = _PART.fullmatch(_OR_LABEL.sub("", rest).strip() if is_or else rest)
    return {"number": number, "others": sorted({n for n in _OTHER.findall(rest) if n != number}), "or": is_or,
            "part": f"({part.group(1)})" if part else ""}


def _rough(rows: list[dict]) -> bool:
    """True when some of these rows are pieces the page stacks or sets apart - a matrix, a fraction inside
    a fraction, a table's cells - which a line of text cannot hold. Such a part is not printed from the
    file's lines: PW AI reads it from the page."""
    rows = [row for row in rows if not row.get("made")]
    if not rows:
        return False
    left = min(row["x0"] for row in rows)
    for row in rows:
        text = row["text"]
        if _MISREAD.search(text):
            return True                                   # a table's rule read as a fraction bar
        if _BULLET.match(text) or _STARTS.match(text):
            continue
        indent = row["x0"] - left
        plain = re.sub(r"\[\[MATH_INLINE:.*?\]\]", " ", text)
        if _EQUATION.search(text):
            continue                                      # an equation set on a line of its own
        if indent > 12 and not _LONG_WORD.search(plain):
            return True
        if indent > 60 and len(text) <= 30:
            return True
    return False


def questions(layout: dict) -> dict[str, dict]:
    """number -> {"main": [paragraphs], "or": [paragraphs], "answer": [paragraphs], "or_answer":
    [paragraphs], "figures": [frame], "or_figures": [frame], "has_or": bool, "labels": [words
    inside its frames], "rough": {part: bool}, "mixed": bool, "or_page": int} for every question
    the file labels.

    A question labelled more than once is one question: "Question 1 (a)", "Question 1 (b)" are its
    parts, each headed by its label; "Question 22 (B) OR" is its OR part. A header, a footer and a
    section heading are no question's lines, and a section heading ends the question before it."""
    found: dict[str, dict] = {}
    mixed: set[str] = set()
    current = None
    for line in layout["lines"]:
        label = _label(line["text"]) if line["frame"] is None and not line.get("running") else None
        if label:
            number = label["number"]
            if label["others"]:
                mixed.update([number, *label["others"]])   # one block for two questions: not split here
            if number not in found:
                current = found[number] = {
                    "lines": {"main": [], "or": [], "answer": [], "or_answer": []}, "where": "main", "has_or": False,
                    "frames": {"main": [], "or": []}, "side": "main", "after": {}, "last": "", "page": line["page"],
                    "or_page": 0, "marks": "", "solved": False, "by_label": False, "parts": []}
                if label["or"]:                              # the file starts this number at its OR choice
                    current.update(where="or", side="or", has_or=True, by_label=True, or_page=line["page"])
            else:
                current = found[number]
                if label["or"]:
                    current.update(where="or", side="or", has_or=True, by_label=True)
                    current["or_page"] = current["or_page"] or line["page"]
                else:
                    current.update(where="main", side="main")
            if label["part"] and not label["or"]:
                current["parts"].append({"part": label["part"], "main": len(current["lines"]["main"]), "answer": None,
                                         "line": line})
            continue
        if current is None:
            continue
        if line["frame"] is not None:
            if line["frame"] not in current["frames"][current["side"]]:
                current["frames"][current["side"]].append(line["frame"])
                # drawn above the part's first line (under the question's label): it opens the part
                opens = not current["last"] and not current["lines"][current["side"]]
                current["after"][line["frame"]] = FIRST if opens else current["last"]
            continue                                   # a diagram's labels are part of its picture
        text = _BULLET.sub("", line["text"])
        if line.get("running") or paper_step.running_line(text):
            if paper_step.section_heading(text):
                current = None                         # a new section: the rest of its banner is no answer's line
            continue
        if _MARKS.match(text):
            current["marks"] = current["marks"] or text
            continue
        if _EXPLAIN.match(text):
            current["solved"] = True
            if current["where"] in ("answer", "or_answer"):
                current["where"] = current["side"]     # a further explanation after an answer box
            continue
        if _ANSWER.match(text):
            by_label_or = current["by_label"] and current["side"] == "or"
            current["where"], current["solved"] = ("or_answer" if by_label_or else "answer"), True
            if not by_label_or and current["parts"] and current["parts"][-1]["answer"] is None:
                current["parts"][-1]["answer"] = len(current["lines"]["answer"])
            continue
        marker = _OR.match(text) if current["where"] not in ("answer", "or_answer") else None
        if marker:
            current["where"] = current["side"] = "or"
            current["has_or"] = True
            current["or_page"] = current["or_page"] or line["page"]
            rest = text[marker.end():].strip()
            current["last"] = rest
            if rest:
                current["lines"]["or"].append({**line, "text": rest})
            continue
        current["lines"][current["where"]].append(line)
        current["last"] = text
    # a frame with no words inside still belongs to the question printed around it
    numbered = [(line["page"], line["y0"], _number(line["text"])) for line in layout["lines"]
                if line["frame"] is None and not line.get("running") and _number(line["text"])]
    for index, frame in enumerate(layout["frames"]):
        if frame.get("card"):
            continue
        if any(index in q["frames"]["main"] or index in q["frames"]["or"] for q in found.values()):
            continue
        before = [n for page, y, n in numbered if (page, y) <= (frame["page"], frame["rect"][1])]
        if before and before[-1] in found:
            found[before[-1]]["frames"]["main"].append(index)
    out = {}
    for number, entry in found.items():
        rows = entry["lines"]
        rough = {"main": _rough(rows["main"]), "or": _rough(rows["or"]),
                 "answer": _rough(rows["answer"]) or _rough(rows["or_answer"])}
        if len(entry["parts"]) >= 2:                   # "Question 1 (a)", "Question 1 (b)": each part under its label
            for part in entry["parts"]:
                at = part["answer"]
                if at is not None and at < len(rows["answer"]):
                    first = rows["answer"][at]
                    dot = _BULLET.match(first["text"])
                    words = first["text"][dot.end():] if dot else first["text"]
                    if not re.match(r"\s*(?:\d{1,3}\s*)?" + re.escape(part["part"]), words, flags=re.I):
                        rows["answer"][at] = {**first, "text": f"{dot.group(0) if dot else ''}{part['part']} {words}"}
            for part in reversed(entry["parts"]):
                after = rows["main"][part["main"]] if part["main"] < len(rows["main"]) else part["line"]
                # its own paragraph: set clear of the line it heads
                rows["main"].insert(part["main"], {**after, "text": part["part"], "y0": after["y0"] - 30.0,
                                                   "y1": after["y0"] - 18.0, "made": True})
        answers = _paragraphs(rows["answer"])
        or_answer = [a for a in answers if _OR_ANSWER.match(_BULLET.sub("", a))]
        inside = entry["frames"]["main"] + entry["frames"]["or"]
        out[number] = {"main": _paragraphs(rows["main"]), "or": _paragraphs(rows["or"]),
                       "answer": [a for a in answers if a not in or_answer],
                       "or_answer": or_answer + _paragraphs(rows["or_answer"]),
                       "has_or": entry["has_or"] or bool(or_answer), "page": entry["page"],
                       "or_page": entry["or_page"] or entry["page"], "marks": entry["marks"],
                       "solved": entry["solved"], "rough": rough, "mixed": number in mixed,
                       "figures": [layout["frames"][n] for n in entry["frames"]["main"]],
                       "or_figures": [layout["frames"][n] for n in entry["frames"]["or"]],
                       "figure_after": [entry["after"].get(n, "") for n in entry["frames"]["main"]],
                       "or_figure_after": [entry["after"].get(n, "") for n in entry["frames"]["or"]],
                       "labels": [line["text"] for line in layout["lines"] if line["frame"] in inside]}
    return out


def _plain(text) -> str:
    return re.sub(r"[\s_^{}•●▪◦‣∙·*]+", "", str(text or "")).casefold()


def _words(texts) -> list[str]:
    text = re.sub(r"\[\[\s*MATH_(?:INLINE|BLOCK)\s*:|\]\]|\\[A-Za-z]+", " ", " ".join(str(t or "") for t in texts))
    return [w.casefold() for w in _WORD.findall(text.replace("_", "").replace("^", ""))]


def _left_out(file_lines: list[str], read_lines: list[str]) -> float:
    """The share of the file's words that the reading of this part does not have."""
    wanted = _words(file_lines)
    if len(wanted) < 8:
        return 0.0
    have: dict[str, int] = {}
    for word in _words(read_lines):
        have[word] = have.get(word, 0) + 1
    missing = 0
    for word in wanted:
        if have.get(word, 0) > 0:
            have[word] -= 1
        else:
            missing += 1
    return missing / len(wanted)


def _ref(frame: dict) -> dict:
    return {"file": "paper", "page": frame["page"], "box": list(frame["box"])}


def _answer_text(lines: list[str]) -> str:
    return "\n".join(_BULLET.sub("", line) for line in lines)


def _value(number) -> int:
    found = re.search(r"\d+", str(number))
    return int(found.group()) if found else 0


def _bare(number) -> str:
    return re.sub(r"^[A-Za-z]{1,2}(?=\d)", "", str(number)).casefold()


def _base(number) -> str:
    """A question's own number without its part: "1 (a)", "10 (a) & 10 (b)", "Q5b" -> "1", "10", "5"."""
    found = re.search(r"\d+", str(number or "").translate(_DIGITS))
    return found.group() if found else ""


def _own_words(question: dict, file_words: set[str]) -> dict:
    """A question whose words the file does not print keeps no words: PW AI wrote them from the
    solution (a solutions file prints only "Question 4"), and the copy prints the number alone."""
    def written(text) -> bool:
        words = [w.casefold() for w in _LONG_WORD.findall(str(text or ""))]
        return len(words) >= 4 and sum(1 for w in words if w not in file_words) > 0.3 * len(words)

    out = question
    if written(question.get("text")):
        out = {**out, "text": ""}
    parts = out.get("parts") or []
    if any(isinstance(part, dict) and written(part.get("text")) for part in parts):
        out = {**out, "parts": [{**part, "text": ""} if isinstance(part, dict) and written(part.get("text")) else part
                                for part in parts]}
    choice = out.get("or")
    if isinstance(choice, dict) and written(choice.get("text")):
        out = {**out, "or": {**choice, "text": ""}}
    return out


def _file_answer(file: dict) -> dict:
    return {"answer": _answer_text(file["answer"]), "points": list(file["main"]),
            "or_answer": _answer_text(file["or_answer"]), "or_points": list(file["or"]),
            "figures": [_ref(f) for f in file["figures"]], "or_figures": [_ref(f) for f in file["or_figures"]],
            "figure_after": list(file["figure_after"]), "or_figure_after": list(file["or_figure_after"])}


def _missed(paper: dict, printed: dict, source) -> tuple[dict, dict]:
    """(PAPER with the questions the reading missed, their answers): a question the file labels and
    solves but the reading does not have is taken whole from the file."""
    # A reading that numbers by part ("1 (a)", "1 (b)") has question 1: it is not added a second time.
    have = {_base(q.get("number")) for q in paper.get("questions") or []}
    questions, answers = list(paper.get("questions") or []), {}
    for number in sorted((n for n in printed if _base(n) not in have), key=_value):
        file = printed[number]
        if not (file["main"] or file["answer"]) or file["mixed"] or any(file["rough"].values()):
            continue                       # not one the file's lines can give whole: PW AI reads its page (coverage)
        marks = [float(m) for m in re.findall(r"\d+(?:\.\d+)?", file["marks"])]
        marks = marks[-1] if marks else 0
        before = [n for n, q in enumerate(questions) if _value(q.get("number")) < _value(number)]
        spot = before[-1] + 1 if before else 0
        section = questions[spot - 1].get("section") if spot else (questions[0].get("section") if questions else "")
        made = paper_step._question({"number": number, "section": section or "", "marks": marks, "text": "",
                                     "kind": "very_short" if marks <= 1 else "short" if marks <= 3 else "long",
                                     "page": file["page"]}, source)
        if made is None:
            continue
        questions.insert(spot, made)
        answers[made["number"]] = _file_answer(file)
    return ({**paper, "questions": questions}, answers) if answers else (paper, {})


_CODE = re.compile(r"code\s*(?:no\.?|number)?\s*[:.]?\s*(\d+(?:\s*/\s*\d+)+)", re.I)
_NAME_CODE = re.compile(r"\((\d+(?:_\d+)+)\)")
_BOARD = re.compile(r"\b(CBSE|ICSE|ISC|NIOS|[A-Z]{2,6}\s?Board)\b")
_CLASS = re.compile(r"\bclass\s*[-:]?\s*(\d{1,2})\b", re.I)
_YEAR = re.compile(r"\b(20\d\d)\b")


def _identity(paper: dict, source, layout: dict) -> dict:
    """What the reading did not say about the paper, where the file's name or first page says it."""
    name = str(getattr(source, "name", "") or "")
    top = " \n".join(line["text"] for line in layout["lines"][:12])
    code = _CODE.search(top) or _CODE.search(name)
    name_code = _NAME_CODE.search(name)
    found = {"code": re.sub(r"\s+", "", code.group(1)) if code else name_code.group(1).replace("_", "/") if name_code else "",
             "board": (_BOARD.search(name) or _BOARD.search(top) or [None, ""])[1],
             "class": (_CLASS.search(name) or _CLASS.search(top) or [None, ""])[1],
             "year": (_YEAR.search(name) or [None, ""])[1]}
    filled = {k: v for k, v in found.items() if v and not str(paper.get(k) or "").strip()}
    return {**paper, **filled} if filled else paper


def _as_printed(question: dict, file: dict | None) -> dict:
    """A question whose words the file does not print (a solutions file) keeps only what the file
    shows of it: PW AI's guess of its parts and of a diagram it asks for is not checked against."""
    if not file or str(question.get("text") or "").strip():
        return question
    shown = " ".join(file["main"] + file["or"] + file["answer"] + file["or_answer"])
    out = dict(question)
    if out.get("parts") and not all(str(part.get("label") or "?") in shown for part in out["parts"]):
        out.update(parts=[], choose="", choose_count=0)
    out["asks_diagram"] = bool(file["figures"])
    return out


def _shared(one: list, other: list) -> float:
    """The share of the smaller of two boxes that lies inside the other."""
    inside = max(0.0, min(one[2], other[2]) - max(one[0], other[0])) * max(0.0, min(one[3], other[3]) - max(one[1], other[1]))
    smaller = min((one[2] - one[0]) * (one[3] - one[1]), (other[2] - other[0]) * (other[3] - other[1]))
    return inside / smaller if smaller > 0 else 0.0


def _own_figures(key: dict | None, layout: dict, printed: dict) -> dict | None:
    """The KEY without the pictures that are no diagram of their answer:
    - a box that holds a question's label or an EXPLANATION / ANSWER heading is that question's whole
      card, not a diagram;
    - a diagram the file frames in another question's solution belongs to that question.
    Row 44, 15 Dec 2026: Q.10 was printed with the whole card of Q.11 as its figure, and Q.11's diagram
    too - kept from a reading saved before the card was known, and PW AI's own boxes can be as wide."""
    if not isinstance(key, dict) or not isinstance(key.get("answers"), dict) or key.get("file", "paper") != "paper":
        return key
    sizes = layout.get("sizes") or {}
    headings = [(line["page"], line["x0"] / sizes[line["page"]][0] * 1000,
                 (line["y0"] + line["y1"]) / 2 / sizes[line["page"]][1] * 1000)
                for line in layout["lines"] if line["page"] in sizes and not line.get("running")
                and _CARD.match(line["text"])]
    owners = [(_base(number), frame["page"], frame["box"]) for number, q in printed.items()
              for frame in q["figures"] + q["or_figures"]]

    def stays(ref, base: str) -> bool:
        if not isinstance(ref, dict) or ref.get("file", "paper") != "paper" or not isinstance(ref.get("box"), list) \
                or len(ref["box"]) != 4:
            return True
        box, page = ref["box"], ref.get("page")
        if any(at == page and box[0] <= x <= box[2] and box[1] <= y <= box[3] for at, x, y in headings):
            return False
        mine = any(owner == base and at == page and _shared(box, other) >= 0.6 for owner, at, other in owners)
        elsewhere = any(owner != base and at == page and _shared(box, other) >= 0.6 for owner, at, other in owners)
        return mine or not elsewhere

    answers = {}
    for number, entry in key["answers"].items():
        if isinstance(entry, dict) and (entry.get("figures") or entry.get("or_figures")):
            entry = dict(entry)
            for name, follows in (("figures", "figure_after"), ("or_figures", "or_figure_after")):
                refs = list(entry.get(name) or [])
                after = list(entry.get(follows) or [])
                keep = [n for n, ref in enumerate(refs) if stays(ref, _base(number))]
                if len(keep) != len(refs):
                    entry[name] = [refs[n] for n in keep]
                    if after:
                        entry[follows] = [after[n] if n < len(after) else "" for n in keep]
        answers[number] = entry
    return {**key, "answers": answers}


def _without_running(key: dict | None, layout: dict) -> dict | None:
    """The KEY without the file's headers, footers and banners, where the reading copied one into an
    answer as a line of its own."""
    running = {_plain(_same(text)) for text in layout.get("running") or [] if _WORD.search(text)} - {""}
    if not running or not isinstance(key, dict) or not isinstance(key.get("answers"), dict):
        return key

    def clean(text) -> str:
        return "\n".join(line for line in str(text or "").split("\n") if _plain(_same(line)) not in running).strip()

    answers, changed = {}, False
    for number, answer in key["answers"].items():
        new = answer
        if isinstance(answer, dict):
            new = dict(answer)
            for name in ("answer", "or_answer"):
                if isinstance(answer.get(name), str):
                    new[name] = clean(answer[name])
            for name in ("points", "or_points"):
                if isinstance(answer.get(name), list):
                    new[name] = [point for point in map(clean, answer[name]) if point]
            changed = changed or new != answer
        answers[number] = new
    return {**key, "answers": answers} if changed else key


def complete(paper: dict, key: dict | None, source) -> tuple[dict, dict | None, dict]:
    """(PAPER, KEY, what was put back): what the reading left out, put back from the file itself.

    PW AI's reading differs from one asking to the next (14 Dec 2026: complete at 57 s, then thin
    with Q.1 empty at 21 s), so for a typed solved file the file decides. For every question the
    file labels and solves (an EXPLANATION or ANSWER heading follows its label):
    - a question the reading missed: the whole question;
    - an answer the reading does not have: the file's;
    - an OR part the file prints but the reading does not have: its lines and its "OR:" answer;
    - a part the reading holds only partly (more than MISSING_SHARE of the file's words are not
      in it): the file's own lines of that part;
    - the diagrams the file frames in that solution, where the reading gave none; the words inside
      a frame are its labels, so they are taken out of the answer's lines.
    """
    done = {"questions": [], "answers": [], "or_parts": [], "lines": [], "figures": [], "labels": [], "unread": {}}
    layout = read(source)
    if not layout:
        return paper, key, done
    key = _without_running(key, layout)
    printed = {number: q for number, q in questions(layout).items() if q["solved"]}
    if not printed:
        return paper, key, done
    paper = _identity(paper, source, layout)
    key = _own_figures(key, layout, printed)
    had = key.get("answers") if isinstance(key, dict) and isinstance(key.get("answers"), dict) else {}
    paper, added = _missed(paper, printed, source)
    done["questions"] = list(added)
    file_words = {w.casefold() for line in layout["lines"] for w in _LONG_WORD.findall(line["text"])}
    paper = {**paper, "questions": [_as_printed(_own_words(q, file_words), printed.get(_bare(q["number"])))
                                    for q in paper.get("questions") or []]}
    by_base: dict[str, list[str]] = {}
    for question in paper.get("questions") or []:
        by_base.setdefault(_base(question["number"]), []).append(str(question["number"]))
    answers: dict = {}
    for question in paper.get("questions") or []:
        number = str(question["number"])
        if number in added:
            answers[number] = added[number]
            if added[number]["figures"] or added[number]["or_figures"]:
                done["figures"].append(number)
            continue
        answer = had.get(number)
        file = printed.get(_bare(number))
        if not file:
            if isinstance(answer, dict):
                answers[number] = answer
            continue
        # The file's lines are used only where they are the page's own words in order. A part with a
        # matrix or stacked maths ("rough"), or a block the file shares between two questions ("mixed"),
        # is PW AI's to read: where the reading is short of it, its page is read again (done["unread"]).
        rough, mixed = file["rough"], file["mixed"]
        if not isinstance(answer, dict) or not (str(answer.get("answer") or "").strip() or answer.get("points")):
            if mixed or any(rough.values()):
                if isinstance(answer, dict):
                    answers[number] = answer
                done["unread"][number] = file["page"]
                continue
            answers[number] = _file_answer(file)
            done["answers"].append(number)
            if file["figures"] or file["or_figures"]:
                done["figures"].append(number)
            continue
        answer = dict(answer)
        if mixed:
            answers[number] = answer
            continue
        if file["has_or"] and (file["or"] or file["or_answer"]):
            read_or = bool(answer.get("or_answer") or answer.get("or_points"))
            short = _left_out(file["or"], [answer.get("or_answer"), *(answer.get("or_points") or [])]) if read_or else 1.0
            if short > MISSING_SHARE and not rough["or"]:
                answer["or_points"] = list(file["or"])
                if not rough["answer"]:
                    answer["or_answer"] = _answer_text(file["or_answer"]) or str(answer.get("or_answer") or "")
                done["or_parts" if not read_or else "lines"].append(number)
            elif short > ROUGH_SHARE:
                done["unread"][number] = file["or_page"]
        short = _left_out(file["main"], [answer.get("answer"), *(answer.get("points") or [])]) if file["main"] else 0.0
        if short > MISSING_SHARE and not rough["main"]:
            answer["points"] = list(file["main"])
            if number not in done["lines"]:
                done["lines"].append(number)
        elif short > ROUGH_SHARE:
            done["unread"].setdefault(number, file["page"])
        if file["answer"] and not rough["answer"] and (
                not str(answer.get("answer") or "").strip()
                or _left_out(file["answer"], [answer.get("answer")]) > MISSING_SHARE):
            answer["answer"] = _answer_text(file["answer"])
        if (file["figures"] or file["or_figures"]) and not (answer.get("figures") or answer.get("or_figures")):
            answer["figures"] = [_ref(f) for f in file["figures"]]
            answer["or_figures"] = [_ref(f) for f in file["or_figures"]]
            answer["figure_after"], answer["or_figure_after"] = list(file["figure_after"]), list(file["or_figure_after"])
            done["figures"].append(number)
        labels = {_plain(label) for label in file["labels"]} - {""}
        if labels and (answer.get("figures") or answer.get("or_figures")):
            for name in ("points", "or_points"):
                kept = []
                for point in answer.get(name) or []:
                    before = str(point).split("\n")
                    lines = [line for line in before if _plain(line) not in labels]
                    if len(lines) != len(before) and number not in done["labels"]:
                        done["labels"].append(number)
                    if lines:
                        kept.append("\n".join(lines))
                answer[name] = kept
        answers[number] = answer
    answers.update({n: a for n, a in had.items() if n not in answers})
    # A question the reading holds in parts ("1 (a)", "1 (b)") stays as read; where its parts together
    # are short of what the file prints for it, its page is read again.
    for base, numbers in by_base.items():
        file = printed.get(base)
        if not file or file["mixed"] or (len(numbers) == 1 and _bare(numbers[0]) == base):
            continue
        held = [text for n in numbers for a in [answers.get(n)] if isinstance(a, dict)
                for text in (a.get("answer"), a.get("or_answer"), *(a.get("points") or []), *(a.get("or_points") or []))]
        if _left_out(file["main"] + file["or"] + file["answer"] + file["or_answer"], held) > ROUGH_SHARE:
            for n in numbers:
                done["unread"].setdefault(n, file["page"])
    if not answers:
        return paper, key, done
    base = key if isinstance(key, dict) else {"kind": "solutions", "code": str(paper.get("code") or ""), "file": "paper"}
    kind = base.get("kind") if base.get("kind") in ("solutions", "marking_scheme") else "solutions"
    return {**paper, "has_answers": True}, {**base, "kind": kind, "answers": answers}, done
