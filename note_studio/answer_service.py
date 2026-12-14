"""Solved answer copies from the app: a question paper (and, if the team has it, its answer key,
marking scheme or solutions), uploaded on New notes, becomes one Smart Queue item and one run
(the Notes lane makes it with engines/answers.py).

    submit    the form: the paper (required) and the key (optional), each a PDF or Word file
    execute   the run: read the paper, answer, check, diagrams, the Word file
    retry     Try again / Make again, with the same files and choices
    reuse     what a new run copies from the run it came from (launch calls it)"""
from __future__ import annotations

import hashlib
import json
import logging
import re
import shutil
import time
from pathlib import Path

from . import db, job_queue, make_service, models, requirements
from .engines import answers as answers_engine

log = logging.getLogger("note_studio.answers")

TYPE = "answer_copy"
SOURCE = "answers"
PREFIXES = {"paper": "paper - ", "key": "key - "}          # how each upload is named in the run's input folder


def _stored(role: str, name: str) -> str:
    return PREFIXES[role] + make_service.safe_name(name)


def _shown(stored: str) -> str:
    """The file's own name, without the "paper - " / "key - " the run folder adds."""
    for prefix in PREFIXES.values():
        if stored.startswith(prefix):
            return stored[len(prefix):]
    return stored


def _usable(role: str, name: str, data: bytes, limit_mb: int) -> None:
    """A PDF or Word (.docx) file within the size limit, or FormError in plain words."""
    from .answers import sources

    shown = make_service.safe_name(name)
    suffix = Path(shown).suffix.lower()
    what = "the question paper" if role == "paper" else "the answer key, marking scheme or solutions"
    if suffix == ".zip":
        raise make_service.FormError(f"{shown} is a ZIP. Add {what} itself, as a PDF or a Word (.docx) file.")
    if data[:4] == b"\xd0\xcf\x11\xe0" and "EncryptedPackage".encode("utf-16-le") in data:
        raise make_service.FormError(f"{shown} is locked with a password. Save a copy without the password "
                                     "and add that.")
    if suffix == ".doc" or data[:4] == b"\xd0\xcf\x11\xe0":
        raise make_service.FormError(f"{shown} is an old Word file (.doc). Open it in Word, save it as .docx "
                                     "(Word Document), then add it again.")
    if len(data) > limit_mb * 1024 * 1024:
        raise make_service.FormError(f"{shown} is larger than {limit_mb} MB.")
    if not sources.kind_of(shown, data):
        raise make_service.FormError(f"{shown} is not a PDF or Word (.docx) file. Add {what} as a PDF or a Word file.")


def submit(category: str, note_type: str, subject: str, language: str, options: dict,
           paper_upload: tuple[str, bytes] | None, key_upload: tuple[str, bytes] | None) -> tuple[int, bool]:
    """The paper (and key) as one Smart Queue item. Returns (id, created); the same request
    pressed twice is added once."""
    found = make_service.check(category, note_type, subject, language, options)
    if not paper_upload or not paper_upload[1]:
        raise make_service.FormError("Add the question paper (PDF or Word).")
    uploads = {"paper": paper_upload}
    if key_upload and key_upload[1]:
        uploads["key"] = key_upload
    limit = int(found["type"].get("max_file_mb", 100))
    for role, (name, data) in uploads.items():
        _usable(role, name, data, limit)
    digests = {role: hashlib.sha256(data).hexdigest() for role, (_name, data) in uploads.items()}
    if "key" in digests and digests["key"] == digests["paper"]:
        raise make_service.FormError(f"{make_service.safe_name(uploads['paper'][0])} and "
                                     f"{make_service.safe_name(uploads['key'][0])} are the same file. Add the answer "
                                     "key, marking scheme or solutions as the second file, or leave it empty.")
    stored = {role: _stored(role, name) for role, (name, _data) in uploads.items()}
    kept = {**options, "files": list(stored.values()), "paper_file": stored["paper"], "key_file": stored.get("key", "")}
    payload = {"category": category, "note_type": note_type, "subject": subject, "language": language,
               "options": kept, "file": stored["paper"]}
    key = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()
                         + (digests["paper"] + digests.get("key", "")).encode()).hexdigest()
    title = str(options.get("paper_title") or "").strip() or \
        re.sub(r"\.(pdf|docx)$", "", make_service.safe_name(paper_upload[0]), flags=re.I)
    return job_queue.submit("new_notes", title[:150], payload,
                            uploads=[(stored[role], data) for role, (_name, data) in uploads.items()], key=key)


