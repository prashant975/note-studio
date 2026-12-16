"""Phase 4 check 1: queue 3 PDFs and 1 sheet run. The two lanes work side by
side, each in order; Stop holds the queue; Continue goes on; a restart stops
what was running and holds what waits. Stubbed model and Google: no cost."""
from __future__ import annotations

import json
import os
import re
import threading
import time

from note_studio import automation_service as auto
from note_studio import db, job_queue, make_service, old_app, signin
from tests.test_automation import SHEETS, FakeAuth, fake_run_targets

NOTES = {"teacher_name": "Saleem Ahmad Sir", "logo_watermark": True}


def _sign_in_fake(tmp_path, monkeypatch):
    folder = tmp_path / "old_app"
    folder.mkdir(exist_ok=True)
    (folder / "sheets.json").write_text(json.dumps(SHEETS), encoding="utf-8")
    old_app.adopt_default()
    for key, value in old_app.environment().items():
        os.environ[key] = value
    monkeypatch.setattr(signin, "_state", {"auth": FakeAuth(), "folder": old_app.state_dir()})
    monkeypatch.setattr(auto, "_state", {"controller": None, "auth": None, "run_id": None, "check": None,
                                         "old_app": (0.0, False)})
    from sheets_bridge.webui import RunController

    monkeypatch.setattr(RunController, "_check_model", lambda self, model: None)


def test_three_pdfs_and_a_sheet_run_side_by_side_then_stop_and_continue(client, fake_model, lecture_pdf,
                                                                         tmp_path, monkeypatch):
    _sign_in_fake(tmp_path, monkeypatch)
    job_queue.set_at_once(1)                                    # this test follows one at a time, in order
    gate = threading.Event()
    sheet_calls: list = []
    monkeypatch.setattr("sheets_bridge.batch.run_targets", fake_run_targets(sheet_calls, wait=gate, rows=(5, 6)))
    job_queue.hold("paused")                                    # add everything first, then let it go
    make_service.submit("neet_jee", "concise_handdrawn", "auto", "auto", NOTES,
                        [("A.pdf", lecture_pdf), ("B.pdf", lecture_pdf), ("C.pdf", lecture_pdf)])
    auto.enqueue({"dryRun": False, "profiles": ["Lakshya JEE 2027"], "subject": "sheet", "category": "neet_jee",
                  "showPageNumbers": True, "limit": None, "row": None, "redo": False, "maxCost": None,
                  "sanskritStyle": "hindi", "model": ""})
    page = client.get("/queue").text
    assert len(re.findall(r'action="/queue/\d+/remove"', page)) == 4 and "You paused the queue" in page

    client.post("/queue/continue")
    # the sheet run waits at its gate while the Notes lane makes A, B and C, in order
    deadline = time.time() + 120
    while time.time() < deadline and len(db.query("SELECT id FROM runs WHERE source='upload' AND state='complete'")) < 3:
        time.sleep(0.1)
    notes = db.query("SELECT title, state FROM runs WHERE source='upload' ORDER BY id")
    assert [(n["title"], n["state"]) for n in notes] == [("A", "complete"), ("B", "complete"), ("C", "complete")]
    assert auto.running()                                        # ... and the sheet run was going all along
    assert "Running" in client.get("/queue/card").text

    client.post("/automation/stop")                              # Stop holds the queue
    assert job_queue.held() == "stop"
    make_service.submit("neet_jee", "concise_handdrawn", "auto", "auto", NOTES, [("D.pdf", lecture_pdf)])
    gate.set()
    job_queue.wait_idle(30)
    assert db.query("SELECT state FROM job_queue WHERE title='D'")[0]["state"] == "waiting"   # not over a Stop
    sheet = db.query("SELECT * FROM runs WHERE source='sheet'")[0]
    assert sheet["state"] == "needs_attention" and "not reached" in sheet["message"]
    start_another = client.get(f"/runs/{sheet['id']}").text.split("Start another")[0].rsplit("<a ", 1)[1]
    assert 'href="/automation"' in start_another                     # back to the sheets, not New notes

    client.post("/queue/continue")
    assert job_queue.wait_idle(120)
    assert db.query("SELECT state FROM runs WHERE title='D'")[0]["state"] == "complete"
    assert [e["state"] for e in job_queue.finished()].count("done") == 5


