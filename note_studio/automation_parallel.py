"""Sheet runs make several rows' notes at the same time, around the unchanged engine copy.

The copied sheets_bridge Runner goes through the selected rows one by one, and its loop is
left exactly as it is. What changes is that while it makes one row, the next rows are already
being made in worker threads (up to ``rows_at_once()`` in all: the Smart Queue's "New notes
made at the same time", 3 unless changed). The loop still takes each row's result in sheet
order, so claims, sheet writes, progress, the cost cap and the budget stop work as before.

- Google Sheets and Drive calls go one at a time (one lock): the Google client must not be
  shared by threads. Only the slow part, PW AI making the notes, overlaps.
- Each row runs in a copy of the run's context, so each row's PW task, cost and call log stay
  its own (sheets_bridge.pw_transport and notesbot keep them in context variables).
- Catalog tabs (exam / batch / subject / chapter rows filed in a Drive tree): the rows take
  turns for everything except PW AI making the notes. Their planning, folders and file names
  go in sheet order, so the files get the names a one-by-one run gives them. A PDF listed on
  several rows is still made once: a row whose PDF another row is making right now waits for
  it, then copies those notes (or skips a failure) exactly as it would have one by one.
- Dry runs stay one by one (they make nothing).
- Stop: rows not started yet stay ready for the next run. Rows already being made finish and
  are written to the sheet as usual, and the run's summary counts them as they ended.
"""
from __future__ import annotations

import contextvars
import threading
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import wait as wait_for_all

_LOCK = threading.Lock()
_INSTALLED = False
# The catalog row this thread is making: (its run's _Turns, its turn state).
_TURN: contextvars.ContextVar = contextvars.ContextVar("notecraft_catalog_turn", default=None)


def rows_at_once() -> int:
    """How many rows a sheet run makes at the same time (the Notes lane's number, 1-5)."""
    try:
        from . import job_queue

        return job_queue.at_once("notes")
    except Exception:                         # noqa: BLE001 - no setting readable: the original, one by one
        return 1


class _OneAtATime:
    """A Sheets or Drive client whose calls take turns (the Google client is not thread-safe)."""

    def __init__(self, target, lock):
        object.__setattr__(self, "_target", target)
        object.__setattr__(self, "_lock", lock)

    def __getattr__(self, name):
        value = getattr(self._target, name)
        if not callable(value):
            return value

        def in_turn(*args, **kwargs):
            with self._lock:
                return value(*args, **kwargs)

        return in_turn

    def __setattr__(self, name, value):
        setattr(self._target, name, value)


class _Turns:
    """Catalog rows take turns for everything but PW AI. A row's first turn (planning, the
    file name, the claim, the download) comes in sheet order; later turns (filing the notes)
    come as each row's notes are ready."""

    def __init__(self):
        self._cond = threading.Condition()
        self._busy = False
        self._next = 0
        self._tickets = 0

    def ticket(self) -> int:
        """The next row's place in line (handed out in sheet order, by the run's loop)."""
        number = self._tickets
        self._tickets += 1
        return number

    def first(self, ticket: int, state: dict) -> None:
        with self._cond:
            self._cond.wait_for(lambda: not self._busy and self._next == ticket)
            self._busy = True
        state["holding"] = True

    def leave(self, state: dict) -> None:
        with self._cond:
            self._busy = False
            if state["first"]:
                self._next += 1
                state["first"] = False
            state["holding"] = False
            self._cond.notify_all()

    def again(self, state: dict) -> None:
        with self._cond:
            self._cond.wait_for(lambda: not self._busy)
            self._busy = True
        state["holding"] = True


class _Ahead:
    """One run's rows being made ahead of the loop."""

    def __init__(self, width: int, process, *, catalog: bool):
        self.width = width
        self.process = process                # the engine's own Runner._process
        self.pool = ThreadPoolExecutor(max_workers=width, thread_name_prefix="sheet-row")
        self.futures: dict = {}
        self.google = threading.RLock()
        self.catalog = catalog
        self.turns = _Turns()
        self.making: dict = {}                # catalog: render key -> (Event, row number) being made now
        self.positions: dict = {}             # row number -> its place in the run, for the log

    def finish(self) -> None:
        """Rows not started are dropped; rows being made are waited for."""
        for future in self.futures.values():
            future.cancel()
        self.pool.shutdown(wait=True)


def _cap_reached(runner) -> bool:
    cap = runner.options.max_cost_inr
    return cap is not None and runner.options.cost_spent_before + runner.summary.total_cost_inr > cap


def _catalog_row(runner, ahead: _Ahead, ticket: int, row):
    """One catalog row, made in a worker thread, taking its turns."""
    state = {"first": True, "holding": False}
    _TURN.set((ahead.turns, state))
    ahead.turns.first(ticket, state)
    try:
        return ahead.process(runner, row)
    finally:
        if state["holding"]:
            ahead.turns.leave(state)


def _ai_without_turn(generate):
    """The run's generate_fn, giving the turn away while PW AI makes the notes."""

    def generate_in_parallel(*args, **kwargs):
        held = _TURN.get()
        if held is None or not held[1]["holding"]:
            return generate(*args, **kwargs)
        turns, state = held
        turns.leave(state)
        try:
            return generate(*args, **kwargs)
        finally:
            turns.again(state)

    return generate_in_parallel


