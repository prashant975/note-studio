"""Solved answer copies from a sheet (the user, 14 Dec 2026: "my member paste the drive link and then with
the automation i can generate the copy and then from the one folder structure it paste the link of doc and pdf").

The tab's row 1 holds HEADER (Sheet automation → Write the header fills an empty row 1). A member fills
Board, Class, Subject, Year, the question paper's Drive link and, when the solutions are a separate file,
their link. NoteCraft fills Status, Word file, PDF and Problem.

    Check rows        read the tab (free): rows with a paper link and no Word file yet
    Make answer copies  one ordinary answer-copy run per row in the Notes lane (3 at a time, as New notes);
                      the row's Status says "Waiting in the queue"
    the run           downloads its paper (and solutions) from Drive when its turn comes, makes the copy
                      exactly as from New notes, then saves the Word file and the PDF in the chosen Drive
                      folder under Board / Class / Subject and writes their links into its row

Each row is its own run, so its run page, checks, Try again and the team's data work as for an upload.
A row's cells are written only while it still links the same paper, and a Word file or PDF cell holding
something else is never written over. The files are made by the signed-in account (NoteCraft's sign-in);
the folder's own sharing applies to them. A copy made again replaces its earlier Word file and PDF in
Drive (found by the paper they came from), so its links stay the same.
"""
from __future__ import annotations

import hashlib
import json
import logging
import re
import threading
import urllib.parse
from pathlib import Path

from . import categories, db, gdoc_sheet, job_queue, make_service, note_types

log = logging.getLogger("note_studio.answer_sheet")

TYPE = "answer_copy"
HEADER = ["Board", "Class", "Subject", "Year", "Question paper (Drive link)",
          "Solutions / answer key (Drive link, if separate)", "Title on the copy (optional)",
          "Status", "Word file", "PDF", "Problem"]
ROLES = ("board", "class", "subject", "year", "paper", "key", "title", "status", "word", "pdf", "problem")
OURS = ("status", "word", "pdf", "problem")                  # the columns NoteCraft writes
WAITING, MAKING, DONE, LOOK, FAILED = ("Waiting in the queue", "Making", "Done", "Done, needs a look",
                                       "Did not finish")
FOLDER_MIME = "application/vnd.google-apps.folder"
GDOC_MIME = "application/vnd.google-apps.document"
DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
PDF_MIME = "application/pdf"
PAPER_PROPERTY = "notecraft_paper"                           # on the files we save: the paper they came from
SHEETS = "https://sheets.googleapis.com/v4/spreadsheets/"
DRIVE = "https://www.googleapis.com/drive/v3/files"
UPLOAD = "https://www.googleapis.com/upload/drive/v3/files"
MAX_ROWS = 300                                               # rows added at one press
_ID = r"([A-Za-z0-9_-]{20,})"
_FILE_LINKS = (re.compile(r"/file/d/" + _ID), re.compile(r"/document/d/" + _ID), re.compile(r"[?&]id=" + _ID))
_FOLDER = re.compile(r"/folders/" + _ID)
_folder_lock = threading.Lock()


class SheetError(ValueError):
    """A plain-words problem with the sheet, a link or Drive."""


# ----------------------------------------------------------- links and names
def file_id(text: str) -> str:
    """A Drive file's id from its link (a file, a Google Doc, open?id=); "" for anything else."""
    text = str(text or "").strip()
    for pattern in _FILE_LINKS:
        found = pattern.search(text)
        if found:
            return found.group(1)
    return ""


def folder_id(link: str) -> str:
    text = str(link or "").strip()
    found = _FOLDER.search(text) or re.fullmatch(_ID, text)       # a folder link, or its id alone
    if not found:
        raise SheetError("Paste the link of the Drive folder for the copies (it has /folders/ in it).")
    return found.group(1)


