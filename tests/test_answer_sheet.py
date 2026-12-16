"""Solved answer copies from a sheet (answer_sheet.py): the header, Check rows, one run per row, the files
from Drive, the copy saved under Board / Class / Subject and its links written into the row. Google is a fake
here and the answer copy itself is a stand-in: nothing is paid."""
from __future__ import annotations

import json
import re
import urllib.parse
from pathlib import Path

import pytest

from note_studio import answer_service, answer_sheet, db, job_queue
from note_studio.engines import answers as answers_engine

SHEET_ID = "1RKrC8E2rb97OWxHMMw_5E4fbRU4zUMZiqAJ83YB7WsE"
LINK = f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/edit?usp=sharing"
ROOT = "1AOXYJqtvR0qS1sPnFWKP66ki0N2zqixx"
FOLDER_LINK = f"https://drive.google.com/drive/folders/{ROOT}?usp=sharing"
PAPER = "1PaperPaperPaperPaperPaperPaper01"
KEY = "1KeyKeyKeyKeyKeyKeyKeyKeyKeyKey001"
GDOC = "1GoogleDocGoogleDocGoogleDoc00001"
PDF_BYTES = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"


def _docx() -> bytes:
    import io
    import zipfile

    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as archive:
        archive.writestr("[Content_Types].xml", "<Types/>")
        archive.writestr("word/document.xml", "<w:document xmlns:w='w'><w:body/></w:document>")
    return out.getvalue()


DOCX_BYTES = _docx()


class Response:
    def __init__(self, status=200, body=None, content=None, headers=None):
        self.status_code = status
        self._body = body
        self.content = content if content is not None else (json.dumps(body).encode() if body is not None else b"")
        self.headers = headers or {}

    def json(self):
        return self._body if self._body is not None else json.loads(self.content or b"{}")


