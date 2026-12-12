"""Read a Google Doc with tabs literally: every tab becomes one locked source.

The same contract as word_source: AI may choose appearance (word_source.style),
never content. Every paragraph, list item, table cell and image of a tab is kept
in reading order. A tab holding something that cannot be carried over exactly
(a drawing, footnotes, an equation that cannot be read) fails before any AI call is billed.

Equations (7 Dec 2026): the Docs API gives no equation's content, so a tab with
equations is read again from its own Word export (word_details), whose equations
come in the same order. Each becomes its exact characters, with real subscripts
and superscripts; no space is added. A fraction is written on one line, a/b, and a
root as √x, with brackets only where a part has more than one term.
Left out, with a note: a picture Google has no image for (the source shows an
empty box there; its Word export must show the same) and a drawing that is only a
line (one side at most LINE_PT).

A tab's doc is word_source's shape ({"title", "preserve_source", "blocks"}), with
three additions the Google Doc writer uses:

- source_text blocks keep "spans" (bold/italic/underline/link runs, UTF-16
  offsets into "text") and, for a list item, "list" {id, level, numbered};
  an equation's subscripts and superscripts are "scripts" [[start, end, kind]]
  (source_box "part_scripts", source_table "cell_scripts"), only when there are some;
- source_panel blocks keep the image's "object_id", so the writer can insert
  the same picture again from the source document;
- source_table blocks keep "merges" [[row, column, row_span, column_span]].
"""
from __future__ import annotations

import copy
import hashlib
import io
import json
import re
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Callable

from . import source

REVISION = "gdoc-literal-reference-v1"
NUMBERED = {"DECIMAL", "ZERO_DECIMAL", "UPPER_ALPHA", "ALPHA", "UPPER_ROMAN", "ROMAN"}
HEADING_ROLES = {"TITLE": "section", "HEADING_1": "section", "HEADING_2": "section",
                 "SUBTITLE": "subsection", "HEADING_3": "subsection", "HEADING_4": "subsection",
                 "HEADING_5": "subsection", "HEADING_6": "subsection"}
BULLET = "• "
TEXT_WIDTH_PT = 530.48          # the B.Sc. text width; a wider picture is shown at this width


def u16(text: str) -> int:
    """Google Docs indexes count UTF-16 code units."""
    return len(text.encode("utf-16-le")) // 2


def fetch(docs, document_id: str) -> dict:
    """The whole document with every tab's content (one read request)."""
    return docs.documents().get(documentId=document_id, includeTabsContent=True).execute()


def all_tabs(document: dict) -> list[dict]:
    """Every tab in reading order, child tabs right after their parent."""
    found: list[dict] = []

    def walk(tabs, depth: int, parent: str) -> None:
        for tab in tabs or []:
            props = tab.get("tabProperties") or {}
            tab_id = props.get("tabId", "")
            found.append({"tab_id": tab_id, "title": (props.get("title") or "").strip() or f"Tab {len(found) + 1}",
                          "depth": depth, "parent": parent, "document_tab": tab.get("documentTab") or {}})
            walk(tab.get("childTabs"), depth + 1, tab_id)

    walk(document.get("tabs"), 0, "")
    return found


CODE_BLOCK_MARK = ""   # Google Docs' hidden start/end of a code block: not text, and Docs refuses to insert it


def _clean(text: str) -> str:
    """Line breaks inside a paragraph become spaces, and a code block's hidden marker goes;
    nothing else changes."""
    return text.replace("\n", " ").replace("\x0b", " ").replace("\r", " ").replace(CODE_BLOCK_MARK, "")


# ------------------------------------------------------------------ equations (the tab's Word export)
_M = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"
_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
_A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
_GROUPS = {"oMath", "e", "num", "den", "sub", "sup", "deg", "fName", "box", "lim"}
_TERM_BREAKS = set("+-−±∓×·÷=<>≤≥≈≠~∼/ ")
LINE_PT = 6.0                   # maximum height of a horizontal divider
SUB, SUP = "SUBSCRIPT", "SUPERSCRIPT"


class EquationError(ValueError):
    """An equation built in a way that cannot be written as text exactly."""


def _val(parent: ET.Element | None, name: str, default: str) -> str:
    found = parent.find(_M + name) if parent is not None else None
    return default if found is None else found.get(_M + "val", default)


