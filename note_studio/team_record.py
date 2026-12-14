"""NoteCraft data: every finished run, one row in the team's Google Sheet.

The user, 14 Dec 2026: "make notecraft data where it mention the no of notes
created by the person and detail no need to store their pdf but store what the
error they are facing".

What is sent, per run: who was signed in, this computer's name and system, the
NoteCraft version, the category, subject, note type, language and title, the
result, how many notes it made, the cost, the time taken and, when it did not go
well, the problem in the words the run page shows. Never a file, a PDF or a page
of notes.

How: a background thread scans the runs table for finished runs not yet sent, or
changed since they were sent (a scan, not a hook on every exit: some runs end
outside make_service.finish), and writes them in one batch. A run already in the
sheet is updated in place (found by its Key in column A); a new one is appended.
It writes as the team's service account when the sheet is shared with it, else as
the signed-in person. A failure is kept for Settings and retried later: a run is
never slowed by it. The first scan also sends this computer's earlier runs.

The "People" tab is formulas over "Runs": notes made, runs, cost and results per
person, so nothing has to be counted here.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import logging
import platform
import threading
import time
import uuid
from pathlib import Path

from . import db
from .brand import APP_NAME as APP

log =logging.getLogger("note_studio.team_record")

SHEET_ID = "1lMhpncAzcwuLsJPc0tR-5mbjlZ-zWYn2gbfPju3Ia5Y"
SHEET_URL = f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/edit"
RUNS_TAB, PEOPLE_TAB = "Runs", "People"
SCOPE = "https://www.googleapis.com/auth/spreadsheets"
API = "https://sheets.googleapis.com/v4/spreadsheets/"

HEADER = ["Key", "Finished", "Person", "Computer", "System", f"{APP} version", "Note type",
          "Category", "Subject", "Language", "Title", "From", "Result", "Notes made", "Cost (₹)",
          "Time taken (min)", "Problem or what needs a look", "Run no."]
LAST_COLUMN = "R"                     # HEADER has 18 columns, A to R
PERSON_COL, COMPUTER_COL, SYSTEM_COL, VERSION_COL = 2, 3, 4, 5

# People: formulas over Runs (C person, N notes made, A key, O cost, B finished, M result).
# Whole columns with the header row: a reference such as A2:R moves when rows go in above it.
PEOPLE = [[
    "=QUERY(Runs!A:R, \"select C, sum(N), count(A), sum(O), max(B) where A is not null group by C "
    "order by sum(N) desc label C 'Person', sum(N) 'Notes made', count(A) 'Runs', sum(O) 'Cost (₹)', "
    "max(B) 'Last run'\", 1)",
    "", "", "", "", "",
    "=QUERY(Runs!A:R, \"select C, count(A) where A is not null group by C pivot M label C 'Person'\", 1)",
]]

FINAL = ("complete", "needs_attention", "failed", "stopped")
RESULT_WORDS = {"complete": "Done", "needs_attention": "Needs attention", "failed": "Did not finish",
                "stopped": "Stopped"}
FROM_WORDS = {"upload": "Upload", "sheet": "Sheet", "gdoc_sheet": "Sheet (Google Docs)",
              "answers": "Upload", "audio": "Upload"}
ROW_SOURCES = ("sheet", "gdoc_sheet")         # one note per sheet row
NOT_NOTES = ("notes_qc",)                     # Check notes: a check, not a note
QUIET = ("ok", "advice", "info", "")          # check results that are no problem

INSTALL_SETTING = "team_record_id"
SINCE_SETTING = "team_record_since"
STATUS_SETTING = "team_record_status"
BATCH = 200
PROBLEM_LIMIT = 1500
WAIT = 120                    # seconds between scans
FIRST_WAIT = 20               # the sign-in comes back a few seconds after start-up
SETTLE = 5                    # after a run ends: its report and files are written just after
MAX_WAIT = 1800
RECHECK = 900                 # a run's report can be written just after it ends: looked at again for 15 min


class Refused(PermissionError):
    """Google said no (not shared, no access): the next way to write is tried."""


# ----------------------------------------------------------- this computer
def install_id() -> str:
    """A short id kept in this computer's database: with the run number it makes the row's Key."""
    found = db.get_setting(INSTALL_SETTING, "")
    if not found:
        found = uuid.uuid4().hex[:6].upper()
        db.set_setting(INSTALL_SETTING, found)
    return found


def since() -> float:
    """When this computer started sending: runs that finished earlier were made by an
    earlier version, so no version is written for them."""
    found = db.get_setting(SINCE_SETTING, "")
    if not found:
        found = str(time.time())
        db.set_setting(SINCE_SETTING, found)
    try:
        return float(found)
    except ValueError:
        return 0.0


def system_words() -> str:
    name = platform.system()
    if name == "Darwin":
        return f"Mac {platform.mac_ver()[0]}".strip()
    if name == "Windows":
        return f"Windows {platform.release()}".strip()
    return f"{name} {platform.release()}".strip()


def computer_name() -> str:
    return platform.node().removesuffix(".local")


def person() -> str | None:
    """The signed-in email; "" when nobody is signed in; None while the sign-in is
    still being restored (the scan waits rather than write a wrong name)."""
    from . import signin

    try:
        state = signin.snapshot()
    except Exception:
        log.exception("team record: the sign-in state")
        return ""
    if state.get("state") in ("checking", "pending"):
        return None
    return str(state.get("email") or "")


# ----------------------------------------------------------- one run's row
def _label(entry: dict | None, fallback: str) -> str:
    return str((entry or {}).get("label") or fallback or "")


def labels(run: dict) -> dict:
    """Plain names for the run's ids (an unknown id is written as it is)."""
    from . import categories, note_types

    try:
        kind = note_types.get(run.get("note_type") or "")
    except Exception:
        kind = None
    try:
        pack = categories.get(run.get("category") or "")
    except Exception:
        pack = None
    subject = next((s for s in (pack or {}).get("subjects") or []
                    if isinstance(s, dict) and s.get("id") == run.get("subject")), None)
    try:
        language = note_types.language_label(run.get("language") or "") if run.get("language") else ""
    except Exception:
        language = run.get("language") or ""
    return {"note_type": _label(kind, run.get("note_type")), "category": _label(pack, run.get("category")),
            "subject": _label(subject, run.get("subject")), "language": language}


