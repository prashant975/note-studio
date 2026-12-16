"""The uploads of a solved answer copy (the question paper, an answer key) -> Source.

Free: no AI here.

1. kind_of(): PDF or Word (.docx), by the file's first bytes (and its name). An old Word
   file (.doc), a text file or anything else is refused in plain words by load().
2. load(), PDF: the page count and the text, page by page ("=== Page 3 ==="). A scanned
   paper has no text; that is fine, because PW AI reads the PDF itself.
3. load(), Word: paragraphs and table cells in reading order (Word's own list numbers
   included, so "1." and "(a)" are not lost), "[PICTURE n]" where each picture sits,
   Word equations as [[MATH_INLINE: …]] (a simple LaTeX of the equation), subscript and
   superscript runs as _{…} and ^{…} (model.py's INLINE MARKUP, so SO₄²⁻ stays SO_{4}^{2-}),
   and the pictures themselves, numbered from 1 in the same order.
4. Source.ai_parts(): what PW AI reads: the PDF (shrunk when it is very heavy), or the
   Word text followed by each picture ("PICTURE n:" and the picture, at most 40)."""
from __future__ import annotations

import hashlib
import io
import posixpath
import re
from dataclasses import dataclass, field
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

from ..typeset import ai
from . import model

WORDS_PER_PAGE = 400                    # a Word file's pages when it does not say (the AI ledger counts pages)
MAX_PICTURES = 40                    # pictures of one Word file PW AI is shown
MAX_SIDE = 1600                      # px; larger pictures are made smaller for PW AI
MAX_UNPACKED = 300 * 1024 * 1024     # a Word file that unpacks to more is not read
_OLE = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"           # old Office files, and password-locked .docx
_LOCKED = "EncryptedPackage".encode("utf-16-le")
_MIMES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".gif": "image/gif",
          ".bmp": "image/bmp", ".tif": "image/tiff", ".tiff": "image/tiff", ".emf": "image/x-emf",
          ".wmf": "image/x-wmf", ".svg": "image/svg+xml", ".webp": "image/webp"}

_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_M = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"
_A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
_R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
_V = "{urn:schemas-microsoft-com:vml}"
_MC = "{http://schemas.openxmlformats.org/markup-compatibility/2006}"
_PKG = "{http://schemas.openxmlformats.org/package/2006/relationships}"
_APP = "{http://schemas.openxmlformats.org/officeDocument/2006/extended-properties}"
_SKIPPED = {_W + n for n in ("del", "moveFrom", "delText", "instrText", "delInstrText", "fldChar",
                             "footnoteReference", "endnoteReference", "commentReference", "sectPr")}


@dataclass
class Picture:
    index: int          # from 1, in document order: the n of "[PICTURE n]" and of a REF's "image"
    data: bytes
    mime: str
    page: int           # 1-based page it is on, as far as the file tells (Word files: an estimate)
    width: int          # px (0 when the picture cannot be opened)
    height: int


@dataclass
class Source:
    role: str           # "paper" | "key"
    name: str
    kind: str           # "pdf" | "docx"
    data: bytes
    pages: int
    text: str
    pictures: list = field(default_factory=list)      # [Picture]; [] for a PDF (figures are cut by page and box)
    sha256: str = ""

    @property
    def images(self) -> list:
        """The same list as ``pictures`` (model.py calls them Source.images)."""
        return self.pictures

    def ai_parts(self) -> list[dict]:
        """What PW AI reads of this file, as request parts."""
        if self.kind == "pdf":
            return [{"text": f"FILE ({self.role}): {self.name}"}, ai.pdf_part(self._light_pdf())]
        parts = [{"text": f"FILE ({self.role}): {self.name}\n\n{self.text}"}]
        for picture in self.pictures[:MAX_PICTURES]:
            shown = _for_ai(picture)
            if shown is None:
                parts.append({"text": f"PICTURE {picture.index}: (a drawing that cannot be shown)"})
            else:
                parts.append({"text": f"PICTURE {picture.index}:"})
                parts.append(ai.image_part(*shown))
        if len(self.pictures) > MAX_PICTURES:
            more = len(self.pictures) - MAX_PICTURES
            parts.append({"text": f"({more} more picture{'s are' if more != 1 else ' is'} not shown.)"})
        return parts

    def _light_pdf(self) -> bytes:
        from ..audio import chapter

        try:
            return chapter.ai_copy(self.data)
        except chapter.ChapterError:
            raise model.AnswerError(f"{self.name} is too heavy for PW AI, even as pictures. "
                                    "Upload a smaller copy of the file.", "source") from None


