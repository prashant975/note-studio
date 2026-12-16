"""Sheet runs make several rows at the same time (note_studio/automation_parallel.py) around the
unchanged engine copy's Runner: the rows overlap, Google calls take turns, results stay in sheet
order, and Stop leaves rows not started ready."""
from __future__ import annotations

import threading
import time

import pytest

from note_studio import automation_parallel, engine_catalog

engine_catalog.put_shortnotes_on_path()

from sheets_bridge import columns as C  # noqa: E402
from sheets_bridge.drive import DriveFile  # noqa: E402
from sheets_bridge.generator import GenerationResult  # noqa: E402
from sheets_bridge.rows import SheetRow  # noqa: E402
from sheets_bridge.runner import OUTCOME_DONE, OUTCOME_STOPPED, RunOptions, Runner  # noqa: E402

FOLDER_ID = "1FoLdErIdFoLdErIdFoLdEr"


def _file_id(number: int) -> str:
    return f"1ParallelSource{number:02d}xxxxxxxxx"


def _row(number: int) -> SheetRow:
    link = f"https://drive.google.com/file/d/{_file_id(number)}/view"
    values = ["P1 | X", "Proj", "Lakshya NEET Hindi 2027", "Physics ", "Rahul Sir", "1/1/2026", "", f"L{number:02d}",
              link, "Done", "SPOC", "", "", "", "", ""]
    assert len(values) == C.HUMAN_COLUMN_COUNT
    return SheetRow.from_values(number, values + ["", "", "", "", "", ""])


def _grid(numbers):
    return [list(C.HUMAN_HEADERS) + list(C.CONTROL_HEADERS)] + [list(_row(n).values) for n in numbers]


class Sheet:
    def __init__(self, numbers):
        self.grid = _grid(numbers)
        self.writes: list = []

    def read_grid(self):
        return self.grid

    def check_control_headers(self, header_row):
        return True, []

    def clear_legacy_columns(self, row_count):
        return False

    def ensure_control_headers(self, header_row):
        return False

    def ensure_review_validation(self, row_count):
        pass

    def write_control(self, row_number, values, *, final_timestamp=None):
        self.writes.append((row_number, values[0]))


class Drive:
    """Counts how many Google calls run at the same moment (must stay 1)."""

    def __init__(self, numbers):
        self.files = {_file_id(n): DriveFile(_file_id(n), f"L{n:02d} Lecture {n} Class Notes.pdf", "application/pdf",
                                             1234, (FOLDER_ID,), "", "") for n in numbers}
        self.inside = 0
        self.most = 0
        self.uploads: list = []
        self._count = threading.Lock()

    def _enter(self):
        with self._count:
            self.inside += 1
            self.most = max(self.most, self.inside)
        time.sleep(0.01)
        with self._count:
            self.inside -= 1

    def get_file(self, file_id):
        self._enter()
        return self.files[file_id]

    def find_in_folder(self, folder_id, name, drive_id=""):
        self._enter()
        return []

    def list_folder(self, folder_id, drive_id=""):
        return []

    def download_pdf(self, file, max_bytes):
        self._enter()
        return b"%PDF-1.4 fake " + file.id.encode()

    def upload_pdf(self, folder_id, name, data, drive_id=""):
        self._enter()
        self.uploads.append(name)
        return {"id": f"pdf-{len(self.uploads)}", "webViewLink": f"https://drive.google.com/file/d/{name}/view"}


def _approved(cost: float) -> GenerationResult:
    from notesbot.final_quality import QUALITY_VERSION, digest
    from notesbot.prompts import Section, ShortNotes

    notes = ShortNotes(lecture_no="L01", subject="Physics", title="Test",
                       sections=[Section(heading="Kinematics", points=["v = u + at"])]).model_dump_json().encode()
    pdf = b"%PDF-1.7 notes"
    return GenerationResult(pdf=pdf, notes_json=notes, cost_inr=cost, quality_report={
        "status": "passed", "version": QUALITY_VERSION, "notes_sha256": digest(notes), "pdf_sha256": digest(pdf),
        "reviewed_pages": [1]})


class Making:
    """generate_fn: records how many rows are being made at once; each row costs its row number."""

    def __init__(self, hold: float = 0.15, on_start=None):
        self.hold, self.on_start = hold, on_start
        self.now = 0
        self.most = 0
        self.made: list = []
        self._count = threading.Lock()

    def __call__(self, pdf_bytes, *, filename, **extra):
        number = int(filename[1:3])
        with self._count:
            self.now += 1
            self.most = max(self.most, self.now)
            self.made.append(number)
        if self.on_start:
            self.on_start(number)
        time.sleep(self.hold)
        with self._count:
            self.now -= 1
        return _approved(float(number))