class FakeGoogle:
    """A sheet tab (cells with text and links) and a Drive (folders, files with appProperties)."""

    def __init__(self):
        self.rows: list[list[dict]] = [[]]
        self.requests: list[dict] = []
        self.drive = {ROOT: {"name": "Anwer copy", "mimeType": answer_sheet.FOLDER_MIME, "parents": []},
                      PAPER: {"name": "CBSE 10 Science 2020.pdf", "mimeType": "application/pdf", "data": PDF_BYTES},
                      KEY: {"name": "Solutions.pdf", "mimeType": "application/pdf", "data": PDF_BYTES + b"key"},
                      GDOC: {"name": "Paper as a Doc", "mimeType": answer_sheet.GDOC_MIME}}
        self.refused: set[str] = set()
        self.uploads: dict = {}
        self.made = 0

    # ---- the sheet
    def put_row(self, number: int, values: list, links: dict | None = None):
        while len(self.rows) < number:
            self.rows.append([])
        self.rows[number - 1] = [{"formattedValue": v} for v in values]
        for index, url in (links or {}).items():
            self.rows[number - 1][index]["hyperlink"] = url

    def text(self, number: int, index: int) -> str:
        row = self.rows[number - 1]
        return row[index]["formattedValue"] if index < len(row) else ""

    def _set(self, number: int, index: int, value: str):
        while len(self.rows) < number:
            self.rows.append([])
        row = self.rows[number - 1]
        while len(row) <= index:
            row.append({"formattedValue": ""})
        row[index] = {"formattedValue": value[1:] if value.startswith("'") else value}

    # ---- the calls
    def request(self, method, url, params=None, json=None, data=None, headers=None, timeout=None):
        params = params or {}
        if url.startswith(answer_sheet.SHEETS):
            return self._sheets(method, url[len(answer_sheet.SHEETS) + len(SHEET_ID):], params, json)
        if url.startswith("https://upload.fake/"):
            return self._finish_upload(url, data)
        if url.startswith(answer_sheet.UPLOAD):
            return self._start_upload(method, url[len(answer_sheet.UPLOAD):].strip("/"), json, headers)
        return self._drive(method, url[len(answer_sheet.DRIVE):].strip("/"), params, json)

    def _sheets(self, method, path, params, body):
        if method == "GET" and "includeGridData" in params:
            return Response(body={"sheets": [{"data": [{"rowData": [{"values": r} for r in self.rows]}]}]})
        if method == "GET":
            return Response(body={"sheets": [{"properties": {"title": "Sheet1", "sheetId": 0, "index": 0}}]})
        if path.startswith("/values/") and method == "PUT":
            for index, value in enumerate(body["values"][0]):
                self._set(1, index, value)
            return Response(body={})
        if path == "/values:batchUpdate":
            for item in body["data"]:
                cell = re.search(r"!([A-Z]+)(\d+)$", item["range"])
                self._set(int(cell.group(2)), ord(cell.group(1)) - 65, item["values"][0][0])
            return Response(body={})
        self.requests += body["requests"]
        return Response(body={})

    def _drive(self, method, path, params, body):
        ident = path.split("/")[0]
        if ident in self.refused:
            return Response(403, {"error": {"message": "The caller does not have permission"}})
        if method == "GET" and not path:
            q = params["q"]
            parent = re.search(r"'([^']+)' in parents", q).group(1)
            if "mimeType=" not in q:                       # everything in a folder (a paper's folder)
                return Response(body={"files": [{"id": k, "name": f["name"], "mimeType": f["mimeType"]}
                                                for k, f in self.drive.items() if parent in f.get("parents", [])]})
            name = re.search(r"name='((?:[^'\\]|\\.)*)'", q)
            value = re.search(r"value='([^']*)'", q)
            mime = re.search(r"mimeType='([^']*)'", q).group(1)
            found = [{"id": k} for k, f in self.drive.items()
                     if parent in f.get("parents", []) and f["mimeType"] == mime
                     and (name is None or f["name"] == name.group(1).replace("\\'", "'"))
                     and (value is None or f.get("appProperties", {}).get(answer_sheet.PAPER_PROPERTY) == value.group(1))]
            return Response(body={"files": found[:1]})
        if method == "POST" and not path:
            self.made += 1
            new = f"folder{self.made:03d}"
            self.drive[new] = {"name": body["name"], "mimeType": body["mimeType"], "parents": body["parents"]}
            return Response(body={"id": new})
        if path.endswith("/export"):
            return Response(content=DOCX_BYTES)
        if params.get("alt") == "media":
            return Response(content=self.drive[ident]["data"])
        found = self.drive.get(ident)
        return Response(body={"id": ident, "name": found["name"], "mimeType": found["mimeType"]}) if found \
            else Response(404, {"error": {"message": "File not found"}})

    def _start_upload(self, method, ident, body, headers):
        session = f"https://upload.fake/{len(self.uploads)}"
        self.uploads[session] = {"method": method, "id": ident, "meta": body, "mime": headers["X-Upload-Content-Type"]}
        return Response(body={}, headers={"Location": session})

    def _finish_upload(self, url, data):
        job = self.uploads[url]
        if job["method"] == "PATCH":
            ident = job["id"]
            self.drive[ident].update(name=job["meta"]["name"], data=data)
        else:
            self.made += 1
            ident = f"file{self.made:03d}"
            self.drive[ident] = {**job["meta"], "mimeType": job["mime"], "data": data}
        return Response(body={"id": ident, "webViewLink": f"https://drive.google.com/file/d/{ident}000000000000000/view"})

    def path_of(self, ident: str) -> str:
        names = []
        while ident in self.drive and ident != ROOT:
            names.insert(0, self.drive[ident]["name"])
            ident = (self.drive[ident].get("parents") or [ROOT])[0]
        return "/".join(names)


@pytest.fixture
def google(monkeypatch):
    from note_studio import app as app_module

    app_module._prepare()                      # the categories (Foundation offers answer copies)
    db.set_setting(job_queue.HOLD_KEY, "paused")   # what these tests queue is looked at, never started
    fake = FakeGoogle()
    monkeypatch.setattr(answer_sheet, "google", lambda: answer_sheet.Google(fake))
    return fake


def _header(fake):
    fake.rows[0] = [{"formattedValue": h} for h in answer_sheet.HEADER]


def _row(fake, number, board="CBSE", klass="10", subject="Science", year="2020", paper=PAPER, key="", title="",
         word=""):
    links = {4: f"https://drive.google.com/file/d/{paper}/view?usp=sharing"} if paper else {}
    if key:
        links[5] = f"https://drive.google.com/file/d/{key}/view"
    fake.put_row(number, [board, klass, subject, year, "Paper" if paper else "", "Solutions" if key else "", title,
                          "", word, "", ""], links)


