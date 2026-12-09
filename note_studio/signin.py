"""Google sign-in for the PW proxy, through the copied sheets_bridge.auth_session.

The same account the old app uses: its token lives in the folder chosen in
Settings (the old app's, or NoteCraft's own). Restoring a saved sign-in checks
the PW allowlist over the network, so it runs in the background at start-up and
pages only read the result (`snapshot`). Sign in opens the browser once.

The copied AutomationAuth restores only once per process, and counts as restored
from the moment it starts. So NoteCraft (30 Nov 2026: "asks again and again for
sign in") waits for a restore still under way before a run, and tries a failed
one again while a saved token is there (a start before the Wi-Fi is back, a
network hiccup during the allowlist check). An explicit sign-out is never undone.
"""
from __future__ import annotations

import os
from pathlib import Path
import threading
import time

from . import old_app, paths

_lock = threading.Lock()
_state: dict = {"auth": None, "folder": None}
_restore: dict = {"thread": None, "at": 0.0}      # NoteCraft's own restore thread and when it last started
RESTORE_WAIT = 30.0      # seconds a run waits for a saved sign-in that is being restored
RETRY_GAP = 10.0         # seconds between tries of a restore that found no account


class SignInNeeded(RuntimeError):
    """Plain words for the run page: what to do before notes can be made."""


def _offline() -> bool:
    return os.environ.get("NOTE_STUDIO_OFFLINE") == "1"


def auth():
    """The process-wide AutomationAuth for the chosen folder; None while undecided."""
    folder = old_app.state_dir()
    if folder is None:
        return None
    with _lock:
        if _state["auth"] is None or _state["folder"] != folder:
            from sheets_bridge.auth_session import AutomationAuth
            from sheets_bridge.settings import Settings

            _state.update(auth=AutomationAuth(Settings.from_env(), state_dir=folder), folder=folder)
        return _state["auth"]


def reset() -> None:
    """The folder changed (Settings choice): forget the old account, restore anew."""
    with _lock:
        _state.update(auth=None, folder=None)
    warm()


def warm() -> None:
    """Restore a saved sign-in in the background; never on a page render."""
    if _offline():
        return
    current = auth()
    if current is not None:
        _start_restore(current)


def _restoring() -> bool:
    thread = _restore.get("thread")
    return thread is not None and thread.is_alive()


def _saved_token(current) -> bool:
    """A token file is there to restore from (none: the person has never signed in here)."""
    folder = getattr(current, "_dir", None)
    if folder is None:
        return False
    try:
        if any((Path(folder) / "tokens").glob("*.json")):
            return True
        token = getattr(getattr(current, "settings", None), "token_path", "")
        return bool(token) and Path(token).is_file()
    except OSError:
        return False


def _start_restore(current, again: bool = False) -> bool:
    """Restore in a background thread NoteCraft tracks. With ``again``, a restore that found no
    account is tried anew; never after a sign-out, during a sign-in, or once signed in."""
    with _lock:
        if _restoring():
            return True
        if again:
            with current._lock:
                if current._account is not None or current.signed_out or current._state == "pending":
                    return False
                current._restored = False
        thread = threading.Thread(target=current.status, name="signin-restore", daemon=True)
        _restore.update(thread=thread, at=time.time())
        thread.start()
        return True


def _may_try_again(current) -> bool:
    with current._lock:
        account, pending = current._account, current._state == "pending"
    return (account is None and not pending and not current.signed_out and not _offline()
            and _saved_token(current))


def ready_account(wait: float | None = None):
    """The signed-in account for work about to start (see _ready_account), or None."""
    current = auth()
    return _ready_account(current, wait) if current is not None else None


def _ready_account(current, wait: float | None = None):
    """The signed-in account. While a saved sign-in is being restored, waits for it (up to
    RESTORE_WAIT s); a restore that found nothing is tried again every RETRY_GAP s meanwhile."""
    deadline = time.time() + (RESTORE_WAIT if wait is None else wait)
    while True:
        if not _restoring():
            account = current.account()
            if account is not None or not _may_try_again(current) or time.time() >= deadline:
                return account
            if time.time() - _restore["at"] >= RETRY_GAP:
                _start_restore(current, again=True)
        elif time.time() >= deadline:
            return current.account()
        time.sleep(0.2)


def registration_ready() -> bool:
    # The registration sign-in will use: an explicit environment path, the one
    # added on this computer, or the one an installed NoteCraft carries. The old
    # Short Notes app's own registration is no longer one of them (old_app.environment).
    current = _state["auth"]
    settings = getattr(current, "settings", None)
    if settings is not None:
        candidate = Path(settings.client_secret_path)
        if not candidate.is_absolute():
            candidate = Path(current._dir) / candidate
        if candidate.is_file():
            return True
    configured = os.environ.get("SHEETS_BRIDGE_CLIENT_SECRET", "")
    return bool((configured and Path(configured).expanduser().is_file()) or
                paths.signin_registration().is_file())


def use_registration(path: Path) -> None:
    """A registration just added in Settings: sign-in uses it now, no restart.
    Like old_app.environment, an added registration wins over the ones this app
    finds by itself; a different file set outside the app is left alone."""
    current = os.environ.get("SHEETS_BRIDGE_CLIENT_SECRET", "")
    found_by_app = {str(p) for p in (paths.home() / "google-client.json",
                                     paths.shortnotes_original() / "client_secret.json",
                                     paths.PROJECT_ROOT / "deployment" / "client_secret.json")}
    if not current or current in found_by_app or not Path(current).expanduser().is_file():
        os.environ["SHEETS_BRIDGE_CLIENT_SECRET"] = str(path)
    reset()