def notes_made(run: dict, items: list[dict]) -> int:
    """A sheet run: its rows made; Check notes: none; any other run: one, when it finished."""
    if run.get("source") in ROW_SOURCES:
        return sum(1 for item in items if item.get("state") == "done")
    if run.get("engine") in NOT_NOTES:
        return 0
    return 1 if run.get("state") in ("complete", "needs_attention") else 0


def _scrub(text: str) -> str:
    """No file path from this computer's home folder."""
    text = " ".join(str(text or "").split())
    home = str(Path.home())
    return text.replace(home, "~") if home and home != "/" else text


def report_problems(run: dict) -> list[str]:
    """The quality report's checks that need a look, as the run page shows them."""
    try:
        report = json.loads((Path(run.get("run_dir") or "") / "quality_report.json").read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return []
    if not isinstance(report, dict):
        return []
    found = []
    for check in report.get("checks") or []:
        if isinstance(check, dict) and check.get("check") and str(check.get("result") or "") not in QUIET:
            detail = str(check.get("detail") or "").strip()
            found.append(f"{check['check']}: {detail}" if detail else str(check["check"]))
    for kind, count in (report.get("open_issues") or {}).items():
        found.append(f"Still open after the final check: {str(kind).replace('_', ' ')} ({count})")
    return found


def problem(run: dict, items: list[dict]) -> str:
    """What went wrong, or what needs a look: empty when the run went well."""
    parts = []
    if run.get("state") != "complete":
        for text in (run.get("error"), run.get("message")):
            text = str(text or "").strip()
            if text and not any(text in earlier for earlier in parts):   # the message is often the error
                parts.append(text)
    if run.get("source") in ROW_SOURCES:
        failed = [f"{item.get('label')}: {item.get('message')}" for item in items
                  if item.get("state") == "failed" and item.get("message")]
        parts += failed[:10] + ([f"and {len(failed) - 10} more rows"] if len(failed) > 10 else [])
    parts += report_problems(run)
    text = _scrub(" | ".join(parts))
    return text if len(text) <= PROBLEM_LIMIT else text[:PROBLEM_LIMIT - 1] + "…"


def serial(stamp: float | None) -> float | str:
    """A Sheets date-time (days since 30 Dec 1899, this computer's time)."""
    if not stamp:
        return ""
    moment = _dt.datetime.fromtimestamp(float(stamp)).replace(microsecond=0)
    return round((moment - _dt.datetime(1899, 12, 30)).total_seconds() / 86400, 6)


def row(run: dict, items: list[dict], *, who: str, version: str, key: str) -> list:
    names = labels(run)
    source = str(run.get("source") or "")
    if source == "answers" and '"sheet":' in str(run.get("options_json") or ""):
        source = "sheet"                                   # an answer copy from a sheet row (answer_sheet.py)
    started, finished = run.get("started_at"), run.get("finished_at")
    minutes = round((float(finished) - float(started)) / 60, 1) if started and finished else ""
    return [key, serial(finished), who or "Not signed in", computer_name(), system_words(), version,
            names["note_type"], names["category"], names["subject"], names["language"],
            str(run.get("title") or ""), FROM_WORDS.get(source, source),
            RESULT_WORDS.get(run.get("state") or "", str(run.get("state") or "")),
            notes_made(run, items), round(float(run.get("cost_inr") or 0), 2), minutes,
            problem(run, items), int(run["id"])]


def fingerprint(values: list) -> str:
    """The row without this computer's name and system: a new macOS or a renamed
    computer must not send every row again."""
    kept = [v for i, v in enumerate(values) if i not in (COMPUTER_COL, SYSTEM_COL)]
    return hashlib.sha256(json.dumps(kept, ensure_ascii=False, default=str).encode("utf-8")).hexdigest()[:20]


def pending(who: str, limit: int = BATCH) -> list[dict]:
    """Finished runs not yet in the sheet, or changed since they were sent."""
    from .version import VERSION

    started = since()
    ident = install_id()
    found = []
    # A run sent long after it ended is settled: only those never sent, and those that
    # ended (again) or were sent within RECHECK seconds, are looked at.
    for run in db.query("SELECT r.*, t.person AS kept_person, t.version AS kept_version, "
                        "t.fingerprint AS kept_fingerprint FROM runs r LEFT JOIN team_record t ON t.run_id = r.id "
                        f"WHERE r.state IN ({','.join('?' * len(FINAL))}) AND (t.run_id IS NULL "
                        "OR COALESCE(r.finished_at, 0) >= t.sent_at - ? OR t.sent_at >= ?) ORDER BY r.id",
                        (*FINAL, RECHECK, time.time() - RECHECK)):
        items = db.query("SELECT label, state, message FROM run_items WHERE run_id=? ORDER BY position", (run["id"],))
        kept = run.get("kept_fingerprint") is not None
        who_now = run["kept_person"] if kept else who
        version = run["kept_version"] if kept else (VERSION if float(run.get("finished_at") or 0) >= started else "")
        values = row(run, items, who=who_now, version=version, key=f"{ident}-{run['id']}")
        mark = fingerprint(values)
        if mark != run.get("kept_fingerprint"):
            found.append({"run_id": run["id"], "values": values, "fingerprint": mark,
                          "person": who_now, "version": version})
            if len(found) >= limit:
                break
    return found


def _mark(sent: list[dict]) -> None:
    now = time.time()
    for entry in sent:
        db.execute("INSERT INTO team_record (run_id, person, version, fingerprint, sent_at) VALUES (?,?,?,?,?) "
                   "ON CONFLICT(run_id) DO UPDATE SET person=excluded.person, version=excluded.version, "
                   "fingerprint=excluded.fingerprint, sent_at=excluded.sent_at",
                   (entry["run_id"], entry["person"], entry["version"], entry["fingerprint"], now))


def waiting_count() -> int:
    """Finished runs never sent (a changed run is not counted: it is in the sheet)."""
    rows = db.query("SELECT COUNT(*) AS n FROM runs r LEFT JOIN team_record t ON t.run_id = r.id "
                    f"WHERE r.state IN ({','.join('?' * len(FINAL))}) AND t.run_id IS NULL", FINAL)
    return int(rows[0]["n"]) if rows else 0


# ----------------------------------------------------------- the sheet
class Sheet:
    """The Sheets calls this needs, on an AuthorizedSession."""

    def __init__(self, session, sheet_id: str = SHEET_ID):
        self.session, self.sheet_id = session, sheet_id

    def call(self, method: str, path: str, *, params: dict | None = None, body: dict | None = None) -> dict:
        response = self.session.request(method, API + self.sheet_id + path, params=params, json=body, timeout=60)
        if response.status_code in (401, 403, 404):
            raise Refused(f"Google refused the team sheet ({response.status_code}).")
        if response.status_code >= 400:
            try:
                words = response.json().get("error", {}).get("message", "")
            except ValueError:
                words = ""
            raise RuntimeError(f"Google Sheets said {response.status_code}: {words or response.text[:200]}")
        try:
            return response.json() if response.content else {}
        except ValueError:
            return {}

    def tabs(self) -> dict:
        found = self.call("GET", "", params={"fields": "sheets.properties(sheetId,title)"})
        return {s["properties"]["title"]: s["properties"]["sheetId"] for s in found.get("sheets") or []}

    def values(self, cells: str, formulas: bool = False) -> list[list]:
        params = {"valueRenderOption": "FORMULA"} if formulas else None
        return self.call("GET", f"/values/{cells}", params=params).get("values") or []

    def put(self, cells: str, values: list[list], entered: bool = False) -> None:
        self.call("PUT", f"/values/{cells}", params={"valueInputOption": "USER_ENTERED" if entered else "RAW"},
                  body={"values": values})

    def update(self, data: list[dict]) -> None:
        self.call("POST", "/values:batchUpdate", body={"valueInputOption": "RAW", "data": data})

    def append(self, cells: str, values: list[list]) -> None:
        # Into the empty rows below the table (they carry its formats), not new rows put in
        # under the header (those would take the header's look).
        self.call("POST", f"/values/{cells}:append",
                  params={"valueInputOption": "RAW", "insertDataOption": "OVERWRITE"}, body={"values": values})

    def batch(self, requests: list[dict]) -> None:
        if requests:
            self.call("POST", ":batchUpdate", body={"requests": requests})


def prepare(sheet: Sheet) -> None:
    """The Runs and People tabs, the header and the formulas: made once, kept after.
    An empty first tab ("Sheet1") becomes Runs."""
    tabs = sheet.tabs()
    requests = []
    if RUNS_TAB not in tabs:
        empty_first = len(tabs) == 1 and not sheet.values(f"'{next(iter(tabs))}'!A1:Z3")
        if empty_first:
            requests.append({"updateSheetProperties": {"properties": {"sheetId": next(iter(tabs.values())),
                                                                       "title": RUNS_TAB}, "fields": "title"}})
        else:
            requests.append({"addSheet": {"properties": {"title": RUNS_TAB}}})
    if PEOPLE_TAB not in tabs:
        requests.append({"addSheet": {"properties": {"title": PEOPLE_TAB}}})
    sheet.batch(requests)
    if requests:
        tabs = sheet.tabs()
    header = sheet.values(f"{RUNS_TAB}!A1:{LAST_COLUMN}1")
    if not header or header[0] != HEADER:
        sheet.put(f"{RUNS_TAB}!A1:{LAST_COLUMN}1", [HEADER])
    if sheet.values(f"{PEOPLE_TAB}!A1:G1", formulas=True) != PEOPLE:
        sheet.put(f"{PEOPLE_TAB}!A1:G1", PEOPLE, entered=True)
    runs, people = tabs[RUNS_TAB], tabs[PEOPLE_TAB]
    # The look, every time (once per start): a row someone added or Google put in keeps it too.
    sheet.batch([
        _bold(runs, 0, 1, True), _bold(runs, 1, None, False),
        {"updateSheetProperties": {"properties": {"sheetId": runs, "gridProperties": {"frozenRowCount": 1}},
                                   "fields": "gridProperties.frozenRowCount"}},
        _number_format(runs, 1, "DATE_TIME", "yyyy-mm-dd hh:mm"),
        _number_format(runs, 14, "NUMBER", "0.00"),
        _number_format(people, 4, "DATE_TIME", "yyyy-mm-dd hh:mm"),
        _number_format(people, 3, "NUMBER", "0.00"),
    ])


def _bold(sheet_id: int, first: int, last: int | None, bold: bool) -> dict:
    rows = {"sheetId": sheet_id, "startRowIndex": first, **({"endRowIndex": last} if last else {})}
    return {"repeatCell": {"range": rows, "cell": {"userEnteredFormat": {"textFormat": {"bold": bold}}},
                           "fields": "userEnteredFormat.textFormat.bold"}}


def _number_format(sheet_id: int, column: int, kind: str, pattern: str) -> dict:
    return {"repeatCell": {"range": {"sheetId": sheet_id, "startRowIndex": 1, "startColumnIndex": column,
                                     "endColumnIndex": column + 1},
                           "cell": {"userEnteredFormat": {"numberFormat": {"type": kind, "pattern": pattern}}},
                           "fields": "userEnteredFormat.numberFormat"}}


def write(sheet: Sheet, entries: list[dict]) -> dict:
    """Update the rows already there (by Key), append the rest."""
    keys = [r[0] if r else "" for r in sheet.values(f"{RUNS_TAB}!A:A")]
    where = {key: number for number, key in enumerate(keys, start=1) if key}
    changed, new = [], []
    for entry in entries:
        line = where.get(entry["values"][0])
        if line and line > 1:
            changed.append({"range": f"{RUNS_TAB}!A{line}:{LAST_COLUMN}{line}", "values": [entry["values"]]})
        else:
            new.append(entry["values"])
    if changed:
        sheet.update(changed)
    if new:
        sheet.append(f"{RUNS_TAB}!A1:{LAST_COLUMN}1", new)
    return {"updated": len(changed), "added": len(new)}


# ----------------------------------------------------------- who writes
def _team_session():
    from . import updater

    return updater.service_session(SCOPE)


def _person_session():
    from . import updater

    return updater.person_session()


def writers():
    """The team's service account first (when its key is here), then the signed-in person."""
    from . import updater

    if updater.team_key() is not None:
        yield "team", _team_session
    yield "person", _person_session


_prepared: set = set()


def send_once() -> dict:
    """One scan and one batch. Raises when nothing could be written (kept for Settings)."""
    who = person()
    if who is None:
        return {"sent": 0, "why": "The sign-in is being restored."}
    entries = pending(who)
    if not entries:
        return {"sent": 0}
    refused = None
    for way, make in writers():
        try:
            sheet = Sheet(make())
            if way not in _prepared:
                prepare(sheet)
                _prepared.add(way)
            done = write(sheet, entries)
        except Refused as exc:
            refused = exc
            continue
        except PermissionError as exc:          # no key, not signed in, offline
            refused = exc
            continue
        _mark(entries)
        return {"sent": len(entries), "as": way, **done}
    raise Refused(str(refused) if refused else "Nothing could write to the team sheet.")


# ----------------------------------------------------------- status and thread
def _save_status(**values) -> None:
    current = status_saved()
    current.update(values)
    db.set_setting(STATUS_SETTING, json.dumps(current, ensure_ascii=False))


def status_saved() -> dict:
    try:
        value = json.loads(db.get_setting(STATUS_SETTING, "") or "{}")
    except ValueError:
        return {}
    return value if isinstance(value, dict) else {}


def status() -> dict:
    """For Settings: last sent, waiting, the last problem. Only the local database."""
    saved = status_saved()
    sent = db.query("SELECT COUNT(*) AS n, MAX(sent_at) AS last FROM team_record")
    last = sent[0]["last"] if sent else None
    return {"url": SHEET_URL, "sent": int(sent[0]["n"]) if sent else 0, "waiting": waiting_count(),
            "last_sent": _dt.datetime.fromtimestamp(last).strftime("%d %b %Y, %H:%M") if last else "",
            "problem": saved.get("problem", ""), "running": bool(_thread and _thread.is_alive())}


_wake = threading.Event()
_stop = threading.Event()
_thread: threading.Thread | None = None


def nudge() -> None:
    """A run just ended: send it soon (never waits, never fails)."""
    _wake.set()


def _loop() -> None:
    wait, failures = FIRST_WAIT, 0
    while not _stop.is_set():
        if _wake.wait(wait):
            _wake.clear()
            _stop.wait(SETTLE)
        if _stop.is_set():
            break
        try:
            result = send_once()
            failures, wait = 0, WAIT
            if result.get("sent"):
                _save_status(problem="")
                if result["sent"] >= BATCH:
                    wait = SETTLE              # more earlier runs to send
            elif result.get("why"):
                wait = FIRST_WAIT
        except Exception as exc:               # kept for Settings; never reaches a run
            failures += 1
            wait = min(MAX_WAIT, WAIT * 2 ** min(failures, 4))
            _save_status(problem=_scrub(str(exc))[:300], problem_at=time.time())
            log.warning("team record: %s", exc)


def start() -> None:
    """At app start, in an installed NoteCraft (never from the project folder or offline)."""
    global _thread
    from . import updater

    if updater._offline() or not updater.installed_root():
        return
    if _thread and _thread.is_alive():
        return
    _stop.clear()
    install_id()
    since()
    _thread = threading.Thread(target=_loop, name="team-record", daemon=True)
    _thread.start()


def stop() -> None:
    _stop.set()
    _wake.set()