def test_a_restart_stops_what_ran_and_holds_what_waits(client, lecture_pdf):
    job_queue.hold("paused")
    added = make_service.submit("neet_jee", "concise_handdrawn", "auto", "auto", NOTES,
                                [("A.pdf", lecture_pdf), ("B.pdf", lecture_pdf)])
    first = added[0][0]
    db.execute("UPDATE job_queue SET state='running' WHERE id=?", (first,))      # A was being made ...
    db.recover()                                                                 # ... when NoteCraft closed
    # (the "paused" hold stays until recover() replaces it, so the pump cannot start B in between)
    assert job_queue.get(first)["state"] == "stopped"                            # never paid for twice
    assert job_queue.held() == "restart" and job_queue.position(added[1][0]) == 0
    assert "closed and opened again" in client.get("/queue").text


class _Launcher:
    """A launcher that records how many items run at once; each waits until released (or 5 s)."""

    def __init__(self):
        self.lock, self.now, self.most, self.started = threading.Lock(), 0, 0, []
        self.release = threading.Event()
        self.pairs: list = []                      # (title, others running at its start)

    def __call__(self, entry):
        with self.lock:
            self.now += 1
            self.most = max(self.most, self.now)
            self.started.append(entry["title"])
            self.pairs.append((entry["title"], self.now - 1))
        self.release.wait(5)
        with self.lock:
            self.now -= 1
        return "done", "made", None


def _add(kind: str, title: str, note_type: str = "") -> int:
    payload = {"note_type": note_type} if note_type else {}
    return job_queue.submit(kind, title, payload, key=f"{kind}-{title}")[0]


def _states() -> dict:
    return {r["title"]: r["state"] for r in db.query("SELECT title, state FROM job_queue")}


def _until(check, seconds: float = 10) -> bool:
    deadline = time.time() + seconds
    while time.time() < deadline:
        if check():
            return True
        job_queue.wake()
        time.sleep(0.02)
    return False


def test_new_notes_are_made_three_at_a_time_in_the_order_added(client, monkeypatch):
    launch = _Launcher()
    monkeypatch.setitem(job_queue.LAUNCHERS, "new_notes", launch)
    monkeypatch.setattr(job_queue, "STAGGER", 0.0)
    assert job_queue.at_once() == 3                              # the default
    job_queue.hold("paused")
    for title, note_type in (("A", "concise_handdrawn"), ("B", "typeset_notes"), ("C", "audio_notes"),
                             ("D", "concise_handdrawn")):
        _add("new_notes", title, note_type)
    job_queue.resume()
    assert _until(lambda: len(launch.started) == 3)
    time.sleep(0.2)
    assert _states() == {"A": "running", "B": "running", "C": "running", "D": "waiting"}   # D waits for a place
    assert sorted(launch.started) == ["A", "B", "C"] and launch.now == 3
    assert "up to 3 at the same time" in client.get("/queue/card").text
    launch.release.set()
    assert job_queue.wait_idle(30)
    assert launch.started[-1] == "D" and launch.most == 3
    assert [e["state"] for e in job_queue.finished()].count("done") == 4


