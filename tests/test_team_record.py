"""NoteCraft data: finished runs, one row each in the team sheet (a fake Google Sheet here)."""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

import pytest

from note_studio import db, team_record


# ------------------------------------------------------------ a fake sheet
def _column(letters: str) -> int:
    number = 0
    for char in letters:
        number = number * 26 + ord(char) - 64
    return number


def _cells(cells: str):
    """'Runs!A1:R1', "'Sheet1'!A1:Z3", 'Runs!A:A' -> (tab, first row, first col, last row, last col)."""
    tab, _, area = cells.partition("!")
    tab = tab.strip("'")
    first, _, last = area.partition(":")
    last = last or first
    a = re.fullmatch(r"([A-Z]+)(\d*)", first)
    b = re.fullmatch(r"([A-Z]+)(\d*)", last)
    return (tab, int(a.group(2) or 1), _column(a.group(1)), int(b.group(2)) if b.group(2) else None,
            _column(b.group(1)))


class Response:
    def __init__(self, status: int, body: dict | None = None):
        self.status_code, self._body = status, body or {}
        self.content = json.dumps(self._body).encode()
        self.text = self.content.decode()

    def json(self):
        return self._body


class FakeSheets:
    """Enough of the Sheets API: tabs, values get/put/append/batchUpdate, a few requests."""

    def __init__(self, refuse: bool = False):
        self.tabs = {"Sheet1": {"id": 0, "rows": []}}
        self.refuse = refuse
        self.calls = []
        self.requests = []
        self.entered = {}
        self.append_options = []

    def _grid(self, tab: str) -> list[list]:
        return self.tabs[tab]["rows"]

    def _set(self, tab, row, col, values):
        grid = self._grid(tab)
        for r, line in enumerate(values):
            while len(grid) < row + r:
                grid.append([])
            target = grid[row + r - 1]
            for c, value in enumerate(line):
                while len(target) < col + c:
                    target.append("")
                target[col + c - 1] = value

    def request(self, method, url, params=None, json=None, timeout=None):
        path = url.split(team_record.SHEET_ID, 1)[1]
        self.calls.append((method, path))
        if self.refuse:
            return Response(403, {"error": {"message": "The caller does not have permission"}})
        if method == "GET" and path == "":
            return Response(200, {"sheets": [{"properties": {"sheetId": t["id"], "title": name}}
                                             for name, t in self.tabs.items()]})
        if path == ":batchUpdate":
            for req in json["requests"]:
                self.requests.append(req)
                if "addSheet" in req:
                    title = req["addSheet"]["properties"]["title"]
                    self.tabs[title] = {"id": len(self.tabs) + 10, "rows": []}
                if "updateSheetProperties" in req and "title" in req["updateSheetProperties"]["properties"]:
                    props = req["updateSheetProperties"]["properties"]
                    old = next(n for n, t in self.tabs.items() if t["id"] == props["sheetId"])
                    self.tabs[props["title"]] = self.tabs.pop(old)
            return Response(200, {})
        if path == "/values:batchUpdate":
            for item in json["data"]:
                tab, row, col, _, _ = _cells(item["range"])
                self._set(tab, row, col, item["values"])
            return Response(200, {})
        if path.endswith(":append"):
            self.append_options.append(params.get("insertDataOption"))
            tab, *_ = _cells(path[len("/values/"):-len(":append")])
            grid = self._grid(tab)
            while grid and not any(grid[-1]):
                grid.pop()
            self._set(tab, len(grid) + 1, 1, json["values"])
            return Response(200, {})
        tab, row, col, last_row, last_col = _cells(path[len("/values/"):])
        if method == "PUT":
            if params.get("valueInputOption") == "USER_ENTERED":
                self.entered[tab] = json["values"]
            self._set(tab, row, col, json["values"])
            return Response(200, {})
        rows = self._grid(tab)[row - 1:last_row]
        found = [[v for v in line[col - 1:last_col]] for line in rows]
        while found and not any(found[-1]):
            found.pop()
        return Response(200, {"values": found} if found else {})

    def runs(self) -> list[list]:
        return self.tabs["Runs"]["rows"]


@pytest.fixture
def sheet(monkeypatch):
    db.init()
    fake = FakeSheets()
    monkeypatch.setattr(team_record, "_prepared", set())
    monkeypatch.setattr(team_record, "person", lambda: "maker@pw.live")
    monkeypatch.setattr(team_record, "writers", lambda: iter([("person", lambda: fake)]))
    return fake


def _run(engine="notesbot", state="complete", *, source="upload", message="Done: 4 pages of notes.", error="",
         cost=12.5, title="Lecture 3", run_dir="", note_type="concise_handdrawn", minutes=6.0,
         finished=None) -> int:
    run_id = db.create_run(engine, title=title, note_type=note_type, category="no-such-pack", subject="physics",
                           source=source)
    end = finished if finished is not None else time.time()
    db.execute("UPDATE runs SET state=?, message=?, error=?, cost_inr=?, run_dir=?, started_at=?, finished_at=? "
               "WHERE id=?", (state, message, error, cost, run_dir, end - minutes * 60, end, run_id))
    return run_id


