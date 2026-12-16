"""Solved answer copies (note_studio/answers), in this process:

    1 sources   the question paper (+ answer key) uploads -> Source each               (free)
    2 paper     the paper's questions, marks and choices (+ the key's answers)         (stage "paper")
    3 coverage  the reading checked against every page of the file, repaired once      (stage "paper")
    4 answers   every question answered, section by section; the file's verified
                solutions formatted only, their words compared and kept               (stage "notes")
    5 checks    tidied and checked here, free                                          (free)
    6 figures   each diagram: from the uploaded file, else drawn by PW AI, else a box  (stage "figures")
    7 Word      the copy in the team's answer-copy format -> "<paper>_Answer_Copy.docx" (free)
    8 final     the printed PDF inspected page by page, one notation fix printed again (stage "qc")

Steps 3 and 8 are concise notes' checks (notesbot/source_coverage.py and final_quality.py), for
answer copies; they replaced the answer copy's own PW AI re-check (14 Dec 2026), which passed a copy
that had lost 29 of its 30 questions. An uploaded key is followed exactly; the team verifies a
file's solutions before upload, so the copy only formats them.
Each step saves its work in the run folder (paper.json, coverage.json, answers-NN.json,
answers-exact.json, figures.json and figures/, final_check.json), so Try again reuses what was
already paid for. A diagram that cannot be made never stops the copy: it becomes a labelled box
and the report says why."""
from __future__ import annotations

import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from ..answers import model

ENGINE = "answers"
REVISION = model.REVISION
DIAGRAMS = ("draw", "box")
LANGUAGES = ("auto",) + model.LANGUAGES
MAX_TITLE = 160
FAILURE_WORDS = {
    "source": "The question paper (or the answer key) could not be opened.",
    "paper": "The question paper could not be read into its questions.",
    "answers": "The answers could not be written for this paper.",
    "check": "The answers are written, but they could not be checked.",
    "docx": "The answers are ready, but the Word file could not be made.",
}
KEY_WORDS = {"answer_key": "Answer key", "marking_scheme": "Marking scheme", "solutions": "Solutions"}


@dataclass
class Settings:
    title: str = ""
    diagrams: str = "draw"              # draw: from the file, else PW AI | box: from the file, else a box
    language: str = "auto"              # auto | english | hindi | sanskrit
    logo: bool = True
    rules: str = ""
    models: dict = field(default_factory=dict)


@dataclass
class Result:
    state: str                          # complete | failed
    outputs: list = field(default_factory=list)       # [{"path", "label", "kind"}]
    cost_inr: float = 0.0
    calls: int = 0
    failure: str = ""                   # source | paper | answers | check | docx | sign_in | model_budget_exceeded
    message: str = ""
    detail: str = ""
    report: dict = field(default_factory=dict)
    questions: int = 0
    marks: float = 0
    figures: dict = field(default_factory=lambda: {"file": 0, "ai": 0, "box": 0})


def run_settings(options: dict, rules: str, models: dict, language: str = "auto") -> Settings:
    """Settings from a run's saved options and language (the form checked them; odd values fall back)."""
    diagrams = str(options.get("diagrams") or "draw")
    return Settings(title=" ".join(str(options.get("paper_title") or "").split())[:MAX_TITLE],
                    diagrams=diagrams if diagrams in DIAGRAMS else "draw",
                    language=language if language in LANGUAGES else "auto",
                    logo=options.get("logo") is not False, rules=rules, models=models)


class _Paid:
    """The PW AI session, made only when something must be paid for."""

    def __init__(self, token_provider, filename: str, say):
        self.token_provider, self.filename, self.say = token_provider, filename, say
        self.pages = 1
        self.session = None

    def get(self):
        if self.session is None:
            from .. import engine_catalog
            from ..typeset import ai

            engine_catalog.put_shortnotes_on_path()                 # pw_access, as for the typeset notes
            import pw_access

            self.session = ai.Session(self.token_provider(), pw_access.new_task_id("studio-answers"),
                                      self.filename[:120], self.pages, log=lambda line: self.say(line, None))
        return self.session

    def cost(self) -> tuple[float, int, list]:
        if self.session is None:
            return 0.0, 0, []
        return self.session.cost, len(self.session.calls), self.session.calls


def _steps():
    """The step modules, imported when a copy is made (tests put stand-ins in their place)."""
    from ..answers import answer, checks, docx_writer, figures, paper, sources

    return sources, paper, answer, checks, figures, docx_writer


