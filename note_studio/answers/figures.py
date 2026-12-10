"""Each diagram of the solved answer copy, as a picture for the Word file (stage "figures",
and "qc" for the drawing check).

For each FIGURE in COPY["figures"], in order, up to THREADS at a time:

    1 from the file   when its REF names an uploaded file (the question paper or the answer key):
                      the PDF page box is rendered at 220 dpi, or the Word file's picture is
                      taken by its number. Its colours and contents are preserved. If it cannot
                      be recovered, the copy leaves a labelled box and reports the problem.
    2 drawn by PW AI  when drawing is on: a short, fixed line-diagram style, the kind's rules, the
                      description and the exact labels. Each drawing is checked (kind "figure
                      check", the qc models): labels misspelled or missing, extra text, and for
                      ray and circuit diagrams whether the physics is right. Two tries, the second
                      told the first one's faults; the better usable drawing is kept.
   3 a box           what neither gives: a labelled box the team draws in. A map without a
                      source picture is a box with the places to mark.

Pictures are saved as <folder>/figures/<id>.png. <folder>/figures.json keeps each figure's
identity (what it asks for, the file it comes from, PROMPT_VERSION) with its result, so Try again
reuses the pictures already made: no calls, and no PW AI session when all are reused. A box is
worked out again each time (free, unless drawing is on: then PW AI tries once more).

A spent budget or a lost sign-in stops the run (re-raised); any other failure makes that one
figure a box. Threads run each figure through contextvars.copy_context().run, because
pw_access keeps the run's context in contextvars.
"""
from __future__ import annotations

import contextvars
import hashlib
import io
import json
import os
import re
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Callable

from ..typeset import ai
from .model import FIGURE_KINDS

PROMPT_VERSION = "answer-figures-v1"      # change it whenever a prompt below changes
THREADS = 3
DPI = 220
BORDER = 12                 # white pixels kept round a trimmed picture
MIN_SIDE = 60               # a picture smaller than this on a side is too small to print
MIN_INK = 0.002             # less ink than this share of the trimmed picture: almost blank
INK_LEVEL = 230             # grey levels darker than this are ink (after a grey paper is lifted to white)
MAX_SIDE = 2400             # longer pictures are scaled down (14 cm at over 400 dpi)
MAX_HEIGHT_CM = 9.0
WIDTH_CM = {"chemistry_structure": 5.0, "maths": 8.0, "graph": 9.0, "circuit": 9.0, "biology": 9.0,
            "apparatus": 9.0, "ray": 11.0, "other": 9.0, "map": 0.0}
MAX_PROMPT = 900            # the image route slows to a stop on long prompts
MAX_LABELS = 12
STOP_CODES = ("budget", "sign_in")
PCT = (60, 85)              # the progress the figures step reports, from start to end
FILES = {"paper": "question paper", "key": "answer key"}
MAP_WORDS = "Maps are marked by hand: the places are listed in the box."
OFF_WORDS = "Drawing by PW AI is off for this run, so the team draws it in the box."
UNCHECKED_WORDS = "PW AI could not check this drawing; look at its labels before printing."
_PDF_LOCK = threading.Lock()              # PyMuPDF must not run in two threads at once

STYLE = ("Clean black-and-white line diagram as in an NCERT textbook or a CBSE board answer. White background; "
         "thin even black lines; no shading, colour fills, 3D or photo look. Every label in clear upright "
         "sans-serif type, with a straight leader line touching its part. No title, caption, figure number or "
         "other text.")
HINTS = {
    "ray": "Obey the ray rules: arrows on every ray, the principal axis, F and 2F (lens) or P, F and C (mirror) "
           "marked, and the image drawn where the rays meet.",
    "circuit": "Standard symbols (cell or battery, plug key, ammeter (A), voltmeter (V), rheostat, resistor) "
               "joined by straight wires in a rectangular loop.",
    "graph": "Both axes labelled with the quantity and its unit.",
    "chemistry_structure": "Show every atom and every bond.",
}
FIX = " A first drawing had these faults; avoid them: "