def role_of(title: str) -> str | None:
    """Which column a header names: matched loosely, so "Question paper link" or "PDF link" still work."""
    words = " ".join(re.sub(r"[^a-z0-9 ]+", " ", str(title or "").lower()).split())
    if not words:
        return None
    for role, starts in (("paper", ("question paper", "paper")), ("key", ("solution", "answer key", "key", "marking")),
                         ("word", ("word",)), ("pdf", ("pdf",)), ("board", ("board", "exam")),
                         ("class", ("class", "grade")), ("subject", ("subject",)), ("year", ("year",)),
                         ("title", ("title",)), ("status", ("status",)), ("problem", ("problem", "error"))):
        if words.startswith(starts):
            return role
    return None


def class_folder(value: str) -> str:
    text = " ".join(str(value or "").split())
    number = re.fullmatch(r"(?:class\s*)?(\d{1,2})(?:st|nd|rd|th)?", text, flags=re.I)
    return f"Class {number.group(1)}" if number else text


def _clean(name: str) -> str:
    return " ".join(re.sub(r'[\\/:*?"<>|\x00-\x1f]+', " ", str(name or "")).split())[:80]


def _cell(text: str) -> str:
    """Text for a cell written as typed: never read as a formula."""
    text = " ".join(str(text or "").split())
    return "'" + text if text[:1] in ("=", "+", "-", "@") else text


# ----------------------------------------------------------- Google
class Google:
    """The Sheets and Drive calls this needs, on an AuthorizedSession (tests pass a fake)."""

    def __init__(self, session):
        self.session = session

    def call(self, method: str, url: str, *, params=None, body=None, data=None, headers=None, what: str = ""):
        answer = self.session.request(method, url, params=params, json=body, data=data, headers=headers,
                                      timeout=(20, 300))
        if answer.status_code in (401, 403, 404):
            raise SheetError(f"Google did not let NoteCraft open {what or 'that file'} ({answer.status_code}). "
                             "Make sure the signed-in account can open it.")
        if answer.status_code >= 400:
            try:
                words = answer.json().get("error", {}).get("message", "")
            except ValueError:
                words = ""
            raise SheetError(f"Google answered {answer.status_code}" + (f": {words[:160]}" if words else "") + ".")
        return answer

    def json(self, method: str, url: str, **kw) -> dict:
        answer = self.call(method, url, **kw)
        try:
            return answer.json() if answer.content else {}
        except ValueError:
            return {}


def google() -> Google:
    """As the signed-in account (waits for a sign-in still being restored)."""
    from google.auth.transport.requests import AuthorizedSession

    from . import gdoc_service

    return Google(AuthorizedSession(gdoc_service.google_creds()))


def _quote(tab: str) -> str:
    return urllib.parse.quote(f"'{tab}'", safe="")


def tab_of(g: Google, spreadsheet_id: str, gid: int | None) -> tuple[str, int]:
    meta = g.json("GET", SHEETS + spreadsheet_id, params={"fields": "sheets(properties(title,sheetId,index))"},
                  what="that sheet")
    tabs = [s["properties"] for s in meta.get("sheets") or []]
    if not tabs:
        raise SheetError("That sheet has no tabs.")
    chosen = next((t for t in tabs if t.get("sheetId") == gid), None) if gid is not None else None
    if gid is not None and chosen is None:
        raise SheetError("The tab in that link was not found. Copy the link again from the tab you want.")
    chosen = chosen or min(tabs, key=lambda t: t.get("index", 0))
    return chosen["title"], int(chosen.get("sheetId", 0))


def _links(cell: dict) -> list[str]:
    return ([cell.get("hyperlink") or ""] +
            [((r.get("chip") or {}).get("richLinkProperties") or {}).get("uri", "") for r in cell.get("chipRuns") or []] +
            [((r.get("format") or {}).get("link") or {}).get("uri", "") for r in cell.get("textFormatRuns") or []] +
            [cell.get("formattedValue") or ""])