def _join(parts: list[list]) -> list:
    return [piece for part in parts for piece in part]


def _plain(pieces: list) -> str:
    return "".join(text for text, _kind in pieces)


def _bracketed(pieces: list, kind: str | None) -> list:
    """A fraction's or root's part in brackets when it has more than one term ("O+4M+P", "2DS/H")."""
    text = _plain(pieces)
    if len(text) > 1 and any(ch in _TERM_BREAKS for ch in text):
        return [("(", kind), *pieces, (")", kind)]
    return pieces


def _math(element: ET.Element, kind: str | None) -> list:
    """[(text, kind)] for one OMML element; kind is None, SUB or SUP (a script inside a script keeps the outer)."""
    tag = element.tag
    if tag == _M + "r" or tag == _W + "r":
        return [(t.text or "", kind) for t in element if t.tag in (_M + "t", _W + "t")]
    if not tag.startswith(_M):
        return []                              # Word run properties, bookmarks: no text
    name = tag[len(_M):]
    if name.endswith("Pr") or name in ("ctrlPr",):
        return []

    def part(child: str, inner: str | None = None) -> list:
        found = element.find(_M + child)
        return [] if found is None else _join([_math(c, inner if inner is not None else kind) for c in found])

    if name in _GROUPS:
        return _join([_math(child, kind) for child in element])
    if name == "sSub":
        return part("e") + part("sub", kind or SUB)
    if name == "sSup":
        return part("e") + part("sup", kind or SUP)
    if name == "sSubSup":
        return part("e") + part("sub", kind or SUB) + part("sup", kind or SUP)
    if name == "f":
        if _val(element.find(_M + "fPr"), "type", "bar") == "noBar":
            raise EquationError("a stacked pair without a fraction line")
        return _bracketed(part("num"), kind) + [("/", kind)] + _bracketed(part("den"), kind)
    if name == "rad":
        props = element.find(_M + "radPr")
        hide = props.find(_M + "degHide") if props is not None else None
        hidden = hide is not None and hide.get(_M + "val", "1") in ("1", "on", "true")
        degree = [] if hidden else part("deg", kind or SUP)
        return degree + [("√", kind)] + _bracketed(part("e"), kind)
    if name == "d":
        props = element.find(_M + "dPr")
        begin, end = _val(props, "begChr", "("), _val(props, "endChr", ")")
        separator = _val(props, "sepChr", "|")
        inner: list = []
        for n, child in enumerate(element.findall(_M + "e")):
            if n:
                inner.append((separator, kind))
            inner += _math(child, kind)
        return [(begin, kind), *inner, (end, kind)]
    if name == "nary":
        sign = _val(element.find(_M + "naryPr"), "chr", "∫")
        return [(sign, kind)] + part("sub", kind or SUB) + part("sup", kind or SUP) + part("e")
    if name == "func":
        return part("fName") + part("e")
    if name == "acc":
        return part("e") + [(_val(element.find(_M + "accPr"), "chr", "̂"), kind)]
    raise EquationError(f"an equation part ({name})")


def equation(element: ET.Element) -> tuple[str, list]:
    """One OMML equation -> (its characters, [[start, end, SUB|SUP]] in UTF-16 units)."""
    text, scripts = "", []
    for piece, kind in _math(element, None):
        if not piece:
            continue
        start = u16(text)
        text += piece
        if kind:
            if scripts and scripts[-1][1] == start and scripts[-1][2] == kind:
                scripts[-1][1] = u16(text)
            else:
                scripts.append([start, u16(text), kind])
    return text, scripts


def word_details(data: bytes) -> dict:
    """From a tab's Word export: its equations in order, and the count of transparent image placeholders."""
    from PIL import Image

    with zipfile.ZipFile(io.BytesIO(data)) as package:
        root = ET.fromstring(package.read("word/document.xml"))
        blips = list(root.iter(_A + "blip"))
        links = {r.get("Id"): r.get("Target") for r in ET.fromstring(package.read("word/_rels/document.xml.rels"))} \
            if blips else {}
        blank = 0
        for blip in blips:
            target = links.get(blip.get(_R + "embed"), "")
            try:
                with Image.open(io.BytesIO(package.read("word/" + target))) as im:
                    blank += im.size == (1, 1) and im.convert("RGBA").getpixel((0, 0))[3] == 0
            except (KeyError, OSError):
                continue
    found = []
    for element in root.iter(_M + "oMath"):
        try:
            found.append(equation(element))
        except EquationError as exc:
            found.append(exc)
    return {"equations": found, "blank_pictures": blank}