# ------------------------------------------------------------ links and names
def test_links_header_names_and_class_folders():
    assert answer_sheet.file_id(f"https://drive.google.com/file/d/{PAPER}/view?usp=sharing") == PAPER
    assert answer_sheet.file_id(f"https://docs.google.com/document/d/{GDOC}/edit") == GDOC
    assert answer_sheet.file_id(f"https://drive.google.com/open?id={PAPER}") == PAPER
    assert answer_sheet.file_id("see the paper") == ""
    assert answer_sheet.folder_id(FOLDER_LINK) == ROOT
    with pytest.raises(answer_sheet.SheetError):
        answer_sheet.folder_id(f"https://drive.google.com/file/d/{PAPER}/view")
    assert [answer_sheet.role_of(h) for h in answer_sheet.HEADER] == list(answer_sheet.ROLES)
    assert answer_sheet.role_of("Question paper link") == "paper" and answer_sheet.role_of("PDF link") == "pdf"
    assert [answer_sheet.class_folder(c) for c in ("10", "Class 12", "12th", "XII")] == \
        ["Class 10", "Class 12", "Class 12", "XII"]


def test_a_folder_linked_as_the_paper_gives_its_paper_and_its_solutions(google):
    """Row 87 (16 Dec 2026): the paper cell linked a folder holding the question paper and its answers."""
    _header(google)
    folder, paper, answers = "1FolderFolderFolderFolderFolder01", "1HindiPaperHindiPaperHindiPaper1", "1HindiBookHindiBookHindiBook0001"
    google.drive[folder] = {"name": "Hindi_Elective_2026", "mimeType": answer_sheet.FOLDER_MIME, "parents": []}
    google.drive[paper] = {"name": "CBSE_Class 12_2026_Hindi Elective.pdf", "mimeType": answer_sheet.PDF_MIME,
                           "parents": [folder], "data": PDF_BYTES}
    google.drive[answers] = {"name": "CBSE_Class_12_Hindi_Elective_2026_Complete_AnswersBook.docx",
                             "mimeType": answer_sheet.DOCX_MIME, "parents": [folder], "data": DOCX_BYTES}
    google.put_row(2, ["CBSE", "12", "Hindi (Elective)", "2026", "Hindi_Elective_2026", "", "", "", "", "", ""],
                   {4: f"https://drive.google.com/drive/folders/{folder}?usp=drive_link"})
    found = answer_sheet.sheet_rows(LINK)
    assert [(r["paper_id"], r["key_id"]) for r in found["ready"]] == [(paper, answers)]
    google.drive["1SecondPaperSecondPaperSecond001"] = {"name": "Set 2.pdf", "mimeType": answer_sheet.PDF_MIME,
                                                        "parents": [folder]}
    assert [r["row"] for r in answer_sheet.sheet_rows(LINK)["unlinked"]] == [2]      # which paper: unclear


def test_the_row_subject_picks_the_category_subject(google):
    from note_studio import categories

    pack = categories.get("foundation")
    assert [answer_sheet.subject_id(pack, s) for s in ("Science", "maths", "SST", "Social Science", "Urdu", "")] == \
        ["science", "mathematics", "social_science", "social_science", "auto", "auto"]


# ------------------------------------------------------------ the header and Check rows
def test_the_header_goes_into_an_empty_row_one_only(google):
    assert answer_sheet.write_header(LINK) == "The header is written in row 1 of “Sheet1”."
    assert [c["formattedValue"] for c in google.rows[0]] == answer_sheet.HEADER
    assert any("repeatCell" in r for r in google.requests) and any("updateSheetProperties" in r for r in google.requests)
    assert answer_sheet.write_header(LINK) == "“Sheet1” already has the header."

    google.rows[0] = [{"formattedValue": "Name"}, {"formattedValue": "Question paper"}]
    with pytest.raises(answer_sheet.SheetError, match="already has a header, without: Status, Word file, PDF, Problem"):
        answer_sheet.write_header(LINK)
    assert google.rows[0][0]["formattedValue"] == "Name"                     # never written over