def read(g: Google, spreadsheet_id: str, tab: str) -> dict:
    """{"header", "columns": {role: index}, "rows": [...]} for every row with something in its paper cell."""
    grid = g.json("GET", SHEETS + spreadsheet_id, params={
        "ranges": f"'{tab}'", "includeGridData": "true",
        "fields": "sheets(data(rowData(values(formattedValue,hyperlink,chipRuns,textFormatRuns))))"},
        what="that sheet")
    data = ((grid.get("sheets") or [{}])[0].get("data") or [{}])[0].get("rowData") or []
    header = [(c.get("formattedValue") or "").strip() for c in (data[0].get("values") or [])] if data else []
    columns: dict = {}
    for index, title in enumerate(header):
        role = role_of(title)
        if role and role not in columns:
            columns[role] = index
    rows = []
    for number, row in enumerate(data[1:], start=2):
        cells = row.get("values") or []

        def text(role):
            i = columns.get(role)
            return (cells[i].get("formattedValue") or "").strip() if i is not None and i < len(cells) else ""

        def link(role):
            i = columns.get(role)
            cell = cells[i] if i is not None and i < len(cells) else {}
            return next((found for found in map(file_id, _links(cell)) if found), "")

        def folder(role):
            i = columns.get(role)
            cell = cells[i] if i is not None and i < len(cells) else {}
            return next((found.group(1) for found in map(_FOLDER.search, _links(cell)) if found), "")

        if not text("paper"):
            continue
        paper_id = link("paper")
        rows.append({"row": number, "board": text("board"), "class": text("class"), "subject": text("subject"),
                     "year": text("year"), "title": text("title"), "paper_text": text("paper"),
                     "paper_id": paper_id, "paper_folder": "" if paper_id else folder("paper"),
                     "key_id": link("key"), "key_text": text("key"),
                     "status": text("status"), "word": text("word"), "pdf": text("pdf"), "problem": text("problem")})
    return {"header": header, "columns": columns, "rows": rows}


def _missing(columns: dict) -> list[str]:
    return [HEADER[ROLES.index(role)] for role in ("paper", *OURS) if role not in columns]


def write_cells(g: Google, spreadsheet_id: str, tab: str, cells: list[tuple[int, int, str]]) -> None:
    """[(row, column index, text)] in one call, as typed (a link becomes a link)."""
    if cells:
        g.json("POST", SHEETS + spreadsheet_id + "/values:batchUpdate", what="that sheet", body={
            "valueInputOption": "USER_ENTERED",
            "data": [{"range": f"'{tab}'!{gdoc_sheet.letter(col)}{row}", "values": [[value]]}
                     for row, col, value in cells]})


# ----------------------------------------------------------- the page
def write_header(link: str) -> str:
    """HEADER into an empty row 1 of the tab (bold, frozen). Never over a header already there."""
    spreadsheet_id, gid = gdoc_sheet.parse_link(link)
    g = google()
    tab, sheet_gid = tab_of(g, spreadsheet_id, gid)
    found = read(g, spreadsheet_id, tab)
    if any(found["header"]):
        missing = _missing(found["columns"])
        if missing:
            raise SheetError(f"Row 1 of “{tab}” already has a header, without: {', '.join(missing)}. "
                             "Add those columns by hand, or use an empty tab.")
        return f"“{tab}” already has the header."
    g.json("PUT", SHEETS + spreadsheet_id + "/values/" + _quote(tab) + "!A1", what="that sheet",
           params={"valueInputOption": "RAW"}, body={"values": [HEADER]})
    g.json("POST", SHEETS + spreadsheet_id + ":batchUpdate", what="that sheet", body={"requests": [
        {"repeatCell": {"range": {"sheetId": sheet_gid, "startRowIndex": 0, "endRowIndex": 1},
                        "cell": {"userEnteredFormat": {"textFormat": {"bold": True}}},
                        "fields": "userEnteredFormat.textFormat.bold"}},
        {"updateSheetProperties": {"properties": {"sheetId": sheet_gid, "gridProperties": {"frozenRowCount": 1}},
                                   "fields": "gridProperties.frozenRowCount"}}]})
    return f"The header is written in row 1 of “{tab}”."