def _item(run_id, position, state, message=""):
    db.execute("INSERT INTO run_items (run_id, position, label, state, message, created_at) VALUES (?,?,?,?,?,?)",
               (run_id, position, f"Row {position + 1}", state, message, time.time()))


def _by_title(entries):
    return {e["values"][10]: e["values"] for e in entries}


# ------------------------------------------------------------ the rows
def test_each_finished_run_is_one_row_with_its_notes_result_and_problem(tmp_path, sheet):
    report = tmp_path / "answers-run"
    report.mkdir()
    (report / "quality_report.json").write_text(json.dumps({"checks": [
        {"check": "Question paper read", "result": "ok", "detail": "40 questions."},
        {"check": "Every question of the file read", "result": "attention",
         "detail": "The file has questions 2 to 30, but they were not read."},
        {"check": "Marks", "result": "advice", "detail": "No maximum marks."}]}), encoding="utf-8")
    _run(title="Done lecture")
    _run("answers", "needs_attention", source="answers", title="Answer copy", run_dir=str(report),
         message="Done: 1 question. Review the quality report: some checks need attention.", note_type="answer_copy")
    home = str(Path.home())
    _run("answers", "failed", source="answers", title="Broken copy", note_type="answer_copy",
         message="PW AI could not read the question paper.",
         error=f"PW AI could not read the question paper. See {home}/.note_studio/runs/9/log.txt")
    sheet_run = _run(source="sheet", title="Sheet batch", message="3 rows: 2 done, 1 failed.", state="complete")
    _item(sheet_run, 1, "done")
    _item(sheet_run, 2, "done")
    _item(sheet_run, 3, "failed", "The lecture PDF link could not be opened.")
    _run("notes_qc", title="Checked notes", note_type="notes_qc", cost=0)
    _run(state="stopped", title="Stopped one", message="Stopped by you.")
    _run(state="running", title="Still running")
    _run(state="waiting", title="Still waiting")

    rows = _by_title(team_record.pending("maker@pw.live"))

    assert set(rows) == {"Done lecture", "Answer copy", "Broken copy", "Sheet batch", "Checked notes", "Stopped one"}
    done = rows["Done lecture"]
    assert len(done) == len(team_record.HEADER) == 18
    assert done[0].endswith(f"-{done[17]}") and done[0].startswith(team_record.install_id())
    assert done[2] == "maker@pw.live"
    assert done[6] == "Concise hand-drawn notes"           # the note type's own name
    assert done[7] == "no-such-pack"                        # an unknown category is written as it is
    assert (done[11], done[12], done[13], done[14], done[15], done[16]) == ("Upload", "Done", 1, 12.5, 6.0, "")
    assert isinstance(done[1], float) and done[1] > 46000   # a Sheets date-time, not text

    answer = rows["Answer copy"]
    assert (answer[12], answer[13]) == ("Needs attention", 1)
    assert "Every question of the file read: The file has questions 2 to 30" in answer[16]
    assert "Question paper read" not in answer[16] and "No maximum marks" not in answer[16]

    broken = rows["Broken copy"]
    assert (broken[12], broken[13]) == ("Did not finish", 0)
    assert home not in broken[16] and "~/.note_studio/runs/9/log.txt" in broken[16]
    assert broken[16].count("PW AI could not read the question paper.") == 1  # message not repeated

    batch = rows["Sheet batch"]
    assert (batch[11], batch[13]) == ("Sheet", 2)            # one note per row made
    assert "Row 4: The lecture PDF link could not be opened." in batch[16]
    assert rows["Checked notes"][13] == 0                    # a check makes no note
    assert (rows["Stopped one"][12], rows["Stopped one"][13]) == ("Stopped", 0)


def test_earlier_runs_carry_no_version_and_new_ones_this_version(sheet):
    from note_studio.version import VERSION

    team_record.since()
    _run(title="Before", finished=time.time() - 3600)
    _run(title="After")
    rows = _by_title(team_record.pending("maker@pw.live"))
    assert rows["Before"][5] == "" and rows["After"][5] == VERSION


def test_a_long_problem_is_cut_and_a_check_run_never_counts_as_a_note():
    run = {"id": 1, "engine": "notes_qc", "state": "failed", "source": "upload", "error": "x" * 5000}
    assert len(team_record.problem(run, [])) == team_record.PROBLEM_LIMIT
    assert team_record.notes_made(run, []) == 0