@pytest.fixture(autouse=True)
def _cache(tmp_path, monkeypatch):
    monkeypatch.setenv("SHEETS_BRIDGE_CACHE", str(tmp_path / "cache"))
    automation_parallel.install()


def _run(numbers, making, *, at_once=3, stop=None, **options):
    sheet, drive = Sheet(numbers), Drive(numbers)
    lines: list = []
    runner = Runner(sheet, drive, RunOptions(**options), generate_fn=making, run_id="run-1", out=lines.append,
                    clock=lambda: "T", final_clock=lambda: "F", stop_check=stop or (lambda: False))
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(automation_parallel, "rows_at_once", lambda: at_once)
        summary = runner.run()
    return summary, sheet, drive, lines


def test_three_rows_are_made_at_the_same_time_and_reported_in_sheet_order():
    making = Making()
    summary, sheet, drive, _lines = _run([2, 3, 4, 5, 6, 7], making)
    assert making.most == 3                                   # three lectures overlap, never more
    assert [o.row for o in summary.outcomes] == [2, 3, 4, 5, 6, 7]
    assert {o.outcome for o in summary.outcomes} == {OUTCOME_DONE}
    assert [o.cost_inr for o in summary.outcomes] == [2.0, 3.0, 4.0, 5.0, 6.0, 7.0]   # each row its own cost
    assert summary.total_cost_inr == pytest.approx(27.0)
    assert drive.most == 1                                    # Google calls took turns
    assert len(drive.uploads) == 6
    for number in (2, 3, 4, 5, 6, 7):                         # each row claimed, then marked for review
        assert [label.split(" ")[0] for row, label in sheet.writes if row == number] == ["claimed", C.STATUS_DONE]


def test_one_at_a_time_when_the_number_is_one():
    making = Making(hold=0.02)
    summary, _sheet, _drive, _lines = _run([2, 3, 4], making, at_once=1)
    assert making.most == 1 and making.made == [2, 3, 4]
    assert [o.outcome for o in summary.outcomes] == [OUTCOME_DONE] * 3


def test_stop_finishes_the_rows_being_made_and_leaves_the_rest_ready():
    stop = threading.Event()
    making = Making(hold=0.1, on_start=lambda number: stop.set() if number == 2 else None)
    summary, sheet, _drive, lines = _run([2, 3, 4, 5, 6], making, stop=stop.is_set)
    outcomes = {o.row: o.outcome for o in summary.outcomes}
    made = set(making.made)
    assert 2 in made and {5, 6}.isdisjoint(made)               # nothing new starts after Stop
    for number in (2, 3, 4):                                   # rows already being made end as they really did
        assert outcomes[number] == (OUTCOME_DONE if number in made else OUTCOME_STOPPED)
    assert outcomes[5] == outcomes[6] == OUTCOME_STOPPED
    assert not [w for w in sheet.writes if w[0] in (5, 6)]     # left untouched, ready for the next run
    assert summary.total_cost_inr == pytest.approx(sum(made))
    if made - {2}:
        assert any("already being made when the run stopped" in line for line in lines)


def test_dry_runs_make_nothing_and_stay_one_by_one():
    making = Making()
    summary, sheet, drive, _lines = _run([2, 3, 4], making, dry_run=True)
    assert making.made == [] and drive.uploads == [] and sheet.writes == []
    assert len(summary.outcomes) == 3


# --------------------------------------------------------------------------- #
# Catalog tabs: exam / batch / subject / chapter rows filed in a Drive tree
# --------------------------------------------------------------------------- #
CAT_HEADER = ["exam", "batch", "subject", "chapter", "Lecture_Date", "lecture_topic", "downloadable_link"]
ROOT_ID = "1RootNotesFolderxxxxx"
FOLDER_MIME = "application/vnd.google-apps.folder"


def _web_pdf(number: int) -> str:
    return f"https://static.pw.live/5eb393ee95fab7468a79d189/ADMIN/lecture-{number:02d}.pdf"


def _catalog_row(topic: str, link: str, batch: str = "Lakshya JEE 2027") -> list:
    return ["IIT-JEE", batch, "Physics By Saleem Ahmad Sir", "Capacitance", "23 Sep, 2026", topic, link]


class CatalogSheet:
    def __init__(self, rows):
        self.grid = [list(CAT_HEADER)] + [list(r) for r in rows]
        self.writes: list = []

    def read_grid(self):
        return [list(r) for r in self.grid]

    def check_control_headers(self, header_row):
        return len(header_row) >= 11, []

    def ensure_control_headers(self, header_row):
        if len(self.grid[0]) >= 11:
            return False
        self.grid[0] = list(CAT_HEADER) + list(C.CATALOG_CONTROL_HEADERS)
        return True

    def clear_legacy_columns(self, row_count):
        return False

    def ensure_review_validation(self, row_count):
        pass

    def write_control(self, row_number, values, *, final_timestamp=None, notes_link=None, folder_link=None):
        self.writes.append((row_number, values[0].split(" ")[0], notes_link))

    def write_folder_links(self, links):
        pass

    def labels(self, row_number):
        return [label for row, label, _link in self.writes if row == row_number]