CHECK = """You check a diagram drawn for a CBSE board answer copy before it is printed for students.
It should show: {description}
It should carry exactly these labels: {labels}.
Read every piece of text in the picture. In "misspelled" list each label written wrongly (what is written, \
and what it should be); in "missing" each expected label that is not there; in "extra" any other text: \
titles, numbers, captions, gibberish.
In "faults" list what is drawn wrongly: a part that is wrong or missing, a leader line that points at \
nothing, text that overlaps a line.{physics}
"usable" is true only when the diagram is clear, correct and fit to print for students."""
PHYSICS = {
    "ray": " Check the physics too: every ray obeys the ray rules for the mirror or lens (parallel to the axis "
           "then through F; through F then parallel; through the pole or optical centre as the rules say), every "
           "ray has an arrow, and the image is where the rays meet. Put each physics fault in \"faults\".",
    "circuit": " Check the physics too: every component is drawn with its standard symbol (cell or battery, plug "
               "key, ammeter (A) in series, voltmeter (V) across the part, rheostat, resistor) and the wires make "
               "one closed circuit. Put each physics fault in \"faults\".",
}


# --------------------------------------------------------------------------- pictures from the files
def crop_pdf(pdf: bytes, page: int, box: list, *, dpi: int = DPI) -> bytes | None:
    """Render the referenced PDF region as PNG. Page numbers start at 1 and box
    coordinates run from 0 to 1000 across the page."""
    try:
        x0, y0, x1, y1 = (float(v) for v in box)
        number = int(page)
    except (TypeError, ValueError):
        return None
    x0, x1 = sorted((x0, x1))
    y0, y1 = sorted((y0, y1))
    x0, y0 = max(0.0, x0), max(0.0, y0)
    x1, y1 = min(1000.0, x1), min(1000.0, y1)
    if x1 - x0 < 1 or y1 - y0 < 1:
        return None
    try:
        import pymupdf

        with _PDF_LOCK, pymupdf.open(stream=pdf, filetype="pdf") as document:
            if document.needs_pass or not 1 <= number <= len(document):
                return None
            sheet = document[number - 1]
            area = sheet.rect
            clip = pymupdf.Rect(area.x0 + area.width * x0 / 1000, area.y0 + area.height * y0 / 1000,
                                area.x0 + area.width * x1 / 1000, area.y0 + area.height * y1 / 1000)
            zoom = dpi / 72
            return sheet.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), clip=clip, alpha=False,
                                    annots=True).tobytes("png")
    except Exception:                       # noqa: BLE001 - any unreadable file is "not there"
        return None


def word_picture(source, index: int) -> bytes | None:
    """A Word file's picture by its number (from 1, in document order), or None."""
    try:
        wanted = int(index)
    except (TypeError, ValueError):
        return None
    for picture in getattr(source, "pictures", None) or []:
        if getattr(picture, "index", None) == wanted:
            return getattr(picture, "data", None) or None
    return None


def tidy_picture(data: bytes) -> bytes | None:
    """Any picture as a clean RGB PNG: on white, the white border trimmed to BORDER pixels.
    None when it is blank or almost blank, too small to print, or unreadable (EMF/WMF)."""
    return _tidy(data)[0]