def _quality_steps():
    """Concise notes' checks, for answer copies: the reading against the file, the printed PDF."""
    from ..answers import coverage, final_check

    return coverage, final_check


def _exact_checks(copy: dict) -> list[dict]:
    kept = copy.get("exact") if isinstance(copy.get("exact"), dict) else {}
    checked = list(kept.get("checked") or [])
    if not checked:
        return []
    again, from_file = list(kept.get("asked_again") or []), list(kept.get("from_file") or [])
    detail = f"{_counted(len(checked), 'answer')} from the file compared word for word"
    if again:
        detail += f"; Q.{', Q.'.join(again)} changed words and {'were' if len(again) != 1 else 'was'} formatted again"
    if from_file:
        detail += (f"; Q.{', Q.'.join(from_file)} printed straight from the file, in its own words, because PW AI "
                   "kept changing them")
    return [{"check": "Verified answers kept word for word", "result": "ok", "detail": detail + "."}]


def _pages(source) -> int:
    pages = getattr(source, "pages", 0)
    count = pages if isinstance(pages, int) else len(pages or [])
    return max(1, count)


def _number(value) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _whole(value: float):
    return int(value) if float(value).is_integer() else value


def total_marks(paper: dict) -> float:
    """The paper's maximum marks, else the sum of its questions' marks."""
    total = _number(paper.get("max_marks")) or sum(_number(q.get("marks")) for q in paper.get("questions") or [])
    return _whole(total)


def _figures(step, paid: _Paid, settings: Settings, copy: dict, sources: dict, folder: Path, say) -> tuple[dict, str]:
    """(id -> FIGURE_RESULT, what went wrong). A diagram never stops the copy: whatever could not be
    made becomes a labelled box, with the reason in plain words."""
    wanted = copy.get("figures") or {}
    problem = ""
    found: dict = {}
    if wanted:
        try:
            # A diagram of an answer formatted from the file is the file's own or a box: PW AI draws
            # only for answers it wrote itself.
            formatted = {str(n) for n in (copy.get("exact") or {}).get("formatted") or []}
            from_file = bool(formatted) and all(str(f.get("question") or "") in formatted for f in wanted.values())
            found = dict(step.resolve(paid.get, settings.models, copy, sources,
                                      draw=settings.diagrams == "draw" and not from_file,
                                      folder=folder, say=say) or {})
        except Exception as failure:                                 # noqa: BLE001 - a diagram never fails the copy
            problem = str(failure).strip() or "The diagrams could not be made."
    for ident in wanted:
        if not isinstance(found.get(ident), dict):
            found[ident] = {"id": ident, "source": "box", "path": "", "width_cm": 9.0, "cost_inr": 0.0,
                            "problems": [problem or "No picture was made for it."]}
    return found, problem


def _doubt_words(item) -> str:
    if not isinstance(item, dict):
        return str(item or "").strip()
    number = str(item.get("question") or item.get("number") or "").strip()
    words = next((str(item[k]).strip() for k in ("detail", "doubt", "reason", "why", "text") if item.get(k)), "")
    if number and words:
        return f"Q{number}: {words}"
    return words or (f"Q{number}" if number else "")


def _counted(count: int, one: str, many: str | None = None) -> str:
    return f"{count} {one if count == 1 else (many or one + 's')}"


def diagram_words(counts: dict) -> str:
    """6 diagrams: 2 from your file, 3 drawn by PW AI, 1 box to fill ("" when there are none)."""
    total = sum(counts.get(k, 0) for k in ("file", "ai", "box"))
    if not total:
        return ""
    parts = [f"{counts['file']} from your file" if counts.get("file") else "",
             f"{counts['ai']} drawn by PW AI" if counts.get("ai") else "",
             _counted(counts["box"], "box to fill", "boxes to fill") if counts.get("box") else ""]
    return f"{_counted(total, 'diagram')}: " + ", ".join(p for p in parts if p)