def sheet_rows(link: str, rows_spec: str = "") -> dict:
    """Read the tab (free): rows to make, rows already made, rows whose paper cell is not a Drive link."""
    spreadsheet_id, gid = gdoc_sheet.parse_link(link)
    wanted = gdoc_sheet.parse_rows(rows_spec)
    g = google()
    tab, gid = tab_of(g, spreadsheet_id, gid)
    found = read(g, spreadsheet_id, tab)
    missing = _missing(found["columns"])
    if missing:
        raise SheetError(f"“{tab}” has no column for: {', '.join(missing)}. Press Write the header on an empty tab, "
                         "or add those columns.")
    rows = [r for r in found["rows"] if wanted is None or r["row"] in wanted]
    for row in rows:
        if not row["paper_id"] and row.get("paper_folder"):
            try:
                paper, key = from_folder(g, row["paper_folder"])
            except SheetError:
                continue                                     # a folder it cannot open: the row stays unlinked
            row["paper_id"], row["key_id"] = paper, row["key_id"] or key
    return {"spreadsheet_id": spreadsheet_id, "gid": gid, "tab": tab, "rows": rows,
            "ready": [r for r in rows if r["paper_id"] and not r["word"]],
            "done": [r for r in rows if r["paper_id"] and r["word"]],
            "unlinked": [r for r in rows if not r["paper_id"]], "columns": found["columns"]}


_ANSWERS_NAME = re.compile(r"answer|solution|(?<![a-z])key(?![a-z])|marking|scheme", re.I)


def from_folder(g: Google, folder: str) -> tuple[str, str]:
    """A Drive folder linked in the question paper cell (row 87, 16 Dec 2026): (its question paper, its
    solutions or ""). The solutions are the file whose name says so (answers, solutions, key, marking
    scheme); the question paper is the one other PDF, Word file or Google Doc. ("", "") when the folder
    holds something else."""
    listing = g.json("GET", DRIVE, params={"q": f"'{folder}' in parents and trashed = false",
                                           "fields": "files(id,name,mimeType)", "pageSize": "50",
                                           "supportsAllDrives": "true", "includeItemsFromAllDrives": "true"},
                     what="the folder linked in that row")
    files = [f for f in listing.get("files") or [] if f.get("mimeType") in (PDF_MIME, DOCX_MIME, GDOC_MIME)]
    answers = [f for f in files if _ANSWERS_NAME.search(str(f.get("name") or ""))]
    papers = [f for f in files if f not in answers]
    if len(papers) == 1 and len(answers) <= 1:
        return papers[0]["id"], answers[0]["id"] if answers else ""
    if not papers and len(answers) == 1:
        return answers[0]["id"], ""                      # one file: the paper solved in it
    return "", ""


def offered(pack: dict) -> bool:
    return TYPE in categories.type_ids(pack) and note_types.available(TYPE)


def answer_categories() -> list[dict]:
    return [p for p in categories.all_packs(include_disabled=False) if offered(p)]


def subject_id(pack: dict, text: str) -> str:
    """The category's subject the row names (by its id or name), else Auto Detect."""
    wanted = " ".join(str(text or "").lower().replace("&", "and").split())
    if not wanted:
        return "auto"
    aliases = {"maths": "mathematics", "math": "mathematics", "sst": "social science", "evs": "science"}
    wanted = aliases.get(wanted, wanted)
    for choice in categories.subject_choices(pack, note_types.get(TYPE)):
        names = {choice["id"].replace("_", " "), " ".join(str(choice["label"]).lower().split())}
        names |= {re.sub(r"\s*\(.*\)$", "", n) for n in names}
        if wanted in names:
            return choice["id"]
    return "auto"