# --------------------------------------------------------------------------- the kind of file
def kind_of(name: str, data: bytes) -> str:
    """"pdf" | "docx" | "" (an old .doc, a text file, anything else)."""
    data = bytes(data or b"")
    if b"%PDF-" in data[:1024]:
        return "pdf"
    if data.startswith(b"PK\x03\x04"):
        if Path(str(name or "")).suffix.lower() == ".docx":
            return "docx"
        try:
            with ZipFile(io.BytesIO(data)) as archive:
                return "docx" if "word/document.xml" in archive.namelist() else ""
        except (BadZipFile, ValueError):
            return ""
    return ""


def load(role: str, name: str, data: bytes) -> Source:
    """The upload read for the next steps, or model.AnswerError (code "source") in plain words."""
    name = Path(str(name or "")).name or "The file"
    data = bytes(data or b"")
    if not data:
        raise _refused(f"{name} is empty. Make the file again, or upload a PDF.")
    kind = kind_of(name, data)
    if not kind:
        if data.startswith(_OLE) and _LOCKED in data:
            raise _refused(f"{name} is locked with a password. Upload an unlocked copy.")
        if data.startswith(_OLE) or Path(name).suffix.lower() == ".doc":
            raise _refused(f"{name} is an old Word file (.doc). Open it in Word and save it as .docx, "
                           "or upload a PDF.")
        raise _refused(f"{name} is not a PDF or Word (.docx) file.")
    pages, text, pictures = (_read_pdf if kind == "pdf" else _read_docx)(name, data)
    return Source(role=role, name=name, kind=kind, data=data, pages=pages, text=text, pictures=pictures,
                  sha256=hashlib.sha256(data).hexdigest())


def _refused(message: str) -> model.AnswerError:
    return model.AnswerError(message, "source")


def _cannot_open(name: str) -> model.AnswerError:
    return _refused(f"{name} could not be opened. Make the file again, or upload a PDF.")


# --------------------------------------------------------------------------- PDF
def _read_pdf(name: str, data: bytes) -> tuple[int, str, list]:
    import pymupdf

    try:
        document = pymupdf.open(stream=data, filetype="pdf")
    except Exception:                      # noqa: BLE001 - every broken file reads the same to the operator
        raise _cannot_open(name) from None
    with document:
        if document.needs_pass:
            raise _refused(f"{name} is locked with a password. Upload an unlocked copy.")
        if document.page_count < 1:
            raise _refused(f"{name} has no pages.")
        pieces = []
        for number, page in enumerate(document, start=1):
            try:
                words = model.printable(page.get_text("text")).strip()
            except Exception:              # noqa: BLE001 - a page whose text cannot be read is read by PW AI
                words = ""
            pieces.append(f"=== Page {number} ===\n{words}".rstrip())
        return document.page_count, "\n\n".join(pieces), []