class TreeDrive(Drive):
    """A Drive tree with folders, file properties and copies; counts Google calls at once."""

    def __init__(self):
        super().__init__([])
        self.items = {ROOT_ID: DriveFile(ROOT_ID, "notes", FOLDER_MIME, None, ("root",), "", "")}
        self.kids: dict = {ROOT_ID: []}
        self.created_folders: list = []
        self.copies: list = []
        self._n = 0

    def _add(self, parent, name, mime, properties=None):
        self._n += 1
        item_id = f"1Item{self._n:04d}xxxxxxxxxx"
        entry = DriveFile(item_id, name, mime, 10, (parent,), "", f"https://drive.google.com/file/d/{item_id}/view",
                          properties=tuple(sorted((properties or {}).items())))
        self.items[item_id] = entry
        self.kids.setdefault(parent, []).append(entry)
        if mime == FOLDER_MIME:
            self.kids[item_id] = []
        return entry

    def get_file(self, file_id):
        self._enter()
        return self.items[file_id]

    def list_folder(self, folder_id, drive_id=""):
        self._enter()
        return list(self.kids.get(folder_id, []))

    def find_in_folder(self, folder_id, name, drive_id=""):
        self._enter()
        return [{"id": f.id, "name": f.name, "webViewLink": f.web_view_link}
                for f in self.kids.get(folder_id, []) if f.name == name]

    def create_folder(self, parent_id, name, drive_id=""):
        self._enter()
        self.created_folders.append(name)
        return self._add(parent_id, name, FOLDER_MIME)

    def upload_pdf(self, folder_id, name, data, drive_id="", *, properties=None):
        self._enter()
        entry = self._add(folder_id, name, "application/pdf", properties)
        self.uploads.append((name, dict(properties or {})))
        return {"id": entry.id, "name": name, "webViewLink": entry.web_view_link}

    def copy_file(self, file_id, folder_id, name, drive_id="", *, properties=None):
        self._enter()
        entry = self._add(folder_id, name, "application/pdf", properties)
        self.copies.append((file_id, name))
        return {"id": entry.id, "name": name, "webViewLink": entry.web_view_link}

    def find_by_property(self, key, value, drive_id=""):
        self._enter()
        return [f for f in self.items.values() if f.prop(key) == value]


class CatalogMaking:
    """generate_fn for catalog rows: records the lecture PDFs made and how many at once."""

    def __init__(self, hold: float = 0.15, fail: bytes = b""):
        self.hold, self.fail = hold, fail
        self.now = self.most = 0
        self.sources: list = []
        self._count = threading.Lock()

    def __call__(self, pdf_bytes, *, filename, **extra):
        with self._count:
            self.now += 1
            self.most = max(self.most, self.now)
            self.sources.append(pdf_bytes)
        try:
            time.sleep(self.hold)
            if self.fail and self.fail in pdf_bytes:
                raise RuntimeError("the notes could not be made")
            return _approved(10.0)
        finally:
            with self._count:
                self.now -= 1


def _run_catalog(rows, making, *, at_once=3):
    sheet, drive, lines = CatalogSheet(rows), TreeDrive(), []
    runner = Runner(sheet, drive, RunOptions(output_folder_id=ROOT_ID), generate_fn=making, run_id="run-1",
                    fetch_url=lambda url, limit: b"%PDF-1.5 " + url.encode(), out=lines.append,
                    clock=lambda: "T", final_clock=lambda: "F")
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(automation_parallel, "rows_at_once", lambda: at_once)
        summary = runner.run()
    return summary, sheet, drive, lines


def _name_of(drive, url: str) -> str:
    from sheets_bridge import http_source
    from sheets_bridge.catalog_flow import SOURCE_PROPERTY

    (name,) = [name for name, props in drive.uploads if props.get(SOURCE_PROPERTY) == http_source.source_key(url)]
    return name


