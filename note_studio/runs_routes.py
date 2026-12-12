"""Runs: every run with filters, one run page (live while it works), and its files."""
from __future__ import annotations

import json
from pathlib import Path

from fastapi import HTTPException, Request
from fastapi.responses import FileResponse, RedirectResponse

from . import audio_service, categories, check_service, db, engine_host, job_queue, make_service, note_types, older_runs

STATE_WORDS = {
    "waiting": ("Waiting", ""), "running": ("Making notes", "info"), "complete": ("Done", "ok"),
    "needs_attention": ("Needs attention", "warn"), "failed": ("Did not finish", "danger"),
    "stopped": ("Stopped", "warn"),
}
FILTERS = {"active": ("waiting", "running"), "done": ("complete",),
           "attention": ("needs_attention", "failed", "stopped")}
FILE_WORDS = {".pdf": "PDF", ".docx": "Word document", ".xlsx": "Excel workbook", ".md": "Text report",
              ".txt": "Text file", ".json": "Report", ".wav": "Audio (WAV)", ".mp3": "Audio (MP3)"}
AUDIO_FILES = (".wav", ".mp3")


def _decorate(run: dict) -> dict:
    run = dict(run)
    pack = categories.get(run["category"]) or {}
    entry = note_types.get(run["note_type"]) or {}
    run["category_label"] = pack.get("label", run["category"])
    run["type_label"] = entry.get("label", run["note_type"])
    subjects = {s["id"]: s["label"] for s in categories.subject_choices(pack)} if pack else {}
    run["subject_label"] = subjects.get(run["subject"], run["subject"])
    run["language_label"] = note_types.language_label(run["language"]) if run["language"] else ""
    run["state_words"], run["state_cls"] = STATE_WORDS.get(run["state"], (run["state"], ""))
    run["active"] = run["state"] in ("waiting", "running")
    run["options"] = json.loads(run.get("options_json") or "{}")
    return run


def _run(run_id: int) -> dict:
    rows = db.query("SELECT * FROM runs WHERE id=?", (run_id,))
    if not rows:
        raise HTTPException(404)
    run = _decorate(rows[0])
    run["events"] = db.query("SELECT * FROM run_events WHERE run_id=? AND kind IN ('step','output','done','warning') "
                             "ORDER BY id", (run_id,))
    run["files"] = db.query("SELECT * FROM run_items WHERE run_id=? ORDER BY position", (run_id,))
    for item in run["files"]:
        item["link"] = str(item["output_path"] or "").startswith("https://docs.google.com/")
        item["kind_words"] = "Google Doc" if item["link"] else \
            FILE_WORDS.get(Path(item["output_path"] or "").suffix.lower(), "File")
        item["audio"] = not item["link"] and Path(item["output_path"] or "").suffix.lower() in AUDIO_FILES
    run["checks"] = []
    if run.get("engine") == "answers":
        from . import answer_service

        # Answer copies: the Word file, then the PDF; the quality report is shown as checks, not a download
        # (runs made before 9 Dec 2026 listed it as a file).
        run["files"] = [f for f in run["files"] if Path(f["output_path"] or "").suffix.lower() != ".json"]
        run["checks"] = answer_service.checks_of(run)
    run["audio_script"] = audio_service.script_for(run)
    run["gdoc_sheet"] = run["source"] == "gdoc_sheet"
    run["sheet"] = run["source"] in ("sheet", "gdoc_sheet")
    run["stoppable"] = run["state"] == "running" and engine_host.running(run_id)
    run["checkable"] = check_service.checkable_file(run) is not None
    run["log"] = []
    if run["sheet"]:
        from .automation_service import OUTCOME_WORDS

        words = dict(OUTCOME_WORDS, planned=("Waiting", ""), running=("Making", "info")) if run["gdoc_sheet"] \
            else OUTCOME_WORDS
        for item in run["files"]:
            item["words"], item["cls"] = words.get(item["state"], (item["state"], ""))
        logs = db.query("SELECT data_json FROM run_events WHERE run_id=? AND kind='log' ORDER BY id DESC LIMIT 1",
                        (run_id,))
        run["log"] = json.loads(logs[0]["data_json"]).get("lines", []) if logs else []
    run["position"] = 0
    if run["state"] == "waiting":
        ahead = db.query("SELECT COUNT(*) AS n FROM runs WHERE state IN ('waiting','running') AND id<?", (run_id,))
        run["position"] = ahead[0]["n"]
    return run