def test_an_engine_that_runs_as_its_own_program_makes_one_at_a_time(client, monkeypatch):
    launch = _Launcher()
    for kind in ("new_notes", "check"):
        monkeypatch.setitem(job_queue.LAUNCHERS, kind, launch)
    monkeypatch.setattr(job_queue, "STAGGER", 0.0)
    job_queue.hold("paused")
    _add("new_notes", "Book 1", "pw_books_handwritten")
    _add("new_notes", "Book 2", "pw_books_handwritten")
    _add("check", "Check 1")
    _add("check", "Check 2")
    _add("new_notes", "Drawn", "concise_handdrawn")
    job_queue.resume()
    assert _until(lambda: len(launch.started) == 3)
    time.sleep(0.2)
    assert _states() == {"Book 1": "running", "Book 2": "waiting", "Check 1": "running", "Check 2": "waiting",
                         "Drawn": "running"}                          # the second of each waits
    launch.release.set()
    assert job_queue.wait_idle(30)
    assert sorted(launch.started) == ["Book 1", "Book 2", "Check 1", "Check 2", "Drawn"]


def test_three_hand_drawn_lectures_made_at_once_each_keep_their_own_run(client, fake_model, lecture_pdf,
                                                                        monkeypatch):
    monkeypatch.setattr(job_queue, "STAGGER", 0.0)
    job_queue.hold("paused")
    make_service.submit("neet_jee", "concise_handdrawn", "auto", "auto", NOTES,
                        [("A.pdf", lecture_pdf), ("B.pdf", lecture_pdf), ("C.pdf", lecture_pdf)])
    job_queue.resume()
    assert job_queue.wait_idle(120)
    runs = db.query("SELECT * FROM runs WHERE source='upload' ORDER BY title")
    assert [(r["title"], r["state"]) for r in runs] == [("A", "complete"), ("B", "complete"), ("C", "complete")]
    for run in runs:                                       # each made its own PDF, in its own folder
        items = db.query("SELECT output_path FROM run_items WHERE run_id=?", (run["id"],))
        pdfs = [i["output_path"] for i in items if str(i["output_path"]).endswith(".pdf")]
        assert pdfs and all(p.startswith(run["run_dir"]) and os.path.isfile(p) for p in pdfs), run["title"]
    assert len({r["run_dir"] for r in runs}) == 3


def test_each_start_waits_a_moment_after_the_last(client, monkeypatch):
    launch = _Launcher()
    monkeypatch.setitem(job_queue.LAUNCHERS, "new_notes", launch)
    monkeypatch.setattr(job_queue, "STAGGER", 0.6)
    job_queue.hold("paused")
    for title in ("A", "B"):
        _add("new_notes", title, "concise_handdrawn")
    job_queue.resume()
    assert _until(lambda: len(launch.started) == 1)
    started = time.time()
    assert _until(lambda: len(launch.started) == 2)
    assert time.time() - started > 0.3                                  # B waited after A started
    launch.release.set()
    assert job_queue.wait_idle(30)


def test_how_many_at_once_is_set_on_the_queue_page(client):
    page = client.get("/queue").text
    assert 'action="/queue/at-once"' in page and '<option value="3" selected>' in page
    answer = client.post("/queue/at-once", data={"at_once": "2"}, follow_redirects=False)
    assert answer.status_code == 303 and job_queue.at_once() == 2
    assert "up to 2 at the same time" in client.get("/queue").text
    client.post("/queue/at-once", data={"at_once": "1"})
    assert job_queue.at_once() == 1 and "New notes, one at a time" in client.get("/queue").text
    client.post("/queue/at-once", data={"at_once": "9"})
    assert job_queue.at_once() == job_queue.AT_ONCE_MAX
    client.post("/queue/at-once", data={"at_once": "many"})
    assert job_queue.at_once() == job_queue.AT_ONCE_DEFAULT
    assert job_queue.at_once("sheets") == 1


def test_the_strip_shows_on_the_task_pages(client, lecture_pdf):
    job_queue.hold("paused")
    make_service.submit("neet_jee", "concise_handdrawn", "auto", "auto", NOTES, [("A.pdf", lecture_pdf)])
    for path in ("/new", "/automation"):
        page = client.get(path).text
        assert "Smart Queue: 1 waiting" in page and "holding" in page, path