def _once_per_pdf(flow, ahead: _Ahead):
    """The catalog flow's _generate, so a PDF listed on several rows is still made once."""
    from sheets_bridge.catalog_flow import path_key

    original = flow._generate

    def generate(row, plan, name, target, *, regenerate=False, replace=None):
        key = plan.render_key
        held = _TURN.get()
        if held is not None and not regenerate:
            turns, state = held
            while key in ahead.making:
                event, maker = ahead.making[key]
                flow.runner._log(row, f"row {maker} is making notes from the same lecture PDF right now; "
                                      "waiting for it (no second AI cost)")
                turns.leave(state)
                event.wait()
                turns.again(state)
                if key in flow.produced or key in flow.failed:
                    return flow.process(row)      # now a copy of those notes, or the same failure
        # The file name is this row's while its notes are made (a one-by-one run would have filed them).
        spot = (path_key(plan.path), name)
        reserved = spot not in flow.taken
        flow.taken.setdefault(spot, plan.source_key)
        mine = key not in ahead.making
        if mine:
            ahead.making[key] = (threading.Event(), row.number)
        outcome = None
        try:
            outcome = original(row, plan, name, target, regenerate=regenerate, replace=replace)
            return outcome
        finally:
            if reserved and (outcome is None or not outcome.link) and flow.taken.get(spot) == plan.source_key:
                flow.taken.pop(spot, None)
            if mine:
                event, _maker = ahead.making.pop(key)
                event.set()

    return generate


def install() -> None:
    """Wrap Runner.select_rows, _process, _log and run once, after the engine is on the import path."""
    global _INSTALLED
    with _LOCK:
        if _INSTALLED:
            return
        from sheets_bridge.runner import OUTCOME_STOPPED, Runner

        original_select = Runner.select_rows
        original_process = Runner._process
        original_log = Runner._log
        original_run = Runner.run

        def select_rows(self, grid):
            selected = original_select(self, grid)
            self._notecraft_selected = list(selected)
            return selected

        def start(self, width):
            catalog = self._catalog is not None
            ahead = self._notecraft_ahead = _Ahead(width, original_process, catalog=catalog)
            ahead.positions = {row.number: index + 1 for index, row in enumerate(self._notecraft_selected)}
            self.sheet = _OneAtATime(self.sheet, ahead.google)
            self.drive = _OneAtATime(self.drive, ahead.google)
            if catalog:
                self.generate_fn = _ai_without_turn(self.generate_fn)
                self._catalog._generate = _once_per_pdf(self._catalog, ahead)
            return ahead

        def process(self, row):
            selected = getattr(self, "_notecraft_selected", None)
            ahead = self.__dict__.get("_notecraft_ahead")
            if ahead is None:
                width = rows_at_once()
                if width <= 1 or not selected or self.options.dry_run:
                    return original_process(self, row)
                ahead = start(self, width)
            numbers = [each.number for each in selected]
            if row.number not in numbers:
                wait_for_all(list(ahead.futures.values()))
                return original_process(self, row)
            begin = numbers.index(row.number)
            for upcoming in selected[begin:begin + ahead.width]:
                if upcoming.number in ahead.futures:
                    continue
                if upcoming.number != row.number and (self.stop_check() or _cap_reached(self)):
                    break
                if ahead.catalog:
                    job = (_catalog_row, self, ahead, ahead.turns.ticket(), upcoming)
                else:
                    job = (original_process, self, upcoming)
                ahead.futures[upcoming.number] = ahead.pool.submit(contextvars.copy_context().run, *job)
            return ahead.futures[row.number].result()

        def log(self, row, message):
            ahead = self.__dict__.get("_notecraft_ahead")
            if row is None or ahead is None or row.number not in ahead.positions or not self._total:
                return original_log(self, row, message)
            # A row made ahead says its own place, not the place the loop has reached.
            self.out(f"[{ahead.positions[row.number]}/{self._total} row {row.number}] {message}")

        def run(self):
            try:
                summary = original_run(self)
            finally:
                ahead = self.__dict__.get("_notecraft_ahead")
                if ahead is not None:
                    ahead.finish()
            if ahead is None:
                return summary
            late = []
            for index, outcome in enumerate(summary.outcomes):
                future = ahead.futures.get(outcome.row)
                if outcome.outcome != OUTCOME_STOPPED or future is None or future.cancelled():
                    continue
                try:
                    finished = future.result()
                except Exception:              # noqa: BLE001 - the row's own failure was written by the engine
                    continue
                summary.outcomes[index] = finished
                summary.total_cost_inr += finished.cost_inr
                self._report(finished)
                late.append(f"row {finished.row}: {finished.outcome}")
            if late:
                self._log(None, "rows already being made when the run stopped, now finished: " + ", ".join(late))
                self._log(None, f"total cost: INR {summary.total_cost_inr:.2f}")
            return summary

        Runner.select_rows = select_rows
        Runner._process = process
        Runner._log = log
        Runner.run = run
        _INSTALLED = True