def test_check_rows_lists_what_would_be_made(google):
    _header(google)
    _row(google, 2)
    _row(google, 3, word="https://drive.google.com/file/d/1DoneDoneDoneDoneDoneDoneDone01/view")
    google.put_row(4, ["CBSE", "10", "Maths", "2021", "paper is on the desk"])
    _row(google, 5, key=KEY)
    google.put_row(6, ["ICSE"])                                              # no paper: not a row to make
    found = answer_sheet.sheet_rows(LINK)
    assert [r["row"] for r in found["ready"]] == [2, 5]
    assert [r["row"] for r in found["done"]] == [3] and [r["row"] for r in found["unlinked"]] == [4]
    assert found["ready"][1]["key_id"] == KEY
    assert [r["row"] for r in answer_sheet.sheet_rows(LINK, "5-9")["ready"]] == [5]


def test_check_rows_asks_for_the_header_first(google):
    google.rows[0] = [{"formattedValue": "Question paper"}]
    with pytest.raises(answer_sheet.SheetError, match="no column for: Status, Word file, PDF, Problem"):
        answer_sheet.sheet_rows(LINK)


# ------------------------------------------------------------ Make answer copies
def test_each_row_becomes_its_own_answer_copy_in_the_notes_lane(google):
    _header(google)
    _row(google, 2, title="SCIENCE — CBSE CLASS 10 · 2020")
    _row(google, 3, board="ICSE", subject="Maths", key=KEY)
    added, waiting = answer_sheet.enqueue("foundation", LINK, "", FOLDER_LINK)
    assert (added, waiting) == (2, 0)
    items = db.query("SELECT * FROM job_queue ORDER BY id")
    assert [(i["lane"], i["kind"]) for i in items] == [("notes", "new_notes")] * 2
    first, second = (json.loads(i["payload_json"]) for i in items)
    assert first["note_type"] == "answer_copy" and first["language"] == "auto" and first["subject"] == "science"
    assert second["subject"] == "mathematics"
    assert first["options"]["paper_title"] == "SCIENCE — CBSE CLASS 10 · 2020"
    assert first["options"]["sheet"] == {
        "spreadsheet_id": SHEET_ID, "gid": 0, "tab": "Sheet1", "row": 2, "paper_id": PAPER, "key_id": "",
        "folder_id": ROOT, "folder_name": "Anwer copy", "board": "CBSE", "class": "10", "subject": "Science",
        "year": "2020"}
    assert second["options"]["sheet"]["key_id"] == KEY
    assert items[1]["title"] == "ICSE Class 10 Maths 2020 (row 3)"
    assert google.text(2, 7) == google.text(3, 7) == answer_sheet.WAITING

    assert answer_sheet.enqueue("foundation", LINK, "", FOLDER_LINK) == (0, 2)   # a second press adds nothing


def test_make_needs_a_folder_and_a_row_to_make(google):
    _header(google)
    with pytest.raises(answer_sheet.SheetError, match="No row needs a copy"):
        answer_sheet.enqueue("foundation", LINK, "", FOLDER_LINK)
    _row(google, 2)
    with pytest.raises(answer_sheet.SheetError, match="/folders/"):
        answer_sheet.enqueue("foundation", LINK, "", "")
    with pytest.raises(answer_sheet.SheetError, match="not a folder"):
        answer_sheet.enqueue("foundation", LINK, "", f"https://drive.google.com/drive/folders/{PAPER}")
    with pytest.raises(answer_sheet.SheetError, match="makes solved answer copies"):
        answer_sheet.enqueue("no-such", LINK, "", FOLDER_LINK)


# ------------------------------------------------------------ the run
def _copy(folder: Path, verdict="passed", state="complete", checks=None):
    word, pdf = folder / "CBSE_Class10_Science_2020_Answer_Copy.docx", folder / "CBSE_Class10_Science_2020_Answer_Copy.pdf"
    word.write_bytes(b"PK-word")
    pdf.write_bytes(PDF_BYTES)
    if checks is None:
        checks = [{"check": "Every question of the file read", "result": "attention",
                   "detail": "Questions 4 to 9 missing."}] if verdict != "passed" else []
    return answers_engine.Result(
        state=state, outputs=[{"path": str(word), "label": "Word file", "kind": "docx"},
                              {"path": str(pdf), "label": "PDF", "kind": "pdf"}] if state == "complete" else [],
        cost_inr=3.5, message="Done" if state == "complete" else "PW AI could not read the question paper.",
        report={"verdict": verdict, "paper": {"board": "CBSE", "class": "10", "subject": "Science"}, "checks": checks},
        questions=3)