def _tidy(data: bytes) -> tuple[bytes | None, str]:
    """(clean PNG, "") or (None, why in plain words: "is blank", "is too small to print", ...)."""
    from PIL import Image

    try:
        with Image.open(io.BytesIO(data)) as opened:
            opened.load()
            image = _on_white(opened)
    except Exception:                       # noqa: BLE001 - EMF/WMF, broken or unknown data
        return None, "could not be read (Word drawings such as EMF cannot be used)"
    gray = image.convert("L")
    paper = _median(gray)
    if 200 <= paper < 250:                  # a scan's grey paper: lift it to white, keep the ink
        image = image.point([min(255, round(v * 255 / paper)) for v in range(256)] * 3)
        gray = image.convert("L")
    mask = gray.point(lambda v: 255 if v < INK_LEVEL else 0)
    ink, box = mask.histogram()[255], mask.getbbox()
    if box is None or ink < 30:
        return None, "is blank"
    width, height = box[2] - box[0], box[3] - box[1]
    if ink < MIN_INK * width * height:
        return None, "is almost blank"
    if width < MIN_SIDE or height < MIN_SIDE:
        return None, "is too small to print"
    canvas = Image.new("RGB", (width + 2 * BORDER, height + 2 * BORDER), "white")
    canvas.paste(image.crop(box), (BORDER, BORDER))
    if max(canvas.size) > MAX_SIDE:
        scale = MAX_SIDE / max(canvas.size)
        canvas = canvas.resize((max(1, round(canvas.width * scale)), max(1, round(canvas.height * scale))),
                               Image.LANCZOS)
    out = io.BytesIO()
    canvas.save(out, format="PNG", optimize=True)
    return out.getvalue(), ""


def _on_white(image):
    """RGB, with any transparency flattened onto white."""
    from PIL import Image

    if image.mode in ("RGBA", "LA", "PA") or (image.mode == "P" and "transparency" in image.info):
        rgba = image.convert("RGBA")
        flat = Image.new("RGB", rgba.size, "white")
        flat.paste(rgba, mask=rgba.getchannel("A"))
        return flat
    return image.convert("RGB")


def _median(gray) -> int:
    counts = gray.histogram()
    half, seen = sum(counts) / 2, 0
    for value, count in enumerate(counts):
        seen += count
        if seen >= half:
            return value
    return 255


def _size(png: bytes) -> tuple[int, int]:
    from PIL import Image

    with Image.open(io.BytesIO(png)) as image:
        return image.size


def width_cm(kind: str, width: int = 0, height: int = 0) -> float:
    """How wide to print a picture of this kind (WIDTH_CM), narrowed so that it prints at most
    MAX_HEIGHT_CM tall. Without a size (a box) it is the kind's width; a map's is 0."""
    wide = float(WIDTH_CM.get(kind, WIDTH_CM["other"]))
    if wide and width > 0 and height > 0 and wide * height / width > MAX_HEIGHT_CM:
        wide = MAX_HEIGHT_CM * width / height
    return round(wide, 2)


# --------------------------------------------------------------------------- what PW AI is asked
def _kind(figure: dict) -> str:
    kind = str(figure.get("kind") or "other")
    return kind if kind in FIGURE_KINDS else "other"


def _labels(figure: dict) -> list[str]:
    """The labels to draw: cleaned, each once, at most MAX_LABELS and about 200 characters."""
    out: list[str] = []
    for label in figure.get("labels") or []:
        text = " ".join(str(label or "").split())
        if text and text not in out and len(out) < MAX_LABELS and sum(len(t) + 4 for t in out) + len(text) <= 200:
            out.append(text)
    return out


def _clip(text: str, room: int) -> str:
    """``text`` cut at a word to at most ``room`` characters."""
    if len(text) <= room:
        return text
    if room < 2:
        return ""
    cut = text[:room - 1].rsplit(" ", 1)[0].rstrip(" ,;:.")
    return cut + "…"