def snapshot() -> dict:
    return _snapshot() | {"configured": registration_ready()}


def _snapshot() -> dict:
    """{'state': undecided|checking|pending|ready|signed_out|error, 'email', 'error'}."""
    if not old_app.choice():
        return {"state": "undecided", "email": "", "error": ""}
    current = _state["auth"]
    if current is None:
        return {"state": "checking", "email": "", "error": ""}
    with current._lock:
        account, state, error, restored = current._account, current._state, current._error, current._restored
    if account is not None:
        return {"state": "ready", "email": account.email, "error": ""}
    if state == "pending":
        return {"state": "pending", "email": "", "error": ""}
    if state == "error":
        return {"state": "error", "email": "", "error": error}
    if (not restored and not current.signed_out) or _restoring():
        return {"state": "checking", "email": "", "error": ""}
    if _may_try_again(current) and time.time() - _restore["at"] >= RETRY_GAP:
        _start_restore(current, again=True)            # e.g. the Wi-Fi is back: no new sign-in needed
        return {"state": "checking", "email": "", "error": ""}
    return {"state": "signed_out", "email": "", "error": ""}


def start() -> None:
    current = auth()
    if current is None:
        raise SignInNeeded("Choose first whether NoteCraft uses the old app's sign-in.")
    current.start_sign_in()


def start_popup() -> str:
    current = auth()
    if current is None:
        raise SignInNeeded("Choose a separate sign-in in Settings first.")
    ready = threading.Event()
    result = {}
    def on_url(url):
        result["url"] = url
        ready.set()
    current.start_sign_in(open_browser=False, on_url=on_url)
    if not ready.wait(5):
        raise SignInNeeded("Google sign-in could not start. Check registration and close any earlier sign-in.")
    return result["url"]


def sign_out() -> None:
    current = auth()
    if current is not None:
        current.sign_out()


def google_token() -> str:
    """A fresh Google token for an engine that runs in its own process. It goes
    into that process's environment only, never into a file."""
    current = auth()
    if current is None:
        raise SignInNeeded("Choose in Settings whether NoteCraft uses the old app's sign-in, then sign in.")
    account = _ready_account(current)
    if account is None:
        raise SignInNeeded("Sign in with Google in Settings, then press Try again.")
    for attempt in range(3):
        try:
            _renew_if_short(getattr(account, "creds", None))
            token = account.access.token_provider()
            break
        except Exception as exc:
            if _refused(exc):
                raise SignInNeeded("The Google sign-in has expired. Sign in again in Settings, "
                                   "then press Try again.") from exc
            if attempt == 2:                   # Google could not be reached: the sign-in itself is fine
                raise SignInNeeded("NoteCraft could not reach Google to renew the sign-in. Check the internet "
                                   "connection, then press Try again.") from exc
            time.sleep(RENEW_PAUSE * (attempt + 1))
    if not token:
        raise SignInNeeded("Sign in with Google in Settings, then press Try again.")
    return token


RENEW_PAUSE = 2.0        # seconds before asking Google again to renew (times the attempt); tests set 0


def _refused(exc: BaseException) -> bool:
    """Google said no to the saved sign-in itself (revoked or expired), not a network problem."""
    try:
        from google.auth.exceptions import RefreshError
    except ImportError:                  # pragma: no cover - google-auth is always there
        return False
    return isinstance(exc, RefreshError)


#: The engine reads a Drive class recording with this token in its first minutes,
#: and a two-hour recording can take a while to stream: a token with less life
#: than this is renewed before it is handed over.
_MIN_TOKEN_LIFE = 50 * 60


def _renew_if_short(creds) -> None:
    """google-auth only renews a token in its last few minutes; renew sooner."""
    expiry = getattr(creds, "expiry", None)
    if creds is None or expiry is None:
        return
    from datetime import datetime, timezone

    from google.auth.transport.requests import Request

    if expiry.tzinfo is None:
        expiry = expiry.replace(tzinfo=timezone.utc)
    left = (expiry - datetime.now(timezone.utc)).total_seconds()
    if left < _MIN_TOKEN_LIFE:
        creds.refresh(Request())


def proxy_token_provider():
    """The signed-in account's PW proxy token provider, for an engine in this
    process that calls the proxy itself (the typeset notes)."""
    current = auth()
    if current is None:
        raise SignInNeeded("Choose in Settings whether NoteCraft uses the old app's sign-in, then sign in.")
    account = _ready_account(current)
    if account is None:
        raise SignInNeeded("Sign in with Google in Settings, then press Try again.")
    return account.access.token_provider


def ensure_proxy(model: str = "", fallbacks=()) -> None:
    """Right before a paid run: route this run's model calls through the PW
    proxy as the signed-in account (the old app's _ensure_proxy), with this
    run's own model and fallbacks."""
    from sheets_bridge import pw_transport

    current = auth()
    if current is None:
        raise SignInNeeded("Choose in Settings whether NoteCraft uses the old app's sign-in, then sign in.")
    account = _ready_account(current)
    if account is None:
        raise SignInNeeded("Sign in with Google in Settings, then press Try again.")
    account.access.model = pw_transport.install(account.access.token_provider, model=model,
                                                fallbacks=tuple(fallbacks))