def _figure_checks(settings: Settings, copy: dict, found: dict, problem: str) -> list[dict]:
    wanted = copy.get("figures") or {}
    if not wanted:
        return [{"check": "Diagrams", "result": "ok", "detail": "This copy needs no diagrams."}]
    counts = {k: sum(1 for f in found.values() if f.get("source") == k) for k in ("file", "ai", "box")}

    def named(ident: str) -> str:
        figure = wanted.get(ident) or {}
        where = f" (Q{figure['question']})" if figure.get("question") else ""
        caption = str(figure.get("caption") or figure.get("description") or "").strip()
        return f"{ident}{where}" + (f" {caption}" if caption else "")

    def why(ident: str) -> str:
        reasons = "; ".join(str(p) for p in found[ident].get("problems") or [] if str(p).strip())
        return f"{named(ident)}: {reasons}" if reasons else named(ident)

    boxes = [i for i, f in found.items() if f.get("source") == "box"]
    missing_sources = {i for i in boxes if (wanted.get(i) or {}).get("ref")}
    maps = [i for i in boxes if i not in missing_sources and (wanted.get(i) or {}).get("kind") == "map"]
    missed = [i for i in boxes if i in missing_sources or (i not in maps and settings.diagrams == "draw")]
    detail = diagram_words(counts) + "."
    if missed:
        detail += " A labelled box is left for the team for each of these diagrams. " + " ".join(
            why(i).rstrip(".") + "." for i in missed)
    if problem:
        detail += f" {problem}"
    checks = [{"check": "Diagrams", "result": "attention" if missed else "ok", "detail": detail}]
    if maps:
        checks.append({"check": "Maps", "result": "advice",
                       "detail": "Maps are left as labelled boxes for the team to fill: " + "; ".join(named(i) for i in maps)})
    chosen = [i for i in boxes if i not in maps and i not in missed]
    if chosen:
        checks.append({"check": "Diagrams left as boxes, as chosen", "result": "advice",
                       "detail": "Not in your file, so a labelled box is left for the team: "
                                 + "; ".join(named(i) for i in chosen)})
    drawn = [i for i, f in found.items() if f.get("source") == "ai" and f.get("problems")]
    if drawn:
        checks.append({"check": "Drawn diagrams to look over", "result": "advice",
                       "detail": "The label check found: " + "; ".join(why(i) for i in drawn)})
    return checks


def _word_detail(stats: dict) -> str:
    parts = []
    if stats.get("est_pages"):
        parts.append(f"about {stats['est_pages']} pages")
    placed = [_counted(int(stats[k]), one) for k, one in (("equations", "equation"), ("tables", "table"),
                                                          ("figures_placed", "picture"), ("boxes", "box"))
              if stats.get(k)]
    if placed:
        parts.append(", ".join(placed))
    scripts = [_counted(int(stats[k]), one) for k, one in (("sub_runs", "subscript"), ("sup_runs", "superscript"))
               if stats.get(k)]
    if scripts:
        parts.append(" and ".join(scripts))
    return "; ".join(parts) or "Written in the answer-copy format"


def _pdf(pdf_maker, target: Path, result: Result, say, print_copy: Callable[[Path], object] | None = None) -> dict:
    """The PDF beside the Word file (its own check). Google prints ``print_copy``'s file when there
    is one: the same answer copy laid out for Google Docs (docx_writer printer="google"), made in
    a folder of its own and removed afterwards. A PDF that could not be made leaves the Word file
    standing: the check says why, and Try again makes it with no AI cost."""
    pdf = target.with_suffix(".pdf")
    say("Making the PDF: Google prints the answer copy", 92)
    folder = target.parent / "print_copy"
    try:
        source = target
        if print_copy is not None:
            folder.mkdir(parents=True, exist_ok=True)
            source = folder / target.name
            print_copy(source)
        pages = int(pdf_maker(source, pdf, lambda text: say(text, None)))
    except Exception as problem:                                    # noqa: BLE001 - plain words in the report
        if type(problem).__name__ == "SignInNeeded":
            reason = "Google is not signed in (Settings → Sign in)"
        else:
            reason = str(problem).strip().rstrip(".") or type(problem).__name__
        return {"check": "PDF file", "result": "attention",
                "detail": f"The PDF could not be made: {reason}. The Word file is ready; press Try again to make "
                          "the PDF (no AI cost)."}
    finally:
        shutil.rmtree(folder, ignore_errors=True)
    result.outputs.append({"path": str(pdf), "label": pdf.name, "kind": "pdf"})
    return {"check": "PDF file", "result": "ok",
            "detail": f"{pdf.name}: {_counted(pages, 'page')}, printed by Google Docs."}