# --------------------------------------------------------------------- the run
def _settings(run: dict, options: dict) -> answers_engine.Settings:
    resolved = requirements.resolve(run["category"], run["note_type"], run["subject"], run["language"],
                                    extra=options.get("instructions", ""))
    order = {stage: models.order(run["note_type"], stage) for stage in models.stages(run["note_type"])}
    return answers_engine.run_settings(options, resolved.text(*requirements.APPLIED[answers_engine.ENGINE]), order,
                                       language=run["language"])


def execute(run: dict) -> None:
    run_id = run["id"]
    options = json.loads(run["options_json"] or "{}")
    folder = Path(run["run_dir"]) if run["run_dir"] else make_service.run_dir(run_id)
    settings = _settings(run, options)

    def step(text, pct=None):
        make_service.event(run_id, "step", make_service.plain_step(text), pct)

    sheet, google = options.get("sheet"), None
    if sheet:                       # a row of a sheet (answer_sheet.py): its files come from Drive at its turn
        from . import answer_sheet, signin

        try:
            google = answer_sheet.google()
            if not options.get("paper_file"):
                step(f"Taking the question paper of row {sheet.get('row')} from Drive", 2)
                options = answer_sheet.fetch(google, run_id, options, folder)
        except signin.SignInNeeded as exc:
            make_service._sign_in_problem(run_id, options)
            make_service.finish(run_id, "failed", str(exc), error=str(exc))
            return
        except answer_sheet.SheetError as exc:
            _sheet_failed(google, sheet, str(exc))
            make_service.finish(run_id, "failed", str(exc), error=str(exc))
            return
        try:
            answer_sheet.mark(google, sheet, answer_sheet.MAKING)
        except Exception as exc:  # noqa: BLE001 - only the status; the links are written at the end
            log.warning("answer sheet run %s: status not written: %s", run_id, exc)

    paper_name = str(options.get("paper_file") or options.get("file") or "")
    key_name = str(options.get("key_file") or "")
    paper = folder / "input" / paper_name
    if not paper_name or not paper.is_file():
        make_service.finish(run_id, "failed", "The question paper of this request is missing.",
                            error="The question paper of this request is missing.")
        return
    key = folder / "input" / key_name if key_name else None
    if key is not None and not key.is_file():
        make_service.finish(run_id, "failed", "The answer key of this request is missing.",
                            error="The answer key of this request is missing.")
        return
    step(f"Making a solved answer copy from {_shown(paper_name)}" + (f" with {_shown(key_name)}" if key else "")
         + f" (AI model: {(settings.models.get('notes') or ['the default'])[0]})", 3)
    result = answers_engine.make((_shown(paper_name), paper.read_bytes()),
                                 (_shown(key_name), key.read_bytes()) if key is not None else None, folder, settings,
                                 token_provider=make_service.typeset_token, step=step, pdf_maker=make_pdf)
    delivered = None
    if sheet:
        from . import answer_sheet

        delivered = answer_sheet.deliver(google, options, result, step)
    _record(run_id, options, folder, result, delivered)


def _sheet_failed(google, sheet: dict, words: str) -> None:
    """The row's Status says the copy did not finish, and why (best effort: the run page says it too)."""
    from . import answer_sheet

    try:
        if google is not None:
            answer_sheet.mark(google, sheet, answer_sheet.FAILED, words)
    except Exception as exc:  # noqa: BLE001
        log.warning("answer sheet row %s: status not written: %s", sheet.get("row"), exc)


def make_pdf(docx: Path, pdf: Path, say) -> int:
    """The Word copy printed as a PDF by the signed-in Google account (tests replace this)."""
    from . import answer_pdf

    return answer_pdf.make(docx, pdf, say)