@pytest.fixture
def made(monkeypatch):
    """The answer copy itself, stood in: what it was given, and what it returns."""
    seen = {"calls": [], "verdict": "passed", "state": "complete"}

    def make(paper, key, folder, settings, **_kw):
        seen["calls"].append({"paper": paper, "key": key, "title": settings.title})
        return _copy(Path(folder), seen["verdict"], seen["state"], seen.get("checks"))

    monkeypatch.setattr(answer_service.answers_engine, "make", make)
    return seen


def _queued_run(google, row=2, keep_row=False, **row_values) -> dict:
    _header(google)
    if not keep_row:
        _row(google, row, **row_values)
    answer_sheet.enqueue("foundation", LINK, str(row), FOLDER_LINK)
    db.execute("UPDATE job_queue SET state='done'")                     # the queue item becomes this run
    item = db.query("SELECT * FROM job_queue ORDER BY id DESC LIMIT 1")[0]
    payload = json.loads(item["payload_json"])
    run_id = db.create_run("answers", title=item["title"], note_type="answer_copy", category="foundation",
                           subject=payload["subject"], language="auto", source="answers",
                           options={**payload["options"], "file": ""})
    from note_studio import make_service

    folder = make_service.run_dir(run_id)
    folder.mkdir(parents=True, exist_ok=True)
    db.execute("UPDATE runs SET run_dir=?, state='running' WHERE id=?", (str(folder), run_id))
    return db.query("SELECT * FROM runs WHERE id=?", (run_id,))[0]


def _again(run_id: int) -> dict:
    return db.query("SELECT * FROM runs WHERE id=?", (run_id,))[0]


def test_a_row_is_made_saved_under_board_class_subject_and_its_links_written(google, made):
    run = _queued_run(google, key=KEY)
    answer_service.execute(run)
    done = _again(run["id"])

    assert done["state"] == "complete", done["message"]
    options = json.loads(done["options_json"])
    assert options["paper_file"] == "paper - CBSE 10 Science 2020.pdf" and options["key_file"] == "key - Solutions.pdf"
    assert (Path(done["run_dir"]) / "input" / options["paper_file"]).read_bytes() == PDF_BYTES
    assert made["calls"][0]["paper"][0] == "CBSE 10 Science 2020.pdf" and made["calls"][0]["key"][0] == "Solutions.pdf"

    files = {k: f for k, f in google.drive.items() if "appProperties" in f}          # what NoteCraft saved
    assert sorted(google.path_of(k) for k in files) == [
        "CBSE/Class 10/Science/CBSE_Class10_Science_2020_Answer_Copy.docx",
        "CBSE/Class 10/Science/CBSE_Class10_Science_2020_Answer_Copy.pdf"]
    assert all(f["appProperties"] == {answer_sheet.PAPER_PROPERTY: PAPER} for f in files.values())
    word_link, pdf_link = google.text(2, 8), google.text(2, 9)
    assert word_link.startswith("https://drive.google.com/file/d/") and pdf_link.startswith("https://drive.google.com/file/d/")
    assert (google.text(2, 7), google.text(2, 10)) == (answer_sheet.DONE, "")
    steps = [e["text"] for e in db.query("SELECT text FROM run_events WHERE run_id=?", (run["id"],))]
    assert any("Saving the Word file and the PDF in Drive: Anwer copy / CBSE / Class 10 / Science" in s for s in steps)

    # Made again (Try again): the same Drive files are replaced, so the row's links stay the same.
    folders = sum(1 for f in google.drive.values() if f["mimeType"] == answer_sheet.FOLDER_MIME)
    google._set(2, 8, "")
    google._set(2, 9, "")
    again = _queued_run(google)
    answer_service.execute(again)
    assert sum(1 for f in google.drive.values() if f["mimeType"] == answer_sheet.FOLDER_MIME) == folders
    assert {k for k, f in google.drive.items() if "appProperties" in f} == set(files)
    assert (google.text(2, 8), google.text(2, 9)) == (word_link, pdf_link)