def needs_word_export(tab: dict) -> bool:
    """Whether the tab has equations, or pictures Google has no image for (checked against its Word export)."""
    content = tab["document_tab"]

    def has_equation(items) -> bool:
        for element in items or []:
            if any("equation" in e for e in (element.get("paragraph") or {}).get("elements") or []):
                return True
            for row in (element.get("table") or {}).get("tableRows") or []:
                if any(has_equation(c.get("content")) for c in row.get("tableCells") or []):
                    return True
        return False

    def no_picture(holder: dict, key: str) -> bool:
        embedded = (holder.get(key) or {}).get("embeddedObject") or {}
        return not (embedded.get("imageProperties") or {}).get("contentUri") and \
            embedded.get("embeddedDrawingProperties") is None and not embedded.get("linkedContentReference")

    return has_equation((content.get("body") or {}).get("content")) or \
        any(no_picture(h, "inlineObjectProperties") for h in (content.get("inlineObjects") or {}).values()) or \
        any(no_picture(h, "positionedObjectProperties") for h in (content.get("positionedObjects") or {}).values())


class _Reader:
    def __init__(self, tab: dict, folder: Path, fetch_image: Callable[[str], bytes],
                 equations: list | None = None, blank_pictures: int = 0):
        self.tab = tab
        self.content = tab["document_tab"]
        self.folder = folder
        self.fetch_image = fetch_image
        self.inline = self.content.get("inlineObjects") or {}
        self.positioned = self.content.get("positionedObjects") or {}
        self.lists = self.content.get("lists") or {}
        self.blocks: list[dict] = []
        self.units: list[dict] = []
        self.counts = {"paragraphs": 0, "list_items": 0, "tables": 0, "boxes": 0, "images": 0}
        self.attention: list[str] = []
        self.equations = list(equations) if equations is not None else None
        self.blank_pictures = blank_pictures
        self.left_out = {"empty pictures": 0, "line drawings": 0}

    # ------------------------------------------------------------- output
    def add(self, block: dict, texts: list[str], **extra) -> None:
        sid = f"g{len(self.units) + 1:05d}"
        block["source_id"] = sid
        self.blocks.append(block)
        self.units.append({"id": sid, "texts": [source.normal(t) for t in texts if source.normal(t)],
                           "render": copy.deepcopy(block), **extra})

    def fail(self, what: str) -> None:
        raise source.SourceError(f"Tab “{self.tab['title']}” contains {what}, which cannot be copied "
                                 "exactly into the new notes. Replace it with text or a picture, then try again.")

    # ------------------------------------------------------------- pieces
    def image(self, object_id: str, positioned: bool) -> None:
        holder = (self.positioned if positioned else self.inline).get(object_id) or {}
        props = holder.get("positionedObjectProperties" if positioned else "inlineObjectProperties") or {}
        embedded = props.get("embeddedObject") or {}
        picture = embedded.get("imageProperties") or {}
        uri = picture.get("contentUri") or ""
        if not uri:
            size = embedded.get("size") or {}
            width, height = [float((size.get(k) or {}).get("magnitude") or 0) for k in ("width", "height")]
            labelled = embedded.get("title") or embedded.get("description")
            if embedded.get("embeddedDrawingProperties") is not None:
                if not labelled and 0 < height <= LINE_PT and width >= 20 * height:
                    self.left_out["line drawings"] += 1
                    return
                self.fail("a Google Drawing")
            if embedded.get("linkedContentReference"):
                self.fail("a linked chart")
            if self.blank_pictures > 0 and "imageProperties" in embedded and not labelled:
                self.blank_pictures -= 1
                self.left_out["empty pictures"] += 1
                return
            self.fail("an object without a readable picture")
        data = self.fetch_image(uri)
        if not data:
            self.fail("a picture that could not be downloaded")
        from PIL import Image
        import io

        with Image.open(io.BytesIO(data)) as im:
            pixel_w, pixel_h = im.size
            suffix = ".png" if (im.format or "").upper() == "PNG" else ".jpg" if (im.format or "").upper() == "JPEG" \
                else ".gif" if (im.format or "").upper() == "GIF" else ".png"
        size = embedded.get("size") or {}
        width = float(((size.get("width") or {}).get("magnitude")) or pixel_w * 0.75)
        height = float(((size.get("height") or {}).get("magnitude")) or pixel_h * 0.75)
        if width <= 0 or height <= 0:
            width, height = pixel_w * 0.75, pixel_h * 0.75
        self.counts["images"] += 1
        filename = f"gdoc-image-{self.counts['images']:04d}{suffix}"
        (self.folder / filename).write_bytes(data)
        digest = hashlib.sha256(data).hexdigest()
        self.add({"kind": "source_panel", "image": filename, "width_pt": round(width, 2), "height_pt": round(height, 2),
                  "center": True, "object_id": object_id, "positioned": positioned},
                 [], image=filename, sha256=digest, object_id=object_id)

    def runs(self, paragraph: dict) -> list:
        """The paragraph's pieces in order: ("text", text, style), ("math", text, scripts) or ("image", object id)."""
        pieces = []
        for element in paragraph.get("elements") or []:
            if "textRun" in element:
                run = element["textRun"]
                pieces.append(("text", _clean(run.get("content") or ""), run.get("textStyle") or {}))
            elif "inlineObjectElement" in element:
                pieces.append(("image", element["inlineObjectElement"].get("inlineObjectId", "")))
            elif "equation" in element:
                if not self.equations:
                    self.fail("an equation")
                found = self.equations.pop(0)
                if isinstance(found, EquationError):
                    self.fail(str(found))
                if not found[0].strip():
                    self.fail("an equation without readable characters")
                pieces.append(("math", found[0], found[1]))
            elif "footnoteReference" in element:
                self.fail("a footnote")
            elif "person" in element:
                props = element["person"].get("personProperties") or {}
                pieces.append(("text", props.get("name") or props.get("email") or "", {}))
            elif "richLink" in element:
                props = element["richLink"].get("richLinkProperties") or {}
                pieces.append(("text", props.get("title") or props.get("uri") or "",
                               {"link": {"url": props.get("uri")}} if props.get("uri") else {}))
            elif "dateElement" in element:
                props = element["dateElement"].get("dateElementProperties") or {}
                text = props.get("displayText") or (element["dateElement"].get("textStyle") or {}).get("displayText") or ""
                if not text:
                    self.fail("a date chip")
                pieces.append(("text", text, {}))
            # autoText (page numbers), page/column breaks and horizontal rules are page furniture.
        return pieces

    def list_info(self, paragraph: dict) -> dict | None:
        bullet = paragraph.get("bullet")
        if not bullet:
            return None
        list_id = bullet.get("listId", "")
        level = int(bullet.get("nestingLevel") or 0)
        levels = ((self.lists.get(list_id) or {}).get("listProperties") or {}).get("nestingLevels") or []
        glyph = (levels[level] if level < len(levels) else {}) if levels else {}
        numbered = (glyph.get("glyphType") or "") in NUMBERED
        return {"id": list_id, "level": min(level, 8), "numbered": numbered}

    def role(self, paragraph: dict, text: str, spans_all_bold: bool, size: float, is_list: bool) -> str:
        named = (paragraph.get("paragraphStyle") or {}).get("namedStyleType") or "NORMAL_TEXT"
        role = "paragraph" if is_list else HEADING_ROLES.get(named, "paragraph")
        if role == "paragraph" and not is_list and spans_all_bold and u16(text) <= 90 \
                and not re.search(r"[.;,]$", text.strip()):
            role = "section" if size >= 15 else "subsection"
        if role != "paragraph" and not self.blocks:
            role = "title"
        return role

    def paragraph(self, paragraph: dict, *, in_cell: bool = False) -> list[tuple[str, list]]:
        """Add the paragraph's blocks (or, inside a data table, return its text lines)."""
        for object_id in paragraph.get("positionedObjectIds") or []:
            if in_cell:
                self.fail("a picture inside a table")
            self.image(object_id, positioned=True)
        lines: list[tuple[str, list]] = []
        text, spans, scripts, sizes, bold_chars, letters = "", [], [], [], 0, 0
        info = self.list_info(paragraph)

        def flush() -> None:
            nonlocal text, spans, scripts, sizes, bold_chars, letters
            body = text.strip()
            if body:
                lead = u16(text) - u16(text.lstrip())
                length = u16(body)
                trimmed = _trim_runs(spans, lead, length)
                trimmed_scripts = _trim_runs(scripts, lead, length)
                if in_cell:
                    prefix = BULLET if info else ""
                    offset = u16(prefix)
                    lines.append((prefix + body, [[s + offset, e + offset, st] for s, e, st in trimmed_scripts]))
                else:
                    size = max(sizes) if sizes else 11.0
                    role = self.role(paragraph, body, letters > 0 and bold_chars == letters, size, info is not None)
                    block = {"kind": "source_text", "role": role, "text": body, "parts": [body], "spans": trimmed}
                    if trimmed_scripts:
                        block["scripts"] = trimmed_scripts
                    if info:
                        block["list"] = info
                        self.counts["list_items"] += 1
                    else:
                        self.counts["paragraphs"] += 1
                    self.add(block, [body])
            text, spans, scripts, sizes, bold_chars, letters = "", [], [], [], 0, 0

        for piece in self.runs(paragraph):
            if piece[0] == "image":
                if in_cell:
                    self.fail("a picture inside a table")
                flush()
                self.image(piece[1], positioned=False)
                continue
            kind, chunk, formatting = piece
            if not chunk:
                continue
            start = u16(text)
            text += chunk
            visible = sum(1 for ch in chunk if not ch.isspace())
            letters += visible
            if kind == "math":
                scripts.extend([start + s, start + e, st] for s, e, st in formatting)
                continue
            style = formatting
            end = u16(text)
            marks = {k: True for k in ("bold", "italic", "underline") if style.get(k)}
            url = (style.get("link") or {}).get("url")
            if url:
                marks["link"] = url
            if marks:
                spans.append([start, end, marks])
            if (style.get("fontSize") or {}).get("magnitude"):
                sizes.append(float(style["fontSize"]["magnitude"]))
            if style.get("bold"):
                bold_chars += visible
        flush()
        return lines

    def cell_lines(self, cell: dict) -> list[tuple[str, list]]:
        lines: list[tuple[str, list]] = []
        for element in cell.get("content") or []:
            if "paragraph" in element:
                lines.extend(self.paragraph(element["paragraph"], in_cell=True))
            elif "table" in element:
                self.fail("a table inside a table")
        return lines

    def table(self, table: dict) -> None:
        rows = table.get("tableRows") or []
        cells = [row.get("tableCells") or [] for row in rows]
        has_media = any(
            "table" in element or (element.get("paragraph") or {}).get("positionedObjectIds") or
            any("inlineObjectElement" in e for e in (element.get("paragraph") or {}).get("elements") or [])
            for row in cells for cell in row for element in cell.get("content") or [])
        if has_media:
            # A layout table (a picture beside its text): its content is kept, in reading order.
            self.attention.append(f"A layout table in “{self.tab['title']}” was laid out as running text "
                                  "and pictures, in the same order.")
            for row in cells:
                for cell in row:
                    self.walk(cell.get("content") or [])
            return
        grid = [[self.cell_lines(cell) for cell in row] for row in cells]
        if not any(line for row in grid for cell in row for line in cell):
            return
        if len(grid) == 1 and len(grid[0]) == 1:
            parts, part_scripts = map(list, zip(*grid[0][0]))
            self.counts["boxes"] += 1
            block = {"kind": "source_box", "style": "note", "title": "", "parts": parts, "from_table": True}
            if any(part_scripts):
                block["part_scripts"] = part_scripts
            self.add(block, parts)
            return
        width = max(len(row) for row in grid)
        text_rows, cell_scripts = [], []
        for row in grid:
            texts, scripts = [], []
            for lines in row:
                texts.append("\n".join(line for line, _ in lines))
                cell_runs, offset = [], 0
                for line, runs in lines:
                    cell_runs.extend([s + offset, e + offset, st] for s, e, st in runs)
                    offset += u16(line) + 1
                scripts.append(cell_runs)
            text_rows.append(texts + [""] * (width - len(row)))
            cell_scripts.append(scripts + [[] for _ in range(width - len(row))])
        merges = []
        for r, row in enumerate(cells):
            for c, cell in enumerate(row):
                style = cell.get("tableCellStyle") or {}
                rs, cs = int(style.get("rowSpan") or 1), int(style.get("columnSpan") or 1)
                if rs > 1 or cs > 1:
                    merges.append([r, c, rs, cs])
        self.counts["tables"] += 1
        block = {"kind": "source_table", "style": "ruled", "columns": text_rows[0], "rows": text_rows[1:],
                 "merges": merges}
        if any(any(row) for row in cell_scripts):
            block["cell_scripts"] = cell_scripts
        self.add(block, [line for row in text_rows for cell in row for line in cell.split("\n")])

    def walk(self, content: list) -> None:
        for element in content:
            if "paragraph" in element:
                self.paragraph(element["paragraph"])
            elif "table" in element:
                self.table(element["table"])
            # sectionBreak and tableOfContents are page furniture.