# --------------------------------------------------------------------------- Word
def _read_docx(name: str, data: bytes) -> tuple[int, str, list]:
    try:
        archive = ZipFile(io.BytesIO(data))
    except (BadZipFile, ValueError):
        raise _cannot_open(name) from None
    with archive:
        names = set(archive.namelist())
        if "word/document.xml" not in names or sum(i.file_size for i in archive.infolist()) > MAX_UNPACKED:
            raise _cannot_open(name)
        try:
            document = archive.read("word/document.xml")
            body = ET.fromstring(document).find(_W + "body")
            if body is None:
                raise ValueError("no body")
            numbering = _Numbering(_part(archive, "word/numbering.xml"), _part(archive, "word/styles.xml"))
            page_mark = "lastRenderedPageBreak" if b"lastRenderedPageBreak" in document else "br"
            reader = _Word(archive, _relationships(archive, "word/_rels/document.xml.rels"), numbering, page_mark)
            lines = _header_lines(archive) + reader.blocks(body)
        except model.AnswerError:
            raise
        except Exception:                  # noqa: BLE001 - a file this reader cannot follow is refused plainly
            raise _cannot_open(name) from None
        text = "\n".join(line for line in lines if line)
        if not text.strip() and not reader.pictures:
            raise _refused(f"{name} has no text or pictures in it. Upload the file with the questions.")
        by_words = -(-len(text.split()) // WORDS_PER_PAGE)       # a file made by a program says "1 page"
        return max(_app_pages(archive), reader.page, by_words), text, reader.pictures


def _part(archive: ZipFile, path: str) -> bytes | None:
    try:
        return archive.read(path)
    except KeyError:
        return None


def _relationships(archive: ZipFile, path: str) -> dict[str, dict]:
    found = _part(archive, path)
    if not found:
        return {}
    return {r.get("Id"): dict(r.attrib) for r in ET.fromstring(found).iter(_PKG + "Relationship")}


def _app_pages(archive: ZipFile) -> int:
    found = _part(archive, "docProps/app.xml")
    try:
        pages = ET.fromstring(found).find(_APP + "Pages") if found else None
        return int((pages.text or "0").strip()) if pages is not None else 0
    except (ET.ParseError, ValueError):
        return 0


def _header_lines(archive: ZipFile) -> list[str]:
    """The text of the page headers (a school's paper often prints its code there); no pictures."""
    seen: list[str] = []
    for path in sorted(n for n in archive.namelist() if re.fullmatch(r"word/header\d*\.xml", n)):
        reader = _Word(archive, None, _Numbering(None, None), "")
        text = " ".join(line for line in reader.blocks(ET.fromstring(archive.read(path))) if line)
        if text and text not in seen:
            seen.append(text)
    return [f"HEADER: {text}" for text in seen]


def _chosen(alternate) -> list:
    """mc:AlternateContent: the first choice (the modern form), else the fallback."""
    for child in alternate:
        if child.tag == _MC + "Choice":
            return list(child)
    for child in alternate:
        if child.tag == _MC + "Fallback":
            return list(child)
    return []


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _is_properties(tag: str) -> bool:
    name = _local(tag)
    return name.endswith("Pr") or name.endswith("PrChange")


def _tidy(text: str) -> str:
    lines = []
    for line in text.replace(" ", " ").split("\n"):
        line = re.sub(r" {2,}", " ", line).strip()
        if line:
            lines.append(line)
    return "\n".join(lines)


class _Word:
    """Walks a Word part in reading order: text, list numbers, [PICTURE n], maths, pictures."""

    def __init__(self, archive: ZipFile, rels: dict | None, numbering: "_Numbering", page_mark: str):
        self.archive = archive
        self.rels = rels                    # None: pictures are not collected (headers)
        self.numbering = numbering
        self.page_mark = page_mark          # what counts as a new page: "lastRenderedPageBreak" | "br"
        self.pictures: list[Picture] = []
        self.page = 1

    def blocks(self, parent) -> list[str]:
        lines: list[str] = []
        for child in parent:
            tag = child.tag
            if tag == _W + "p":
                lines.append(self.paragraph(child))
            elif tag == _W + "tbl":
                lines.extend(self.table(child))
            elif tag == _MC + "AlternateContent":
                lines.extend(self.blocks(_chosen(child)))
            elif tag in _SKIPPED or _is_properties(tag):
                continue
            else:                            # sdt, sdtContent, customXml, ins, ...
                lines.extend(self.blocks(child))
        return lines

    def paragraph(self, paragraph) -> str:
        out = [self.numbering.label(paragraph)]
        self.inline(paragraph, out)
        return _tidy("".join(out))

    def table(self, table) -> list[str]:
        lines = []
        for row in _items(table, "tr"):
            cells = [" / ".join(line for line in self.blocks(cell) if line) for cell in _items(row, "tc")]
            line = " | ".join(cells).strip()
            if line.strip("| "):
                lines.append(line)
        return lines

    def inline(self, element, out: list[str]) -> None:
        for child in element:
            tag = child.tag
            if tag == _W + "t":
                out.append(child.text or "")
            elif tag in (_W + "tab", _W + "ptab"):
                out.append("\t")
            elif tag in (_W + "br", _W + "cr"):
                if child.get(_W + "type") == "page" and self.page_mark == "br":
                    self.page += 1
                out.append("\n")
            elif tag == _W + "lastRenderedPageBreak":
                if self.page_mark == "lastRenderedPageBreak":
                    self.page += 1
            elif tag == _W + "noBreakHyphen":
                out.append("-")
            elif tag == _W + "sym":
                out.append(_symbol(child))
            elif tag == _M + "oMathPara":
                for maths in child.iter(_M + "oMath"):
                    out.append(_math_marker(maths))
            elif tag == _M + "oMath":
                out.append(_math_marker(child))
            elif tag in (_W + "drawing", _W + "pict", _W + "object"):
                self.drawing(child, out)
            elif tag == _MC + "AlternateContent":
                self.inline(_chosen(child), out)
            elif tag in _SKIPPED or _is_properties(tag):
                continue
            elif tag == _W + "r" and _script(child):
                inner: list[str] = []
                self.inline(child, inner)
                text = "".join(inner)
                out.append(f"{_script(child)}{{{text}}}" if text.strip() else text)
            else:                            # r, hyperlink, ins, smartTag, fldSimple, sdt, ...
                self.inline(child, out)

    def drawing(self, element, out: list[str]) -> None:
        for child in element:
            tag = child.tag
            if tag == _A + "blip":
                self.picture(child.get(_R + "embed") or child.get(_R + "link"), out)
            elif tag == _V + "imagedata":
                self.picture(child.get(_R + "id"), out)
            elif tag == _W + "txbxContent":
                text = " ".join(line for line in self.blocks(child) if line)
                if text:
                    out.append(f" {text} ")
            elif tag == _MC + "AlternateContent":
                self.drawing(_chosen(child), out)
            else:
                self.drawing(child, out)

    def picture(self, rid: str | None, out: list[str]) -> None:
        if self.rels is None or not rid or rid not in self.rels:
            return
        rel = self.rels[rid]
        if rel.get("TargetMode") == "External":
            out.append(" [PICTURE: linked to another file, not inside this one] ")
            return
        path = _media_path(rel.get("Target") or "")
        try:
            data = self.archive.read(path)
        except KeyError:
            out.append(" [PICTURE: missing from the file] ")
            return
        index = len(self.pictures) + 1
        width, height = _size(data)
        mime = _MIMES.get(posixpath.splitext(path)[1].lower(), "application/octet-stream")
        self.pictures.append(Picture(index=index, data=data, mime=mime, page=self.page, width=width, height=height))
        out.append(f" [PICTURE {index}] ")


def _script(run) -> str:
    """"_" for a subscript run, "^" for a superscript one (the INLINE MARKUP), else ""."""
    place = run.find(f"{_W}rPr/{_W}vertAlign")
    value = place.get(_W + "val") if place is not None else ""
    return {"subscript": "_", "superscript": "^"}.get(value or "", "")


def _items(parent, name: str):
    """Children called ``name`` (w:tr, w:tc), also inside content controls and custom XML."""
    for child in parent:
        if child.tag == _W + name:
            yield child
        elif child.tag in (_W + "sdt", _W + "sdtContent", _W + "customXml"):
            yield from _items(child, name)


def _media_path(target: str) -> str:
    if target.startswith("/"):
        return posixpath.normpath(target.lstrip("/"))
    return posixpath.normpath(posixpath.join("word", target))


def _size(data: bytes) -> tuple[int, int]:
    from PIL import Image

    try:
        with Image.open(io.BytesIO(data)) as image:
            return int(image.size[0]), int(image.size[1])
    except Exception:                      # noqa: BLE001 - a drawing PIL cannot open has no known size
        return 0, 0


def _for_ai(picture: Picture) -> tuple[bytes, str] | None:
    """(bytes, mime) PW AI can read: PNG or JPEG, at most MAX_SIDE px; None for a drawing that
    cannot be opened here (EMF/WMF and the like)."""
    from PIL import Image

    try:
        with Image.open(io.BytesIO(picture.data)) as image:
            image.load()
            if image.format in ("PNG", "JPEG") and max(image.size) <= MAX_SIDE:
                return picture.data, "image/png" if image.format == "PNG" else "image/jpeg"
            if image.mode in ("RGB", "RGBA", "L", "LA"):
                shown = image.copy()
            else:
                shown = image.convert("RGBA" if image.mode in ("P", "PA") else "RGB")
            shown.thumbnail((MAX_SIDE, MAX_SIDE))
            out = io.BytesIO()
            shown.save(out, "PNG")
            return out.getvalue(), "image/png"
    except Exception:                      # noqa: BLE001 - shown to PW AI as "a drawing that cannot be shown"
        return None


# --------------------------------------------------------------------------- Word symbols (w:sym)
_SYMBOL_FONT = {**dict(zip(range(0x41, 0x5B), "ΑΒΧΔΕΦΓΗΙϑΚΛΜΝΟΠΘΡΣΤΥςΩΞΨΖ")),
                **dict(zip(range(0x61, 0x7B), "αβχδεφγηιϕκλμνοπθρστυϖωξψζ")),
                0x2D: "−", 0x5C: "∴", 0xA2: "′", 0xA3: "≤", 0xA5: "∞", 0xAB: "↔", 0xAC: "←", 0xAD: "↑",
                0xAE: "→", 0xAF: "↓", 0xB0: "°", 0xB1: "±", 0xB2: "″", 0xB3: "≥", 0xB4: "×", 0xB5: "∝",
                0xB6: "∂", 0xB7: "•", 0xB8: "÷", 0xB9: "≠", 0xBA: "≡", 0xBB: "≈", 0xD0: "∠", 0xD6: "√",
                0xDB: "⇔", 0xDE: "⇒", 0xE5: "∑", 0xF2: "∫"}


def _symbol(element) -> str:
    """A symbol inserted from the Symbol font (Greek letters, ×, →, ...); "" for other fonts."""
    font = (element.get(_W + "font") or "Symbol").strip().lower()
    try:
        code = int(element.get(_W + "char") or "", 16) & 0xFF
    except ValueError:
        return ""
    return _SYMBOL_FONT.get(code, "") if font == "symbol" else ""


# --------------------------------------------------------------------------- Word list numbers
_ROMAN = ((1000, "m"), (900, "cm"), (500, "d"), (400, "cd"), (100, "c"), (90, "xc"), (50, "l"), (40, "xl"),
          (10, "x"), (9, "ix"), (5, "v"), (4, "iv"), (1, "i"))
_HINDI_DIGITS = str.maketrans("0123456789", "०१२३४५६७८९")
_HINDI_LETTERS = "कखगघङचछजझञटठडढणतथदधनपफबभमयरलवशषसह"


def _roman(n: int) -> str:
    out = []
    for value, letters in _ROMAN:
        while n >= value:
            out.append(letters)
            n -= value
    return "".join(out)


def _counted(n: int, style: str) -> str:
    if style in ("lowerLetter", "upperLetter"):
        letters = chr(96 + (n - 1) % 26 + 1) * ((n - 1) // 26 + 1)
        return letters.upper() if style == "upperLetter" else letters
    if style in ("lowerRoman", "upperRoman"):
        return _roman(n).upper() if style == "upperRoman" else _roman(n)
    if style == "decimalZero":
        return f"{n:02d}"
    if style == "hindiNumbers":
        return str(n).translate(_HINDI_DIGITS)
    if style == "hindiConsonants":
        return _HINDI_LETTERS[(n - 1) % len(_HINDI_LETTERS)]
    return str(n)


class _Numbering:
    """Word's automatic list numbers ("1.", "(a)", "i."), counted per list as Word shows them."""

    def __init__(self, numbering: bytes | None, styles: bytes | None):
        self.lists: dict[str, dict[int, tuple[str, str, int]]] = {}    # numId -> level -> (style, text, start)
        self.counts: dict[str, list[int]] = {}
        self.styles: dict[str, tuple[str | None, str | None, str | None]] = {}   # styleId -> (numId, ilvl, basedOn)
        if numbering:
            self._lists(ET.fromstring(numbering))
        if styles:
            for style in ET.fromstring(styles).iter(_W + "style"):
                num = style.find(f"{_W}pPr/{_W}numPr")
                based = style.find(_W + "basedOn")
                self.styles[style.get(_W + "styleId") or ""] = (
                    _val(num.find(_W + "numId")) if num is not None else None,
                    _val(num.find(_W + "ilvl")) if num is not None else None,
                    _val(based))

    def _lists(self, root) -> None:
        abstract = {}
        for item in root.iter(_W + "abstractNum"):
            levels = {}
            for level in item.iter(_W + "lvl"):
                try:
                    depth = int(level.get(_W + "ilvl") or 0)
                    start = int(_val(level.find(_W + "start")) or 1)
                except ValueError:
                    continue
                levels[depth] = (_val(level.find(_W + "numFmt")) or "decimal",
                                 _val(level.find(_W + "lvlText")) or "", start)
            abstract[item.get(_W + "abstractNumId")] = levels
        for num in root.iter(_W + "num"):
            levels = dict(abstract.get(_val(num.find(_W + "abstractNumId")), {}))
            for override in num.iter(_W + "lvlOverride"):
                start = _val(override.find(_W + "startOverride"))
                depth = override.get(_W + "ilvl")
                if start and depth is not None and start.isdigit() and depth.isdigit() and int(depth) in levels:
                    style, text, _ = levels[int(depth)]
                    levels[int(depth)] = (style, text, int(start))
            self.lists[num.get(_W + "numId") or ""] = levels

    def _of(self, paragraph) -> tuple[str, int] | None:
        props = paragraph.find(_W + "pPr")
        num_id = level = None
        if props is not None:
            num = props.find(_W + "numPr")
            if num is not None:
                num_id, level = _val(num.find(_W + "numId")), _val(num.find(_W + "ilvl"))
            style = _val(props.find(_W + "pStyle"))
            seen = set()
            while style and style in self.styles and style not in seen and (num_id is None or level is None):
                seen.add(style)
                style_num, style_level, based = self.styles[style]
                num_id = num_id if num_id is not None else style_num
                level = level if level is not None else style_level
                style = based
        if not num_id or num_id == "0" or num_id not in self.lists:
            return None
        try:
            return num_id, int(level or 0)
        except ValueError:
            return None

    def label(self, paragraph) -> str:
        found = self._of(paragraph)
        if not found:
            return ""
        num_id, level = found
        levels = self.lists[num_id]
        if level not in levels:
            return ""
        counts = self.counts.setdefault(num_id, [0] * 10)
        if level >= len(counts):
            return ""
        counts[level] = counts[level] + 1 if counts[level] else levels[level][2]
        for deeper in range(level + 1, len(counts)):
            counts[deeper] = 0
        style, text, _ = levels[level]
        if style == "bullet":
            return "• "
        if style == "none":
            fixed = re.sub(r"%[1-9]", "", text).strip()
            return f"{fixed} " if fixed else ""

        def number(found) -> str:
            depth = int(found.group(1)) - 1
            known = levels.get(depth)
            return _counted(max(counts[depth], 1), known[0]) if known else ""

        shown = re.sub(r"%([1-9])", number, text or f"%{level + 1}.")
        return f"{shown} " if shown.strip() else ""


def _val(element) -> str | None:
    return element.get(_W + "val") if element is not None else None


# --------------------------------------------------------------------------- Word equations (OMML)
_OPERATORS = {"∑": "\\sum", "∫": "\\int", "∏": "\\prod", "∬": "\\iint", "∭": "\\iiint", "∮": "\\oint",
              "⋃": "\\bigcup", "⋂": "\\bigcap"}
_ACCENTS = {"⃗": "\\vec", "→": "\\vec", "̂": "\\hat", "^": "\\hat", "̅": "\\bar",
            "¯": "\\bar", "̇": "\\dot", "̈": "\\ddot", "̃": "\\tilde", "~": "\\tilde"}
_FUNCTIONS = re.compile(r"^(sin|cos|tan|cot|sec|csc|log|ln|exp|lim|max|min)\b")
_BRACES = {"{": "\\{", "}": "\\}"}


def _math_marker(element) -> str:
    latex = " ".join(omml(element).split()).replace("]]", "] ]")
    return f" [[MATH_INLINE: {latex}]] " if latex else ""


def omml(element) -> str:
    """A best-effort LaTeX of a Word equation: fractions, powers, indices, roots, brackets,
    sums and integrals; anything else as its text."""
    tag = element.tag
    if tag in (_M + "t", _W + "t"):
        return element.text or ""
    if _is_properties(tag):
        return ""
    if tag == _M + "f":
        return f"\\frac{{{_inner(element, 'num')}}}{{{_inner(element, 'den')}}}"
    if tag == _M + "sSup":
        return f"{_base(element)}^{{{_inner(element, 'sup')}}}"
    if tag == _M + "sSub":
        return f"{_base(element)}_{{{_inner(element, 'sub')}}}"
    if tag == _M + "sSubSup":
        return f"{_base(element)}_{{{_inner(element, 'sub')}}}^{{{_inner(element, 'sup')}}}"
    if tag == _M + "sPre":
        return f"{{}}_{{{_inner(element, 'sub')}}}^{{{_inner(element, 'sup')}}}{_base(element)}"
    if tag == _M + "rad":
        degree = _inner(element, "deg")
        return f"\\sqrt[{degree}]{{{_inner(element, 'e')}}}" if degree else f"\\sqrt{{{_inner(element, 'e')}}}"
    if tag == _M + "d":
        return _delimited(element)
    if tag == _M + "nary":
        return _nary(element)
    if tag == _M + "func":
        name = _inner(element, "fName")
        return f"{_FUNCTIONS.sub(lambda m: chr(92) + m.group(1), name)} {_inner(element, 'e')}".strip()
    if tag == _M + "acc":
        mark = _property(element, "accPr", "chr") or "̂"
        return f"{_ACCENTS.get(mark, chr(92) + 'hat')}{{{_inner(element, 'e')}}}"
    if tag == _M + "bar":
        return f"\\overline{{{_inner(element, 'e')}}}"
    if tag == _M + "limLow":
        return f"{_inner(element, 'e')}_{{{_inner(element, 'lim')}}}"
    if tag == _M + "limUpp":
        return f"{_inner(element, 'e')}^{{{_inner(element, 'lim')}}}"
    if tag == _M + "eqArr":
        return " \\\\ ".join(omml(row) for row in element if row.tag == _M + "e")
    if tag == _M + "m":
        rows = [" & ".join(omml(cell) for cell in row if cell.tag == _M + "e")
                for row in element if row.tag == _M + "mr"]
        return "\\begin{matrix} " + " \\\\ ".join(rows) + " \\end{matrix}"
    return "".join(omml(child) for child in element)


def _inner(element, name: str) -> str:
    child = element.find(_M + name)
    return omml(child).strip() if child is not None else ""


def _base(element) -> str:
    base = _inner(element, "e")
    return base if len(base) <= 1 or (base.startswith("(") and base.endswith(")")) else f"{{{base}}}"


def _property(element, holder: str, name: str) -> str | None:
    found = element.find(f"{_M}{holder}/{_M}{name}")
    return found.get(_M + "val") if found is not None else None


def _delimited(element) -> str:
    begin = _property(element, "dPr", "begChr")
    end = _property(element, "dPr", "endChr")
    between = _property(element, "dPr", "sepChr")
    begin, end = ("(" if begin is None else begin), (")" if end is None else end)
    items = [omml(child).strip() for child in element if child.tag == _M + "e"]
    return f"{_BRACES.get(begin, begin)}{('|' if between is None else between).join(items)}{_BRACES.get(end, end)}"


def _nary(element) -> str:
    sign = _property(element, "naryPr", "chr") or "∫"
    text = _OPERATORS.get(sign, sign)
    lower, upper = _inner(element, "sub"), _inner(element, "sup")
    if lower:
        text += f"_{{{lower}}}"
    if upper:
        text += f"^{{{upper}}}"
    return f"{text} {_inner(element, 'e')}".strip()