def enqueue(category: str, link: str, rows_spec: str, folder_link: str) -> tuple[int, int]:
    """One answer-copy run per chosen row without a Word file. Returns (added, already waiting)."""
    pack = categories.get(category)
    if not pack or pack.get("enabled") is not True or not offered(pack):
        raise SheetError("Choose a category that makes solved answer copies.")
    target = folder_id(folder_link)
    found = sheet_rows(link, rows_spec)
    if not found["ready"]:
        raise SheetError("No row needs a copy: every chosen row already has a Word file, or has no Drive link "
                         "to its question paper.")
    if len(found["ready"]) > MAX_ROWS:
        raise SheetError(f"Choose at most {MAX_ROWS} rows at a time.")
    g = google()
    folder = g.json("GET", f"{DRIVE}/{target}", params={"fields": "id,name,mimeType", "supportsAllDrives": "true"},
                    what="the Drive folder")
    if folder.get("mimeType") != FOLDER_MIME:
        raise SheetError("That Drive link is not a folder. Paste the link of the folder for the copies.")
    defaults = note_types.option_defaults(TYPE)
    added = waiting = 0
    marked = []
    for row in found["ready"]:
        sheet = {"spreadsheet_id": found["spreadsheet_id"], "gid": found["gid"], "tab": found["tab"],
                 "row": row["row"], "paper_id": row["paper_id"], "key_id": row["key_id"] or "",
                 "folder_id": target, "folder_name": folder.get("name", ""),
                 **{k: row[k] for k in ("board", "class", "subject", "year")}}
        options = {**defaults, "paper_title": row["title"][:160], "sheet": sheet}
        make_service.check(category, TYPE, subject_id(pack, row["subject"]), "auto", options)
        payload = {"category": category, "note_type": TYPE, "subject": subject_id(pack, row["subject"]),
                   "language": "auto", "options": options, "file": ""}
        title = row["title"] or " ".join(x for x in (row["board"], class_folder(row["class"]), row["subject"],
                                                     row["year"]) if x) or f"Row {row['row']}"
        key = "answer-sheet-" + hashlib.sha256(json.dumps(
            [found["spreadsheet_id"], row["row"], row["paper_id"], row["key_id"], target]).encode()).hexdigest()[:24]
        _entry, created = job_queue.submit("new_notes", f"{title[:140]} (row {row['row']})", payload, key=key)
        added += int(created)
        waiting += int(not created)
        if created:
            marked += [(row["row"], found["columns"]["status"], WAITING), (row["row"], found["columns"]["problem"], "")]
    try:
        write_cells(g, found["spreadsheet_id"], found["tab"], marked)
    except Exception as exc:  # noqa: BLE001 - the copies are queued; the status shows up when each starts
        log.warning("answer sheet: status not written: %s", exc)
    return added, waiting


# ----------------------------------------------------------- the run
def fetch(g: Google, run_id: int, options: dict, folder: Path) -> dict:
    """The row's paper (and solutions) from Drive into the run's input folder; the run's options name them."""
    from . import answer_service

    sheet = options["sheet"]
    limit = int((note_types.get(TYPE) or {}).get("max_file_mb", 100))
    stored, digests = {}, {}
    for role, ident in (("paper", sheet.get("paper_id")), ("key", sheet.get("key_id"))):
        if not ident or (role == "key" and ident == sheet.get("paper_id")):
            continue
        what = "the question paper" if role == "paper" else "the solutions file"
        meta = g.json("GET", f"{DRIVE}/{ident}", params={"fields": "name,mimeType,size", "supportsAllDrives": "true"},
                      what=f"{what} of row {sheet['row']}")
        name, mime = str(meta.get("name") or role), str(meta.get("mimeType") or "")
        if mime == GDOC_MIME:
            data = g.call("GET", f"{DRIVE}/{ident}/export", params={"mimeType": DOCX_MIME}, what=what).content
            name = re.sub(r"\.docx$", "", name, flags=re.I) + ".docx"
        elif mime in (PDF_MIME, DOCX_MIME) or name.lower().endswith((".pdf", ".docx")):
            data = g.call("GET", f"{DRIVE}/{ident}", params={"alt": "media", "supportsAllDrives": "true"},
                          what=what).content
        else:
            raise SheetError(f"{name} (row {sheet['row']}) is not a PDF or Word file. Link {what} as a PDF, "
                             "a Word (.docx) file or a Google Doc.")
        try:
            answer_service._usable(role, name, data, limit)
        except make_service.FormError as exc:
            raise SheetError(str(exc)) from None
        digest = hashlib.sha256(data).hexdigest()
        if role == "key" and digest == digests.get("paper"):
            continue                                             # the same file twice: a solved paper
        digests[role] = digest
        stored[role] = answer_service._stored(role, name)
        target = folder / "input" / stored[role]
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    kept = {**options, "files": list(stored.values()), "paper_file": stored["paper"], "key_file": stored.get("key", "")}
    db.execute("UPDATE runs SET options_json=? WHERE id=?", (json.dumps(kept, ensure_ascii=False), run_id))
    return kept