def _report(settings: Settings, paper: dict, key: dict | None, key_uploaded: bool, copy: dict, findings: list[dict],
            tidied: list, found: dict, problem: str, stats: dict, target: Path, paid: _Paid,
            pdf_check: dict | None = None) -> dict:
    questions = model.copy_questions(copy)
    checks = [{"check": "Question paper read", "result": "ok", "detail":
               f"{_counted(len(paper.get('questions') or []), 'question')} in "
               f"{_counted(len(paper.get('sections') or []), 'section')}, "
               f"{total_marks(paper)} mark{'s' if total_marks(paper) != 1 else ''}"
               + (f"; {model.header_line(paper)}" if model.header_line(paper) else "")
               + f"; answers written in {str(paper.get('language') or copy.get('language') or 'the paper language').title()}."}]
    if key:
        source = KEY_WORDS.get(str(key.get("kind") or ""), "The answer key") if key_uploaded \
            else "The paper's own solutions"
        checks.append({"check": "Answer key followed", "result": "ok", "detail":
                       f"{source}: the key's answers are printed for "
                       f"{_counted(len(key.get('answers') or {}), 'question')}."})
    checks += [dict(f) for f in findings if isinstance(f, dict)]
    doubts = [w for w in (_doubt_words(d) for d in copy.get("doubts") or []) if w]
    if tidied:
        checks.append({"check": "Tidied before checking", "result": "advice",
                       "detail": "; ".join(str(t) for t in tidied[:30])})
    checks += _figure_checks(settings, copy, found, problem)
    checks.append({"check": "Word file", "result": "ok", "detail": f"{target.name}: {_word_detail(stats)}."})
    if pdf_check:
        checks.append(pdf_check)
    counts ={k: sum(1 for f in found.values() if f.get("source") == k) for k in ("file", "ai", "box")}
    cost, _count, calls = paid.cost()
    figures = [{"id": ident, "source": f.get("source"), "kind": (copy.get("figures") or {}).get(ident, {}).get("kind", ""),
                "question": (copy.get("figures") or {}).get(ident, {}).get("question", ""),
                "caption": (copy.get("figures") or {}).get(ident, {}).get("caption", ""),
                "problems": list(f.get("problems") or []), "cost_inr": f.get("cost_inr", 0.0)}
               for ident, f in found.items()]
    summary = {k: paper.get(k, "") for k in ("board", "class", "subject", "code", "year", "set", "time",
                                             "max_marks", "language")}
    summary.update(sections=len(paper.get("sections") or []), questions=len(paper.get("questions") or []),
                   has_answers=bool(paper.get("has_answers")),
                   key={"kind": key.get("kind", ""), "code": key.get("code", ""),
                        "answers": len(key.get("answers") or {})} if key else None)
    return {"verdict": "needs_attention" if any(c.get("result") == "attention" for c in checks) else "passed",
            "engine": ENGINE, "revision": REVISION, "file": target.name, "title": copy.get("title", ""),
            "diagrams": settings.diagrams, "language": settings.language, "paper": summary,
            "counts": {"questions": len(questions), "marks": total_marks(paper), "figures": counts},
            "checks": checks, "key_doubts": doubts, "tidied": list(tidied), "figures": figures,
            "word": stats, "cost_inr": cost, "calls": calls}


def _failed(result: Result, failure: BaseException, paid: _Paid, done: list[str]) -> Result:
    from ..typeset import ai

    code = getattr(failure, "code", "")
    if type(failure).__name__ == "SignInNeeded" or code == "sign_in":
        result.failure, result.message = "sign_in", str(failure)
    elif code == "budget":
        result.failure, result.message = "model_budget_exceeded", str(failure)
    elif isinstance(failure, model.AnswerError) and code == "source":
        result.failure, result.message = "source", str(failure) or FAILURE_WORDS["source"]
    elif isinstance(failure, (model.AnswerError, ai.AIError)):
        result.message = f"{result.message} {failure}".strip()
    saved = f" ({', '.join(done)})" if done else ""
    if result.failure in ("sign_in", "model_budget_exceeded"):
        result.message += f" Try again reuses the work already done{saved}."
    elif done:
        result.message += f" Press Try again: the work already done{saved} is reused."
    result.cost_inr, result.calls, _ = paid.cost()
    result.detail = f"{type(failure).__module__}.{type(failure).__qualname__}"
    return result