def checks_of(run: dict) -> list[dict]:
    """The quality report's checks, for the run page (the report stays in the run folder)."""
    try:
        report = json.loads((Path(run.get("run_dir") or "") / "quality_report.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [c for c in report.get("checks") or [] if isinstance(c, dict) and c.get("check")]


def done_words(result: answers_engine.Result) -> str:
    """Done: 39 questions (80 marks), 6 diagrams: 2 from your file, 3 drawn by PW AI, 1 box to fill."""
    marks = f" ({result.marks} mark{'s' if result.marks != 1 else ''})" if result.marks else ""
    diagrams = answers_engine.diagram_words(result.figures)
    count = f"{result.questions} question{'s' if result.questions != 1 else ''}"
    return f"Done: {count}{marks}" + (f", {diagrams}" if diagrams else "") + "."


def _record(run_id: int, options: dict, folder: Path, result: answers_engine.Result,
            delivered: dict | None = None) -> None:
    now = time.time()
    for position, item in enumerate(result.outputs, start=1):
        db.execute("INSERT INTO run_items (run_id, position, label, state, output_path, cost_inr, created_at, finished_at)"
                   " VALUES (?,?,?,?,?,?,?,?)", (run_id, position, item["label"], "complete", item["path"],
                                                 0, now, now))
        make_service.event(run_id, "output", item["label"], None, path=item["path"], file_type=item["kind"])
    if result.report:
        # Two downloads, the Word file then the PDF (the user, 9 Dec 2026); the checks are shown on the
        # run page in plain words, and the report stays in the run folder.
        report_path = folder / "quality_report.json"
        report_path.write_text(json.dumps(result.report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if result.state != "complete":
        if result.failure == "sign_in":
            db.execute("UPDATE runs SET options_json=? WHERE id=?",
                       (json.dumps({**options, "sign_in_problem": True}, ensure_ascii=False), run_id))
        make_service.finish(run_id, "failed", result.message, error=result.message, detail=result.detail,
                            cost=result.cost_inr)
        return
    state, message = "complete", done_words(result)
    if result.report.get("verdict") != "passed":
        state, message = "needs_attention", message + " Some checks need a look: they are listed on this page."
    if delivered and delivered.get("problem"):              # a sheet row: not saved in Drive or the sheet
        state, message = "needs_attention", message + " " + delivered["problem"]
    make_service.finish(run_id, state, message, cost=result.cost_inr)


# --------------------------------------------------------------------- again
def _run(run_id: int) -> dict | None:
    rows = db.query("SELECT * FROM runs WHERE id=?", (run_id,))
    return rows[0] if rows and rows[0]["engine"] == answers_engine.ENGINE else None


def retry(run_id: int) -> int | None:
    """The same paper (and key) with the same choices, queued again."""
    run = _run(run_id)
    if not run or run["state"] in ("waiting", "running"):
        return None
    options = json.loads(run["options_json"] or "{}")
    stored = [str(n) for n in options.get("files") or [] if n]
    paths = [Path(run["run_dir"] or "") / "input" / name for name in stored]
    if not paths or not all(p.is_file() for p in paths):
        return None
    kept = {k: v for k, v in options.items() if k not in ("file", "requirements", "queue_id", "sign_in_problem")}
    payload = {"category": run["category"], "note_type": run["note_type"], "subject": run["subject"],
               "language": run["language"], "options": kept, "file": str(options.get("paper_file") or stored[0]),
               "again_from": run_id}
    entry_id, _created = job_queue.submit("new_notes", run["title"], payload,
                                          uploads=[(p.name, p.read_bytes()) for p in paths], key=f"again-{run_id}")
    return entry_id


def reuse(payload: dict, folder: Path, run_id: int) -> None:
    """Try again after a run that stopped part way (or needs attention) starts with what that run
    paid for: the paper read and its check, the answers, the diagrams and the final check. Each step
    uses only what still fits (the same files, choices and rules)."""
    source = payload.get("again_from")
    old = _run(int(source)) if source else None
    if not old or not old["run_dir"] or old["state"] not in ("failed", "needs_attention", "stopped"):
        return
    prior = Path(old["run_dir"])
    copied = []
    for name, words in (("paper.json", "the paper read"), ("coverage.json", "the paper read"),
                        ("answers", "the answers"), ("figures.json", "the diagrams"),
                        ("final_check.json", "the final check")):
        found = sorted(prior.glob("answers-*.json")) if name == "answers" else [prior / name]
        for path in found:
            if path.is_file():
                shutil.copy2(path, folder / path.name)
                copied.append(words)
    pictures = prior / "figures"
    if pictures.is_dir():
        target = folder / "figures"
        target.mkdir(parents=True, exist_ok=True)
        for item in pictures.iterdir():
            if item.is_file():
                shutil.copy2(item, target / item.name)
                copied.append("the diagrams")
    if copied:
        words = ", ".join(dict.fromkeys(copied))
        make_service.event(run_id, "step", f"Reusing {words} from the earlier run where they still fit", 1)