def drawing_prompt(figure: dict, faults: list[str] | None = None) -> str:
    """The image prompt: the fixed style, the kind's rules, the description, the exact labels and
    (on the second try) the first drawing's faults. Never longer than MAX_PROMPT characters."""
    labels = _labels(figure)
    head = STYLE + (" " + HINTS[_kind(figure)] if _kind(figure) in HINTS else "") + " Draw: "
    tail = (" Labels, spelled exactly, each once: " + ", ".join(f'"{l}"' for l in labels) + ".") if labels else ""
    description = " ".join(str(figure.get("description") or "").split())
    room = MAX_PROMPT - len(head) - len(tail) - 1   # 1: the full stop the description may need
    fixes = "; ".join(f for f in (faults or []) if f)
    wanted_fix = len(FIX) + min(len(fixes), 140) + 1 if fixes else 0
    first = min(len(description), 200, room)        # the description's start comes before the faults
    description = _clip(description, max(first, room - wanted_fix))
    if description and not description.endswith((".", "!", "?", "…")):
        description += "."
    fix = ""
    if fixes and room - len(description) - len(FIX) - 1 > 20:
        fix = FIX + _clip(fixes, min(140, room - len(description) - len(FIX) - 1)) + "."
    return (head + description + tail + fix)[:MAX_PROMPT]


def check_prompt(figure: dict) -> str:
    labels = _labels(figure)
    description = _clip(" ".join(str(figure.get("description") or "").split()), 600) or "a labelled diagram"
    return CHECK.format(description=description, labels=", ".join(f'"{l}"' for l in labels) or "(no labels)",
                        physics=PHYSICS.get(_kind(figure), ""))


def check_schema() -> dict:
    text = {"type": "string"}
    return {"type": "object", "properties": {
        "usable": {"type": "boolean"},
        "misspelled": {"type": "array", "items": {"type": "object", "properties": {"found": text, "expected": text}}},
        "missing": {"type": "array", "items": text},
        "extra": {"type": "array", "items": text},
        "faults": {"type": "array", "items": text}},
        "required": ["usable", "misspelled", "missing", "extra", "faults"]}


def _short(value, size: int = 60) -> str:
    return _clip(" ".join(str(value or "").split()), size)


def _issues(found: dict) -> list[str]:
    """A check's findings in plain words, one line each."""
    issues: list[str] = []
    for wrong in found.get("misspelled") or []:
        if isinstance(wrong, dict) and _short(wrong.get("found")):
            expected = _short(wrong.get("expected"))
            issues.append(f'"{_short(wrong.get("found"))}" should read "{expected}"' if expected
                          else f'"{_short(wrong.get("found"))}" is spelled wrongly')
        elif isinstance(wrong, str) and wrong.strip():
            issues.append(f"a label is spelled wrongly: {_short(wrong)}")
    issues += [f'label missing: "{_short(m)}"' for m in found.get("missing") or [] if _short(m)]
    issues += [f'extra text "{_short(t, 40)}"' for t in found.get("extra") or [] if _short(t)]
    issues += [_short(f, 160) for f in found.get("faults") or [] if _short(f)]
    return issues


# --------------------------------------------------------------------------- one figure
def _stops(exc: BaseException) -> bool:
    return getattr(exc, "code", "") in STOP_CODES


class _Paid:
    """The PW AI session, made at the first paid call and shared by the threads, and the error
    that stops every thread (a spent budget, a lost sign-in, a session that cannot be made)."""

    def __init__(self, get_session: Callable[[], object]):
        self._get = get_session
        self._lock = threading.Lock()
        self.session = None
        self.start = 0                      # session.calls made before this step
        self.stopped: BaseException | None = None

    def get(self):
        if self.stopped is not None:
            raise self.stopped
        with self._lock:
            if self.session is None:
                try:
                    self.session = self._get()
                except Exception as exc:
                    self.stopped = exc
                    raise
                self.start = len(getattr(self.session, "calls", None) or [])
        return self.session

    def stop(self, exc: BaseException) -> None:
        if self.stopped is None:
            self.stopped = exc


def _result(ident: str, source: str, kind: str, problems: list[str], picture: bytes | None = None) -> dict:
    return {"id": ident, "source": source, "path": "",
            "width_cm": width_cm(kind, *_size(picture)) if picture else width_cm(kind),
            "problems": [p for p in problems if p], "cost_inr": 0.0}