# ------------------------------------------------------------ the sheet
def test_first_send_sets_up_the_tabs_then_rows_are_sent_once_and_updated_in_place(sheet):
    first = _run(title="One")
    _run(title="Two", state="failed", message="Something went wrong.")

    result = team_record.send_once()

    assert result == {"sent": 2, "as": "person", "updated": 0, "added": 2}
    assert set(sheet.tabs) == {"Runs", "People"}            # the empty Sheet1 became Runs
    assert sheet.tabs["Runs"]["id"] == 0
    assert sheet.runs()[0] == team_record.HEADER
    assert [r[10] for r in sheet.runs()[1:]] == ["One", "Two"]
    # Whole columns: a range such as A2:R moves down when rows go in above it (seen on the real sheet).
    assert sheet.entered["People"][0][0].startswith("=QUERY(Runs!A:R,") and sheet.entered["People"][0][0].endswith(", 1)")
    assert sheet.append_options == ["OVERWRITE"]             # rows never put in under the header
    assert any("repeatCell" in r for r in sheet.requests)    # bold header, date and money formats

    # Nothing changed: nothing is sent again.
    calls = len(sheet.calls)
    assert team_record.send_once() == {"sent": 0}
    assert len(sheet.calls) == calls

    # The run changed after it was sent: its row is updated, not added.
    db.execute("UPDATE runs SET state='needs_attention', message='Review the quality report.' WHERE id=?", (first,))
    _run(title="Three")
    assert team_record.send_once() == {"sent": 2, "as": "person", "updated": 1, "added": 1}
    assert [(r[10], r[12]) for r in sheet.runs()[1:]] == [("One", "Needs attention"), ("Two", "Did not finish"),
                                                         ("Three", "Done")]
    status = team_record.status()
    assert (status["sent"], status["waiting"]) == (3, 0) and status["last_sent"]


def test_a_changed_people_formula_is_put_back_at_the_next_start(sheet, monkeypatch):
    _run()
    team_record.send_once()
    sheet.tabs["People"]["rows"][0][0] = "=QUERY(Runs!A33:R, \"select C\", 0)"
    monkeypatch.setattr(team_record, "_prepared", set())     # NoteCraft opened again
    _run(title="Next")
    team_record.send_once()
    assert sheet.tabs["People"]["rows"][0] == team_record.PEOPLE[0]


def test_a_settled_run_is_not_rebuilt_on_every_scan(sheet, monkeypatch):
    _run(title="Old", finished=time.time() - 86400)
    team_record.send_once()
    db.execute("UPDATE team_record SET sent_at=?", (time.time() - 7200,))
    built = []
    real = team_record.row
    monkeypatch.setattr(team_record, "row", lambda *a, **k: built.append(1) or real(*a, **k))
    assert team_record.pending("maker@pw.live") == [] and built == []


def test_the_person_is_kept_from_the_first_send(sheet, monkeypatch):
    run_id = _run(title="Mine")
    team_record.send_once()
    monkeypatch.setattr(team_record, "person", lambda: "someone.else@pw.live")
    db.execute("UPDATE runs SET message='changed' , state='failed' WHERE id=?", (run_id,))
    team_record.send_once()
    assert sheet.runs()[1][2] == "maker@pw.live"


@pytest.mark.parametrize("state, email, expected", [
    ("ready", "maker@pw.live", "maker@pw.live"), ("checking", "", None), ("pending", "", None),
    ("signed_out", "", ""), ("undecided", "", "")])
def test_the_person_is_the_signed_in_email(monkeypatch, state, email, expected):
    from note_studio import signin

    monkeypatch.setattr(signin, "snapshot", lambda: {"state": state, "email": email, "error": ""})
    assert team_record.person() == expected


def test_nothing_is_sent_while_the_sign_in_is_restored(sheet, monkeypatch):
    _run()
    monkeypatch.setattr(team_record, "person", lambda: None)
    assert team_record.send_once()["sent"] == 0 and sheet.calls == []


def test_the_team_account_is_tried_first_and_a_refusal_falls_back_to_the_sign_in(sheet, monkeypatch):
    refused = FakeSheets(refuse=True)
    monkeypatch.setattr(team_record, "writers", lambda: iter([("team", lambda: refused), ("person", lambda: sheet)]))
    _run()
    assert team_record.send_once()["as"] == "person"
    assert refused.calls                                   # tried, and said no

    monkeypatch.setattr(team_record, "writers", lambda: iter([("team", lambda: refused)]))
    _run(title="Another")
    with pytest.raises(team_record.Refused):
        team_record.send_once()
    assert team_record.waiting_count() == 1                # kept, sent on a later try


def test_a_failed_try_is_kept_for_settings_and_the_loop_goes_on(sheet, monkeypatch):
    _run()
    tries = []

    def failing():
        tries.append(1)
        team_record._stop.set()
        raise team_record.Refused("Google refused the team sheet (403).")

    monkeypatch.setattr(team_record, "send_once", failing)
    monkeypatch.setattr(team_record, "FIRST_WAIT", 0)
    team_record._stop.clear()
    team_record._loop()
    assert tries == [1]
    assert team_record.status()["problem"] == "Google refused the team sheet (403)."
    team_record._stop.clear()


def test_a_finished_run_nudges_the_sender(sheet):
    from note_studio import make_service

    run_id = db.create_run("notesbot", title="x")
    team_record._wake.clear()
    make_service.finish(run_id, "complete", "Done.")
    assert team_record._wake.is_set()
    team_record._wake.clear()


def test_the_sender_never_starts_from_the_project_folder_or_offline(monkeypatch):
    team_record._thread = None
    team_record.start()
    assert team_record._thread is None


def test_settings_shows_what_was_sent(client, sheet):
    page = client.get("/settings/system").text
    assert "NoteCraft data" in page and team_record.SHEET_ID in page and "Files and notes are never sent" in page