def _same_paper(g: Google, row: dict | None, sheet: dict) -> bool:
    """Whether the row still links the paper the run was made from. A row whose paper cell links a
    folder (row 87, 16 Dec 2026) is compared by the paper that folder holds now: the run keeps that
    paper's file, and the row only the folder."""
    if row is None:
        return False
    if row["paper_id"]:
        return row["paper_id"] == sheet["paper_id"]
    if not row.get("paper_folder"):
        return False
    try:
        return from_folder(g, row["paper_folder"])[0] == sheet["paper_id"]
    except SheetError:
        return False


def mark(g: Google, sheet: dict, status: str, problem: str = "", links: dict | None = None) -> str:
    """The row's Status and Problem (and links), only while the row still links the same paper.
    Returns "" or why the links were not written."""
    current = read(g, sheet["spreadsheet_id"], sheet["tab"])
    row = next((r for r in current["rows"] if r["row"] == sheet["row"]), None)
    if not _same_paper(g, row, sheet):
        return f"not written: row {sheet['row']} no longer links the same question paper"
    columns = current["columns"]
    if any(role not in columns for role in OURS):
        return "not written: the tab has no Status, Word file, PDF or Problem column"
    cells = [(sheet["row"], columns["status"], status), (sheet["row"], columns["problem"], _cell(problem)[:1500])]
    skipped = []
    for role, url in (links or {}).items():
        held = row[role]
        if held and file_id(held) != file_id(url):
            skipped.append(f"{gdoc_sheet.letter(columns[role])}{sheet['row']}")
            continue
        cells.append((sheet["row"], columns[role], url))
    write_cells(g, sheet["spreadsheet_id"], sheet["tab"], cells)
    return f"not written: {', '.join(skipped)} hold{'s' if len(skipped) == 1 else ''} something else" if skipped else ""


def _escape(text: str) -> str:
    return str(text).replace("\\", "\\\\").replace("'", "\\'")


def subfolder(g: Google, parent: str, name: str) -> str:
    found = g.json("GET", DRIVE, what="the Drive folder", params={
        "q": f"'{parent}' in parents and name='{_escape(name)}' and mimeType='{FOLDER_MIME}' and trashed=false",
        "fields": "files(id)", "supportsAllDrives": "true", "includeItemsFromAllDrives": "true", "pageSize": 1})
    if found.get("files"):
        return found["files"][0]["id"]
    made = g.json("POST", DRIVE, params={"fields": "id", "supportsAllDrives": "true"}, what="the Drive folder",
                  body={"name": name, "mimeType": FOLDER_MIME, "parents": [parent]})
    return made["id"]


def place(g: Google, root: str, names: list[str]) -> str:
    """Board / Class / Subject under the root folder, made when missing (one at a time on this computer)."""
    with _folder_lock:
        current = root
        for name in names:
            current = subfolder(g, current, name)
    return current