def _from_file(ref: dict, sources: dict) -> tuple[bytes | None, str]:
    """Read a source picture without changing the drawing, colour or framing."""
    from PIL import Image

    role = str(ref.get("file") or "")
    label = FILES.get(role, "uploaded file")
    source = sources.get(role) if role in FILES else None
    if source is None:
        return None, f"It points to the {label}, which was not uploaded."
    kind = str(getattr(source, "kind", "") or "")
    if ref.get("image") not in (None, ""):
        where = f"Picture {ref.get('image')} of the {label}"
        data = word_picture(source, ref["image"]) if kind != "pdf" else None
        if data is None:
            return None, f"{where} was not found."
    elif ref.get("page") not in (None, "") and ref.get("box"):
        where = f"The diagram on page {ref.get('page')} of the {label}"
        data = crop_pdf(getattr(source, "data", b"") or b"", ref["page"], ref["box"]) if kind != "docx" else None
        if data is None:
            return None, f"{where} could not be cut out."
    else:
        return None, f"Where the diagram is in the {label} is not clear."
    try:
        with Image.open(io.BytesIO(data)) as image:
            image.load()
            if image.format == "PNG":
                if kind == "pdf" and all(low == high == 255 for low, high in image.getextrema()):
                    return None, f"{where} is blank."
                return data, ""
            # Keep the source pixel dimensions, colours and transparency in the picture cache.
            out = io.BytesIO()
            mode = "RGBA" if "A" in image.getbands() or "transparency" in image.info else "RGB"
            image.convert(mode).save(out, format="PNG")
            return out.getvalue(), ""
    except (OSError, ValueError):
        return None, f"{where} could not be read."


def _check(figure: dict, picture: bytes, models: dict, paid: _Paid, used: dict) -> tuple[bool, list[str], bool]:
    """(usable, problems, checked) for one drawing."""
    session = paid.get()
    try:
        found = session.json("figure check", list(models.get("qc") or []), check_prompt(figure),
                             [ai.image_part(picture, "image/png"), {"text": "Check this picture."}],
                             check_schema(), max_tokens=4000)
    except ai.AIError as exc:
        if _stops(exc):
            paid.stop(exc)
            raise
        return True, [UNCHECKED_WORDS], False
    used["figure check"] += 1
    return found.get("usable") is not False, _issues(found if isinstance(found, dict) else {}), True


def _draw(figure: dict, models: dict, paid: _Paid, used: dict) -> tuple[bytes | None, list[str]]:
    """(the better usable drawing of two tries, its problems), or (None, why it is a box)."""
    tries: list[tuple[bytes, bool, list[str]]] = []
    errors: list[str] = []
    faults: list[str] = []
    for _attempt in range(2):
        session = paid.get()
        try:
            drawn = session.image(list(models.get("figures") or []), drawing_prompt(figure, faults))
        except ai.AIError as exc:
            if _stops(exc):
                paid.stop(exc)
                raise
            errors.append(str(exc))
            continue
        used["figure"] += 1
        picture = tidy_picture(drawn)
        if picture is None:
            errors.append("the picture came back empty")
            continue
        usable, issues, checked = _check(figure, picture, models, paid, used)
        tries.append((picture, usable, issues))
        if not checked or (usable and not issues):
            break
        faults = issues or ["it was not clear or correct enough to print"]
    kept = [t for t in tries if t[1]]
    if kept:
        best = min(kept, key=lambda t: len(t[2]))           # the first of equals
        return best[0], best[2]
    if tries:
        fewest = min(tries, key=lambda t: len(t[2]))
        lead = "PW AI drew it twice, but neither drawing was" if len(tries) == 2 else \
            "PW AI drew it, but the drawing was not"
        detail = "; ".join(fewest[2]) or "PW AI judged it not clear or correct enough"
        return None, [f"{lead} fit to print: {detail}."]
    return None, [f"PW AI could not draw it: {errors[-1] if errors else 'no picture came back'}."]