def test_a_copy_that_needs_a_look_says_so_in_its_row(google, made):
    made["verdict"] = "needs_attention"
    run = _queued_run(google, board="", klass="", subject="")             # folders from the paper itself
    answer_service.execute(run)
    assert _again(run["id"])["state"] == "needs_attention"
    assert google.text(2, 7) == answer_sheet.LOOK
    assert google.text(2, 10) == "Every question of the file read: Questions 4 to 9 missing."
    assert any(google.path_of(k).startswith("CBSE/Class 10/Science/") for k in google.drive)


def test_notes_about_the_files_marks_stay_on_the_run_page_and_out_of_the_sheet():
    """15 Dec 2026: 27 of the 40 rows marked "needs a look" said only that the file prints no marks, or that a
    paper's choices add up to more than its maximum; the copy prints the marks the file prints."""
    report = {"checks": [
        {"check": "Marks", "result": "attention", "detail": "No marks were read for question 30."},
        {"check": "Part marks", "result": "attention", "detail": "Question 9: the parts add up to 7.5 marks."},
        {"check": "Every question answered", "result": "ok", "detail": "All answered."},
        {"check": "Every part answered", "result": "attention", "detail": "Q.28: no answer found for part (b)"}]}
    assert answer_sheet.problems(report) == ["Every part answered: Q.28: no answer found for part (b)"]
    assert answer_sheet.problems({"checks": report["checks"][:3]}) == []


def test_a_copy_whose_only_notes_are_about_marks_is_done_in_its_row(google, made):
    made["verdict"] = "needs_attention"
    made["checks"] = [{"check": "Marks", "result": "attention", "detail": "No marks were read for question 1."}]
    run = _queued_run(google, board="", klass="", subject="")
    answer_service.execute(run)
    assert google.text(2, 7) == answer_sheet.DONE and google.text(2, 10) == ""


def test_a_row_whose_paper_cell_links_a_folder_gets_its_links(google, made):
    """Row 87 (16 Dec 2026): made and saved in Drive, but "its links were not written: row 87 no longer
    links the same question paper": the run kept the paper found in the folder, the row links the folder."""
    _header(google)
    folder, paper, answers = "1FolderFolderFolderFolderFolder01", "1HindiPaperHindiPaperHindiPaper1", "1HindiBookHindiBookHindiBook0001"
    google.drive[folder] = {"name": "Hindi_Elective_2026", "mimeType": answer_sheet.FOLDER_MIME, "parents": []}
    google.drive[paper] = {"name": "CBSE_Class 12_2026_Hindi Elective.pdf", "mimeType": answer_sheet.PDF_MIME,
                           "parents": [folder], "data": PDF_BYTES}
    google.drive[answers] = {"name": "CBSE_Class_12_Hindi_Elective_2026_Complete_AnswersBook.docx",
                             "mimeType": answer_sheet.DOCX_MIME, "parents": [folder], "data": DOCX_BYTES}
    google.put_row(2, ["CBSE", "12", "Hindi (Elective)", "2026", "Hindi_Elective_2026", "", "", "", "", "", ""],
                   {4: f"https://drive.google.com/drive/folders/{folder}?usp=drive_link"})
    run = _queued_run(google, keep_row=True)
    answer_service.execute(run)
    done = _again(run["id"])
    assert done["state"] == "complete", done["message"]
    assert google.text(2, 7) == answer_sheet.DONE
    assert google.text(2, 8).startswith("https://") and google.text(2, 9).startswith("https://")

    google.drive[paper]["parents"] = []                     # the folder now holds another paper: never written over
    google.drive["1OtherPaperOtherPaperOtherPap001"] = {"name": "Another.pdf", "mimeType": answer_sheet.PDF_MIME,
                                                        "parents": [folder], "data": PDF_BYTES}
    sheet = json.loads(done["options_json"])["sheet"]
    assert "no longer links the same question paper" in answer_sheet.mark(answer_sheet.google(), sheet, "x")