def upload(g: Google, path: Path, mime: str, parent: str, paper_id: str) -> str:
    """The file into ``parent``; the earlier copy from the same paper is replaced (same link). Its link."""
    found = g.json("GET", DRIVE, what="the Drive folder", params={
        "q": f"'{parent}' in parents and mimeType='{mime}' and trashed=false and "
             f"appProperties has {{ key='{PAPER_PROPERTY}' and value='{_escape(paper_id)}' }}",
        "fields": "files(id)", "supportsAllDrives": "true", "includeItemsFromAllDrives": "true", "pageSize": 1})
    meta = {"name": path.name}
    params = {"uploadType": "resumable", "supportsAllDrives": "true", "fields": "id,webViewLink"}
    if found.get("files"):
        start = g.call("PATCH", f"{UPLOAD}/{found['files'][0]['id']}", params=params, body=meta,
                       headers={"X-Upload-Content-Type": mime}, what="the Drive folder")
    else:
        start = g.call("POST", UPLOAD, params=params, what="the Drive folder",
                       body={**meta, "parents": [parent], "appProperties": {PAPER_PROPERTY: paper_id}},
                       headers={"X-Upload-Content-Type": mime})
    where = start.headers.get("Location") or start.headers.get("location")
    if not where:
        raise SheetError("Google did not start the upload.")
    done = g.call("PUT", where, data=path.read_bytes(), headers={"Content-Type": mime}, what="the Drive folder")
    made = done.json()
    return made.get("webViewLink") or f"https://drive.google.com/file/d/{made['id']}/view"


# Notes about the file, not the copy: the copy prints the marks the file prints, and a solutions file often
# prints none, or a paper lets students choose questions (15 Dec 2026: 27 of the 40 rows marked "needs a
# look" said only this). They stay on the run's page; the sheet's Problem column is what a person must fix.
NOT_THE_COPY = ("Marks", "Part marks")


def problems(report: dict) -> list[str]:
    return [f"{c['check']}: {c.get('detail', '')}".strip(": ") for c in report.get("checks") or []
            if isinstance(c, dict) and c.get("result") not in ("ok", "advice", "info", None, "")
            and c.get("check") not in NOT_THE_COPY]


def deliver(g: Google, options: dict, result, say) -> dict:
    """After the copy: the Word file and the PDF into Drive, their links and the status into the row.
    Never raises; returns {"problem"} in plain words when something did not go through."""
    sheet = options["sheet"]
    try:
        if result.state != "complete":
            mark(g, sheet, FAILED, result.message)
            return {"problem": ""}
        word = next((Path(o["path"]) for o in result.outputs if str(o["path"]).lower().endswith(".docx")), None)
        pdf = next((Path(o["path"]) for o in result.outputs if str(o["path"]).lower().endswith(".pdf")), None)
        paper = result.report.get("paper") or {}
        names = [_clean(sheet.get("board") or paper.get("board")) or "Other board",
                 _clean(class_folder(sheet.get("class") or paper.get("class") or "")) or "Other class",
                 _clean(sheet.get("subject") or paper.get("subject")) or "Other subject"]
        say("Saving the Word file and the PDF in Drive: " + " / ".join([sheet.get("folder_name") or "the folder", *names]))
        where = place(g, sheet["folder_id"], names)
        links = {"word": upload(g, word, DOCX_MIME, where, sheet["paper_id"])} if word else {}
        if pdf:
            links["pdf"] = upload(g, pdf, PDF_MIME, where, sheet["paper_id"])
        found = [] if result.report.get("verdict") == "passed" else problems(result.report)
        refused = mark(g, sheet, LOOK if found else DONE, " | ".join(found), links)
        if refused:
            return {"problem": f"Saved in Drive, but its links were {refused}.", "links": links}
        if not pdf:
            return {"problem": "The PDF was not made, so only the Word file is in Drive.", "links": links}
        say(f"Saved in Drive and the links written into row {sheet['row']}")
        return {"problem": "", "links": links}
    except Exception as exc:  # noqa: BLE001 - the copy itself is kept; Try again saves it again
        log.exception("answer sheet row %s", sheet.get("row"))
        words = str(exc) if isinstance(exc, SheetError) else type(exc).__name__
        return {"problem": f"The copy is made, but it was not saved in Drive or the sheet ({words}). "
                           "Try again saves it, using this copy."}