def test_catalog_rows_are_made_three_at_a_time_with_the_names_a_one_by_one_run_gives():
    rows = [_catalog_row("Capacitance 1: Basics", _web_pdf(1)),
            _catalog_row("Capacitance 2: Energy", _web_pdf(2)),
            _catalog_row("Capacitance 2: Energy", _web_pdf(3)),      # another PDF with the same lecture name
            _catalog_row("Capacitance 4: Dielectrics", _web_pdf(4)),
            _catalog_row("Capacitance 5: Circuits", _web_pdf(5))]
    making = CatalogMaking()
    summary, sheet, drive, lines = _run_catalog(rows, making)
    assert making.most == 3                                      # three lectures overlap
    assert [o.row for o in summary.outcomes] == [2, 3, 4, 5, 6]
    assert {o.outcome for o in summary.outcomes} == {OUTCOME_DONE}
    assert summary.total_cost_inr == pytest.approx(50.0)
    assert drive.most == 1                                       # Google calls took turns
    assert drive.created_folders == ["JEE", "Lakshya JEE 2027", "Physics", "Capacitance"]   # each folder once
    assert _name_of(drive, _web_pdf(2)) == "Capacitance 2: Energy Concise Notes.pdf"
    assert _name_of(drive, _web_pdf(3)) == "Capacitance 2: Energy (2) Concise Notes.pdf"   # the later row numbered
    for number in (2, 3, 4, 5, 6):
        assert sheet.labels(number) == ["claimed", "review"]
    for place, number in enumerate((2, 3, 4, 5, 6), start=1):    # a row made ahead says its own place
        own = [line for line in lines if f" row {number}]" in line]
        assert own and all(line.startswith(f"[{place}/5 row {number}]") for line in own)


def test_one_pdf_listed_for_two_batches_is_made_once_even_while_both_are_being_made():
    rows = [_catalog_row("Capacitance 1: Basics", _web_pdf(1)),
            _catalog_row("Capacitance 1: Basics", _web_pdf(1), batch="Prayas 2.0 2027"),
            _catalog_row("Capacitance 2: Energy", _web_pdf(2))]
    making = CatalogMaking()
    summary, sheet, drive, lines = _run_catalog(rows, making)
    assert sorted(making.sources) == [b"%PDF-1.5 " + _web_pdf(n).encode() for n in (1, 2)]   # paid once per PDF
    assert making.most == 2
    assert [o.note for o in summary.outcomes] == ["", "copied", ""]
    assert len(drive.uploads) == 2 and len(drive.copies) == 1
    assert summary.total_cost_inr == pytest.approx(20.0)
    assert any("making notes from the same lecture PDF right now" in line for line in lines)
    assert sheet.labels(3) == ["review"]                         # the copy: no claim, no AI


def test_a_pdf_that_fails_while_another_row_waits_for_it_is_not_paid_for_twice():
    rows = [_catalog_row("Capacitance 1: Basics", _web_pdf(1)),
            _catalog_row("Capacitance 1: Basics", _web_pdf(1), batch="Prayas 2.0 2027"),
            _catalog_row("Capacitance 2: Energy", _web_pdf(2))]
    making = CatalogMaking(fail=b"lecture-01")
    summary, sheet, drive, _lines = _run_catalog(rows, making)
    assert len(making.sources) == 2                              # lecture 1 tried once, lecture 2 once
    first, second, third = summary.outcomes
    assert first.outcome == second.outcome == "failed" and first.code == second.code
    assert third.outcome == OUTCOME_DONE
    assert sheet.labels(3) == ["failed:"]
    assert drive.copies == []


def test_the_engines_own_catalog_tests_pass_with_three_rows_at_once(tmp_path):
    """The engine copy's catalog tests, unchanged, with this hook on: same files, names and sheet."""
    import os
    import subprocess
    import sys
    from pathlib import Path

    (tmp_path / "notecraft_three_rows.py").write_text(
        "import pytest\n\n\n"
        "@pytest.fixture(autouse=True)\n"
        "def _three_rows_at_once(monkeypatch):\n"
        "    from note_studio import automation_parallel\n\n"
        "    automation_parallel.install()\n"
        "    monkeypatch.setattr(automation_parallel, 'rows_at_once', lambda: 3)\n", encoding="utf-8")
    root = Path(__file__).resolve().parents[1]
    env = {**os.environ, "PYTHONPATH": os.pathsep.join([str(root), str(tmp_path)]), "PYTHONDONTWRITEBYTECODE": "1"}
    done = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-p", "notecraft_three_rows",
                           "tests/test_catalog_sheet.py"], cwd=root / "engines" / "shortnotes", env=env,
                          capture_output=True, text=True, timeout=300)
    assert done.returncode == 0, done.stdout[-4000:] + done.stderr[-2000:]


def test_the_setting_follows_the_smart_queue_number(monkeypatch):
    from note_studio import job_queue

    monkeypatch.setattr(job_queue, "at_once", lambda lane="notes": 4 if lane == "notes" else 1)
    assert automation_parallel.rows_at_once() == 4
    monkeypatch.setattr(job_queue, "at_once", lambda lane="notes": (_ for _ in ()).throw(RuntimeError("no db")))
    assert automation_parallel.rows_at_once() == 1