def make(paper: tuple[str, bytes], key: tuple[str, bytes] | None, out_dir: Path, settings: Settings, *,
         token_provider: Callable[[], Callable[[], str]],
         step: Callable[[str, int | None], None] | None = None,
         pdf_maker: Callable[[Path, Path, Callable[[str], None]], int] | None = None) -> Result:
    """A question paper (and its answer key) -> the solved answer copy (.docx), with ``pdf_maker``
    its PDF too, and its report in ``out_dir``."""
    say = step or (lambda text, pct=None: None)
    folder = Path(out_dir)
    folder.mkdir(parents=True, exist_ok=True)
    result = Result(state="failed", failure="source", message=FAILURE_WORDS["source"])
    paid = _Paid(token_provider, str(paper[0] if paper else "") or "Question paper", say)
    done: list[str] = []
    stages = settings.models
    try:
        sources_step, paper_step, answer_step, checks_step, figures_step, writer = _steps()
        say("Opening the question paper" + (" and the answer key" if key else ""), 4)
        paper_source = sources_step.load("paper", paper[0], paper[1])
        key_source = sources_step.load("key", key[0], key[1]) if key else None
        sources = {"paper": paper_source, "key": key_source}
        paid.pages = _pages(paper_source)

        result.failure, result.message = "paper", FAILURE_WORDS["paper"]
        say("Reading the question paper: every question, its marks and its choices"
            + (", and the answers in the key" if key else ""), 8)
        found, key_found = paper_step.read(paid.get, stages.get("paper") or stages.get("notes") or [], paper_source,
                                           key_source, language=settings.language, rules=settings.rules,
                                           folder=folder, say=say)
        done.append("the paper read")
        taken: list[dict] = []
        short_of: dict = {}                # {question: page} the file shows the reading is short of: read again
        if key_source is None and getattr(paper_source, "kind", "") == "pdf":
            # A typed file holds its own words and diagrams: what the reading left out is put back
            # from the file itself, with no AI and no second reading (answers/typed.py).
            from ..answers import typed as typed_step

            found, key_found, restored = typed_step.complete(found, key_found, paper_source)
            short_of = dict(restored.get("unread") or {})
            words = [w for w in (f"{_counted(len(restored['questions']), 'question')} the reading missed"
                                 if restored["questions"] else "",
                                 f"the answers of {_counted(len(restored['answers']), 'question')}"
                                 if restored["answers"] else "",
                                 _counted(len(restored["or_parts"]), "OR part") if restored["or_parts"] else "",
                                 f"lines of {_counted(len(restored['lines']), 'question')}" if restored["lines"] else "",
                                 f"the diagrams of {_counted(len(restored['figures']), 'question')}"
                                 if restored["figures"] else "") if w]
            if words:
                say("Taken from the file itself (no AI needed): " + ", ".join(words), 14)
                taken = [{"check": "Taken from the file itself", "result": "ok",
                          "detail": "The reading left these out, so they were taken from the file's own text and "
                                    "drawings, word for word: " + ", ".join(words) + "."}]
        from ..answers.paper import first_part_named, in_order

        # named as the file names it before the reading is checked against the file (row 63, 15 Dec 2026: the
        # check reported "2" merging 2.(i) and 2.(ii) after the copy already printed them apart)
        found, key_found, named_first = first_part_named(found, key_found)
        coverage_step, final_step = _quality_steps()
        before = (found, key_found)
        found, key_found, covered = coverage_step.ensure(
            paid.get, stages.get("paper") or stages.get("notes") or [], paper_source, key_source,
            found, key_found, language=settings.language, rules=settings.rules, folder=folder, say=say,
            also=short_of)
        if key_source is None and getattr(paper_source, "kind", "") == "pdf" and (found, key_found) != before:
            # What was read again gets the file's own diagrams and lines too (row 37, 15 Dec 2026: Q.18 came
            # back from its page without the figure the file frames in it). No AI.
            earlier = {n for n, a in ((key_found or {}).get("answers") or {}).items()
                       if isinstance(a, dict) and (a.get("figures") or a.get("or_figures"))}
            found, key_found, again = typed_step.complete(found, key_found, paper_source)
            new = [n for n in again["figures"] if n not in earlier]
            if new:
                taken.append({"check": "Taken from the file itself", "result": "ok",
                              "detail": "The diagrams of the questions read again were taken from the file's own "
                                        "drawings: Q." + ", Q.".join(new) + "."})
        # Every picture of a solved file is in its copy: one the reading does not point at is tied to the
        # solution it sits in, from the file itself (answers/pictures.py; no AI).
        from ..answers import pictures as pictures_step

        key_found, pictured = pictures_step.keep(found, key_found, sources)
        if pictured:
            say("Taken from the file itself (no AI needed): the pictures of "
                + _counted(len(pictured), "question"), 16)
            taken.append({"check": "Pictures of the file", "result": "ok",
                          "detail": "The reading did not point at these pictures of the file, so they were put in "
                                    "the solutions they sit in: Q." + ", Q.".join(pictured) + "."})
        found, key_found, renamed = first_part_named(found, key_found)
        renamed = named_first + [n for n in renamed if n not in named_first]
        if renamed:
            taken.append({"check": "Question numbers", "result": "ok",
                          "detail": "Read as the whole question beside its own parts, so named as the file names it: Q."
                                    + ", Q.".join(renamed) + "."})
        found, moved = in_order(found)
        if moved:
            taken.append({"check": "Order of the questions", "result": "ok",
                          "detail": "Read out of their place, so put back between the questions around them: Q."
                                    + ", Q.".join(moved) + "."})
        findings = taken + list(covered or []) + list(paper_step.check(found, key_found) or [])

        result.failure, result.message = "answers", FAILURE_WORDS["answers"]
        say(f"Writing the answers to {_counted(len(found.get('questions') or []), 'question')}, section by section"
            + (", following the key exactly" if key_found else ""), 20)
        copy = answer_step.write(paid.get, stages.get("notes") or [], found, key_found, sources, rules=settings.rules,
                                 diagrams=settings.diagrams, folder=folder, say=say)
        done.append("the answers written")

        result.failure, result.message = "check", FAILURE_WORDS["check"]
        say("Checking every answer against the paper" + (" and the key" if key_found else ""), 55)
        copy, tidied = checks_step.tidy(copy, found)
        if settings.diagrams == "draw":
            # the user, 16 Dec 2026: "if diagram is needed then use ai to generate the diagram"
            asked = figures_step.asked_drawings(copy, found)
            if asked:
                say("The file shows no diagram for " + _counted(len(asked), "question")
                    + " that asks for one: PW AI draws them", 57)
                findings.append({"check": "Diagrams the questions ask for", "result": "ok",
                                 "detail": "The file shows none, so PW AI draws them: Q." + ", Q.".join(asked) + "."})
        findings += _exact_checks(copy)
        findings += list(checks_step.local(found, key_found, copy) or [])

        say("Diagrams: taking them from your file, else " + ("PW AI draws them and checks the labels"
                                                             if settings.diagrams == "draw" else "a labelled box"), 60)
        figures_found, figures_problem = _figures(figures_step, paid, settings, copy, sources, folder, say)
        if settings.title:
            copy["title"] = settings.title

        result.failure, result.message = "docx", FAILURE_WORDS["docx"]
        say("Writing the Word file in the answer-copy format", 88)
        target = folder / model.file_name(found)
        stats = dict(writer.build(copy, figures_found, target, logo=settings.logo) or {})
        result.outputs.append({"path": str(target), "label": target.name, "kind": "docx"})
        # the copy Google prints (a stand-in writer without printers gives Google the Word file)
        printed = (lambda path: writer.build(copy, figures_found, path, logo=settings.logo, printer="google")) \
            if hasattr(writer, "PRINTERS") else None
        pdf_check = _pdf(pdf_maker, target, result, say, printed) if pdf_maker is not None else None
        if pdf_check and pdf_check.get("result") == "ok":
            def reprint(corrected: dict):
                """The corrected copy: its Word file and its PDF made again (no AI cost)."""
                writer.build(corrected, figures_found, target, logo=settings.logo)
                again = (lambda path: writer.build(corrected, figures_found, path, logo=settings.logo,
                                                   printer="google")) if hasattr(writer, "PRINTERS") else None
                outputs = list(result.outputs)
                made = _pdf(pdf_maker, target, result, say, again)
                result.outputs = outputs
                return target.with_suffix(".pdf") if made.get("result") == "ok" else None

            outcome = final_step.run(paid.get, stages.get("qc") or stages.get("notes") or [], copy,
                                     target.with_suffix(".pdf"), reprint, folder=folder, say=say)
            findings += final_step.findings(outcome)

        say("Writing the quality report", 99)
        result.report = _report(settings, found, key_found, key_source is not None, copy, findings, tidied,
                                figures_found, figures_problem, stats, target, paid, pdf_check)
        result.questions = result.report["counts"]["questions"]
        result.marks = result.report["counts"]["marks"]
        result.figures = dict(result.report["counts"]["figures"])
        result.state, result.failure, result.message = "complete", "", ""
        result.cost_inr, result.calls, _ = paid.cost()
        return result
    except Exception as failure:                                     # noqa: BLE001 - plain words for every failure
        return _failed(result, failure, paid, done)