def _identity(blocks: list[dict], units: list[dict]) -> str:
    """The tab's content hash: text, structure and picture bytes (not the short-lived picture links)."""
    shape = [{k: v for k, v in b.items() if k not in ("source_id",)} for b in blocks]
    pictures = [u.get("sha256", "") for u in units]
    return hashlib.sha256(json.dumps([shape, pictures], ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def _trim_runs(runs: list, lead: int, length: int) -> list:
    trimmed = [[max(0, s - lead), min(length, e - lead), style] for s, e, style in runs]
    return [r for r in trimmed if r[1] > r[0]]


def extract(tab: dict, folder: Path, fetch_image: Callable[[str], bytes], *,
            equations: list | None = None, blank_pictures: int = 0) -> tuple[dict, dict]:
    """One tab -> (doc, manifest) in word_source's shape."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    reader = _Reader(tab, folder, fetch_image, equations, blank_pictures)
    if (tab["document_tab"].get("footnotes") or {}):
        reader.fail("footnotes")
    reader.walk(((tab["document_tab"].get("body") or {}).get("content")) or [])
    if reader.equations:
        raise source.SourceError(f"Tab “{tab['title']}” did not match the equation count in its Word export. Try again.")
    if reader.left_out["empty pictures"] and reader.blank_pictures > reader.left_out["line drawings"]:
        raise source.SourceError(f"Tab “{tab['title']}” did not match the empty picture count in its Word export. Try again.")
    for kind, count in reader.left_out.items():
        if count:
            reader.attention.append(f"Omitted {count} {kind} from “{tab['title']}”.")
    if not reader.blocks:
        raise source.SourceError(f"Tab “{tab['title']}” has no readable content.")
    manifest = {"revision": REVISION, "source_sha256": _identity(reader.blocks, reader.units), "source_format": "gdoc",
                "tab_id": tab["tab_id"], "tab_title": tab["title"], "source_pages": None, "counts": reader.counts,
                "units": reader.units, "attention": reader.attention, "excluded_furniture": []}
    doc = {"title": tab["title"], "preserve_source": True, "blocks": reader.blocks}
    return doc, manifest


def list_levels(document: dict) -> dict[str, dict[str, list]]:
    """{tab id: {list id: nestingLevels}}: each list level's numbering (glyph type,
    format such as "%0.", start number) or bullet symbol, as the source shows it."""
    return {tab["tab_id"]: {list_id: ((found.get("listProperties") or {}).get("nestingLevels") or [])
                            for list_id, found in (tab["document_tab"].get("lists") or {}).items()}
            for tab in all_tabs(document)}


def picture_links(document: dict) -> dict[str, dict[str, str]]:
    """{tab id: {object id: content link}} from a fresh read; links last about 30 minutes."""
    links: dict[str, dict[str, str]] = {}
    for tab in all_tabs(document):
        content = tab["document_tab"]
        found = {}
        for key, holder_key in (("inlineObjects", "inlineObjectProperties"),
                                ("positionedObjects", "positionedObjectProperties")):
            for object_id, holder in (content.get(key) or {}).items():
                uri = ((((holder.get(holder_key) or {}).get("embeddedObject") or {}).get("imageProperties") or {})
                       .get("contentUri"))
                if uri:
                    found[object_id] = uri
        links[tab["tab_id"]] = found
    return links