def register(app, render, go):
    @app.get("/runs")
    def runs(request: Request, state: str = "", category: str = "", q: str = ""):
        sql, args = "SELECT * FROM runs WHERE 1=1", []
        if state in FILTERS:
            sql += f" AND state IN ({','.join('?' * len(FILTERS[state]))})"
            args += list(FILTERS[state])
        if category:
            sql += " AND category=?"
            args.append(category)
        if q.strip():
            sql += " AND title LIKE ?"
            args.append(f"%{q.strip()}%")
        rows = [_decorate(r) for r in db.query(sql + " ORDER BY id DESC LIMIT 200", tuple(args))]
        counts = {name: db.query(f"SELECT COUNT(*) AS n FROM runs WHERE state IN ({','.join('?' * len(v))})", v)[0]["n"]
                  for name, v in FILTERS.items()}
        return render(request, "runs.html", runs=rows, state=state, category=category, q=q, counts=counts,
                      packs=categories.all_packs(), hold=job_queue.held(),
                      waiting=db.query("SELECT COUNT(*) AS n FROM runs WHERE state='waiting'")[0]["n"])

    # Before /runs/{run_id}: "older" is not a run number.
    @app.get("/runs/older")
    def older(request: Request):
        return render(request, "runs_older.html", runs=older_runs.upsc_runs(), folder=str(older_runs.upsc_runs_dir()))

    @app.get("/runs/older/upsc/{name}")
    def older_run(request: Request, name: str):
        run = older_runs.upsc_run(name)
        if run is None:
            raise HTTPException(404)
        return render(request, "older_run.html", run=run)

    @app.get("/runs/older/upsc/{name}/files/{filename}")
    def older_file(name: str, filename: str):
        path = older_runs.upsc_file(name, filename)
        if path is None or not path.is_file():
            raise HTTPException(404)
        return FileResponse(path, filename=path.name)

    @app.get("/runs/{run_id}")
    def run_page(request: Request, run_id: int):
        run = _run(run_id)
        if run["source"] == "practice":
            return RedirectResponse(f"/practice/{run_id}", 303)
        return render(request, "run.html", run=run, hold=job_queue.held())

    @app.get("/runs/{run_id}/card")
    def run_card(request: Request, run_id: int):
        return render(request, "_run_card.html", run=_run(run_id), hold=job_queue.held())

    @app.get("/runs/{run_id}/files/{item_id}")
    def run_file(run_id: int, item_id: int):
        rows = db.query("SELECT * FROM run_items WHERE id=? AND run_id=?", (item_id, run_id))
        if not rows or not rows[0]["output_path"]:
            raise HTTPException(404)
        if rows[0]["output_path"].startswith("https://docs.google.com/document/d/"):
            return RedirectResponse(rows[0]["output_path"], 303)     # a Google Doc made by the run
        path = Path(rows[0]["output_path"])
        root = make_service.runs_root().resolve()
        if not path.is_file() or root not in path.resolve().parents:
            raise HTTPException(404)
        return FileResponse(path, filename=rows[0]["label"] or path.name)

    @app.post("/runs/{run_id}/stop")
    def stop(run_id: int):
        rows = db.query("SELECT source FROM runs WHERE id=?", (run_id,))
        if rows and rows[0]["source"] == "gdoc_sheet":
            from . import gdoc_service

            if not gdoc_service.stop_sheet(run_id):
                return go(f"/runs/{run_id}", "This sheet run is not running right now.", "info")
            return go(f"/runs/{run_id}", "Stopping after the rows being made now. Rows not reached stay ready "
                                         "for the next run.", "ok")
        if not make_service.stop(run_id):
            return go(f"/runs/{run_id}", "This run is not being made right now.", "info")
        return go(f"/runs/{run_id}", "Stopped. The Smart Queue holds until you press Continue.", "ok")

    @app.post("/runs/{run_id}/audio")
    async def speak_script(request: Request, run_id: int):
        """Audio notes: the script as the team fixed it on this page, spoken in a new run."""
        form = await request.form()
        try:
            _entry, created = audio_service.speak_script(run_id, str(form.get("script", "")))
        except make_service.FormError as problem:
            return go(f"/runs/{run_id}#script", str(problem), "warn")
        if not created:
            return go("/queue", "This script is already in the Smart Queue: it was not added twice.", "info")
        return go("/queue", "Added to the Smart Queue: the audio is made from your script. Parts of the script you "
                            "did not change reuse the audio already made.", "ok")

    @app.post("/runs/{run_id}/again")
    def again(run_id: int):
        rows = db.query("SELECT source FROM runs WHERE id=?", (run_id,))
        if rows and rows[0]["source"] == "check":
            if check_service.again(run_id) is None:
                return go(f"/runs/{run_id}", "This check cannot be run again (its file is missing).", "warn")
            return go("/queue", "Added the check to the Smart Queue again.", "ok")
        if rows and rows[0]["source"] == "gdoc_sheet":
            from . import gdoc_service

            again = gdoc_service.retry_sheet(run_id)
            if again is None:
                return go(f"/runs/{run_id}", "Every row of this run has its Google Doc: nothing to make again.", "info")
            left = "1 row" if again[1] == 1 else f"{again[1]} rows"
            return go("/queue", f"Added the {left} that did not finish to the Smart Queue. Work they saved is reused.",
                      "ok")
        entry_id = make_service.retry(run_id)
        if entry_id is None:
            return go(f"/runs/{run_id}", "This run cannot be made again (its lecture file is missing).", "warn")
        return go("/queue", "Added to the Smart Queue again, with the same choices.", "ok")