def _make(ident: str, figure: dict, sources: dict, draw: bool, models: dict,
          paid: _Paid) -> tuple[dict, bytes | None, dict]:
    """(FIGURE_RESULT without its path, the picture or None, paid calls by kind) for one figure."""
    used = {"figure": 0, "figure check": 0}
    kind = _kind(figure)
    try:
        ref = figure.get("ref")
        if isinstance(ref, dict) and ref:
            picture, why = _from_file(ref, sources)
            if picture:
                return _result(ident, "file", kind, [], picture), picture, used
            return _result(ident, "box", kind, [why]), None, used
        if kind == "map":
            return _result(ident, "box", kind, [MAP_WORDS]), None, used
        if not draw:
            return _result(ident, "box", kind, [OFF_WORDS]), None, used
        picture, more = _draw(figure, models, paid, used)
        if picture:
            return _result(ident, "ai", kind, more, picture), picture, used
        return _result(ident, "box", kind, more), None, used
    except Exception as exc:                # noqa: BLE001 - one figure never fails the run
        if exc is paid.stopped or _stops(exc):
            raise
        why = f"PW AI could not draw it: {exc}." if isinstance(exc, ai.AIError) else \
            f"It could not be made ({type(exc).__name__}), so the team draws it in the box."
        return _result(ident, "box", kind, [why]), None, used