def test_a_paper_drive_will_not_open_fails_the_row_in_plain_words(google, made):
    google.refused.add(PAPER)
    run = _queued_run(google)
    answer_service.execute(run)
    done = _again(run["id"])
    assert done["state"] == "failed" and "question paper of row 2" in done["error"]
    assert made["calls"] == []                                             # nothing paid
    assert google.text(2, 7) == answer_sheet.FAILED and "question paper of row 2" in google.text(2, 10)


def test_a_google_doc_paper_is_taken_as_a_word_file(google, made):
    run = _queued_run(google, paper=GDOC)
    answer_service.execute(run)
    assert made["calls"][0]["paper"] == ("Paper as a Doc.docx", DOCX_BYTES)


def test_a_copy_that_did_not_finish_marks_its_row(google, made):
    made["state"] = "failed"
    run = _queued_run(google)
    answer_service.execute(run)
    assert _again(run["id"])["state"] == "failed"
    assert google.text(2, 7) == answer_sheet.FAILED
    assert google.text(2, 10) == "PW AI could not read the question paper."
    assert not any(f["mimeType"] == answer_sheet.PDF_MIME for f in google.drive.values() if "appProperties" in f)


def test_a_row_changed_meanwhile_or_a_filled_cell_is_never_written_over(google, made):
    run = _queued_run(google)
    google._set(2, 8, "kept by the team")                                  # the Word file cell was filled by hand
    answer_service.execute(run)
    done = _again(run["id"])
    assert done["state"] == "needs_attention" and "I2 holds something else" in done["message"]
    assert google.text(2, 8) == "kept by the team" and google.text(2, 9).startswith("https://drive.google.com/")

    run = _queued_run(google, row=3)
    _row(google, 3, paper=KEY)                                              # the row now links another paper
    answer_service.execute(run)
    done = _again(run["id"])
    assert "no longer links the same question paper" in done["message"]
    assert google.text(3, 8) == "" and google.text(3, 7) == ""


def test_a_drive_that_refuses_the_upload_keeps_the_copy_for_try_again(google, made, monkeypatch):
    run = _queued_run(google)

    def refuse(*_a, **_k):
        raise answer_sheet.SheetError("Google did not let NoteCraft open the Drive folder (403).")

    monkeypatch.setattr(answer_sheet, "place", refuse)
    answer_service.execute(run)
    done = _again(run["id"])
    assert done["state"] == "needs_attention"
    assert "it was not saved in Drive or the sheet" in done["message"] and "Try again saves it" in done["message"]
    assert [i["label"] for i in db.query("SELECT label FROM run_items WHERE run_id=?", (run["id"],))] == \
        ["Word file", "PDF"]                                                # the copy is still there to download


def test_a_sheet_row_shows_as_sheet_in_the_team_data(google, made):
    from note_studio import team_record

    run = _queued_run(google)
    answer_service.execute(run)
    values = team_record.row(_again(run["id"]), [], who="maker@pw.live", version="", key="X-1")
    assert values[11] == "Sheet" and values[13] == 1


def test_the_sheet_automation_page_offers_answer_copies(client, google, monkeypatch):
    from note_studio import signin

    page = client.get("/automation").text
    assert 'id="answers"' in page and "Make answer copies" in page and "Write the header" in page
    assert "Question paper (Drive link)" in page
    monkeypatch.setattr(signin, "snapshot", lambda: {"state": "ready", "email": "a@pw.live", "error": ""})
    written = client.post("/automation/answers/header", data={"sheet_link": LINK}).text
    assert "The header is written in row 1" in written
    _row(google, 2)
    checked = client.post("/automation/answers/check", data={"sheet_link": LINK}).text
    assert "1 row would be made" in checked
    added = []                                    # the page's own Smart Queue must not start a real copy here
    monkeypatch.setattr(job_queue, "submit", lambda kind, title, payload, **_k: added.append(title) or (1, True))
    queued = client.post("/automation/answers/run", data={"sheet_link": LINK, "folder_link": FOLDER_LINK,
                                                          "category": "foundation"}, follow_redirects=False)
    assert queued.status_code == 303 and "Added%201%20answer%20copy" in queued.headers["location"]
    assert urllib.parse.unquote(queued.headers["location"]).startswith("/queue?toast=Added 1 answer copy")
    assert added == ["CBSE Class 10 Science 2020 (row 2)"]