# --------------------------------------------------------------------------- all figures
def identity(figure: dict, sources: dict) -> str:
    """What a figure's picture depends on: its kind, description, labels, REF, the referenced
    file's sha256 and PROMPT_VERSION. A saved picture is reused only while this is unchanged."""
    ref = figure.get("ref") if isinstance(figure.get("ref"), dict) else None
    source = sources.get(str(ref.get("file") or "")) if ref else None
    blob = {"kind": _kind(figure), "description": str(figure.get("description") or ""),
            "labels": [str(label) for label in figure.get("labels") or []], "ref": ref,
            "source": str(getattr(source, "sha256", "") or "") if source is not None else "",
            "version": PROMPT_VERSION}
    if ref:
        blob["preserve_source"] = True       # rebuild figures cached with a cleaned-up source image
    return hashlib.sha256(json.dumps(blob, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")).hexdigest()


def _picture_path(store: Path, ident: str) -> Path:
    name = re.sub(r"[^A-Za-z0-9_-]+", "_", ident)[:60] or "figure"
    if name != ident:
        name += "-" + hashlib.sha256(ident.encode("utf-8")).hexdigest()[:8]
    return store / f"{name}.png"


def _load(folder: Path) -> dict:
    try:
        saved = json.loads((folder / "figures.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return saved if isinstance(saved, dict) else {}


def _save(folder: Path, record: dict) -> None:
    target = folder / "figures.json"
    temporary = target.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(temporary, target)


def _share_cost(paid: _Paid, results: dict, used: dict) -> None:
    """Each figure's share of what this step's calls cost (session.calls: [kind, model, INR]):
    the step's total by kind, split over the calls each figure made."""
    calls = getattr(paid.session, "calls", None) if paid.session is not None else None
    if not isinstance(calls, list):
        return
    totals: dict[str, float] = {}
    for entry in calls[paid.start:]:
        try:
            kind, cost = str(entry[0]), float(entry[2])
        except (TypeError, ValueError, IndexError):
            continue
        totals[kind] = totals.get(kind, 0.0) + cost
    made = {kind: sum(u.get(kind, 0) for u in used.values()) for kind in ("figure", "figure check")}
    for ident, counts in used.items():
        share = sum(counts.get(kind, 0) * totals.get(kind, 0.0) / made[kind] for kind in made if made[kind])
        if ident in results:
            results[ident]["cost_inr"] = round(share, 4)


def _how(result: dict, figure: dict) -> str:
    if result["source"] == "file":
        return f"taken from the {FILES.get(str((figure.get('ref') or {}).get('file') or ''), 'uploaded file')}"
    return "drawn by PW AI" if result["source"] == "ai" else "left as a box for the team"


def resolve(get_session: Callable[[], object], models: dict, copy: dict, sources: dict, *, draw: bool,
            folder: Path, say: Callable[[str, int | None], None]) -> dict[str, dict]:
    """A FIGURE_RESULT for every figure of the copy, by id, in the copy's order (see the module's
    steps). ``get_session()`` gives the PW AI session and is called only when a call is paid for;
    ``models`` is {"figures": [image models], "qc": [text models]}; ``sources`` is {"paper": Source,
    "key": Source or None}. Raises the AIError of a spent budget or a lost sign-in."""
    figures = {str(k): (v if isinstance(v, dict) else {}) for k, v in (copy.get("figures") or {}).items()}
    if not figures:
        return {}
    folder = Path(folder)
    store = folder / "figures"
    store.mkdir(parents=True, exist_ok=True)
    saved = _load(folder)
    keys = {ident: identity(figure, sources) for ident, figure in figures.items()}
    done: dict[str, dict] = {}
    record: dict[str, dict] = {}
    for ident in figures:
        old = saved.get(ident) if isinstance(saved.get(ident), dict) else {}
        result = old.get("result") if isinstance(old.get("result"), dict) else {}
        path = _picture_path(store, ident)
        if old.get("identity") == keys[ident] and result.get("source") in ("file", "ai") and path.is_file():
            done[ident] = {**result, "id": ident, "path": str(path), "cost_inr": 0.0}
            record[ident] = {"identity": keys[ident], "result": done[ident]}
    if done:
        say(f"Reusing {len(done)} diagram{'s' if len(done) != 1 else ''} from the previous attempt", PCT[0])
    todo = [ident for ident in figures if ident not in done]
    if not todo:
        _save(folder, record)
        return {ident: done[ident] for ident in figures}
    say(f"Making {len(todo)} diagram{'s' if len(todo) != 1 else ''}: from the uploaded files where they have "
        + ("them, else drawn by PW AI" if draw else "them, else left as boxes for the team"), PCT[0])
    paid = _Paid(get_session)
    used: dict[str, dict] = {}
    stopped: BaseException | None = None
    try:
        with ThreadPoolExecutor(max_workers=min(THREADS, len(todo)), thread_name_prefix="answer-figure") as pool:
            futures = {pool.submit(contextvars.copy_context().run, _make, ident, figures[ident], sources, draw,
                                   models, paid): ident for ident in todo}
            for future in as_completed(futures):
                ident = futures[future]
                if future.cancelled():
                    continue
                try:
                    result, picture, counts = future.result()
                except Exception as exc:    # noqa: BLE001 - sorted below
                    if exc is paid.stopped or _stops(exc):
                        if stopped is None:
                            stopped = exc
                            paid.stop(exc)
                            for other in futures:
                                other.cancel()
                        continue
                    result, picture, counts = _result(ident, "box", _kind(figures[ident]), [
                        f"It could not be made ({type(exc).__name__}), so the team draws it in the box."]), None, {}
                if picture:
                    path = _picture_path(store, ident)
                    path.write_bytes(picture)
                    result["path"] = str(path)
                done[ident], used[ident] = result, counts
                record[ident] = {"identity": keys[ident], "result": result}
                finished = sum(1 for i in todo if i in done)
                question = str(figures[ident].get("question") or "").strip()
                say(f"Diagram {finished} of {len(todo)}{f' (Q{question})' if question else ''}: "
                    f"{_how(result, figures[ident])}", PCT[0] + round((PCT[1] - PCT[0]) * finished / len(todo)))
    finally:
        _share_cost(paid, done, used)
        _save(folder, record)
    if stopped is not None:
        raise stopped
    return {ident: done[ident] for ident in figures}
