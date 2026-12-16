"""A saved Google sign-in is kept: NoteCraft waits for one still being restored, and tries a
failed restore again (30 Nov 2026: the app "asks again and again for sign in"). The stand-in
below behaves as the copied sheets_bridge AutomationAuth does: it restores once per process and
counts as restored from the moment it starts."""
from __future__ import annotations

import threading
import time
from types import SimpleNamespace

import pytest

from note_studio import signin


class Account(SimpleNamespace):
    pass


def account(email="teacher@pw.live", token="tok"):
    return Account(email=email, creds=None, access=SimpleNamespace(token_provider=lambda: token, model=""))


class RestoringAuth:
    """AutomationAuth's restore: once, ``_restored`` set before the slow work, failures swallowed."""

    def __init__(self, folder, outcomes, seconds=0.3):
        self._lock = threading.Lock()
        self._account, self._state, self._error, self._restored = None, "idle", "", False
        self.signed_out = False
        self._dir = folder
        self.settings = SimpleNamespace(token_path=str(folder / "token.json"), client_secret_path="x")
        self.outcomes, self.seconds, self.tries = list(outcomes), seconds, 0

    def status(self, owner=""):
        self._restore_once()
        return {}

    def account(self, owner=""):
        self._restore_once()
        with self._lock:
            return self._account

    def _restore_once(self):
        with self._lock:
            if self._restored or self._account is not None or self._state == "pending" or self.signed_out:
                return
            self._restored = True
        self.tries += 1
        time.sleep(self.seconds)                         # the token check and the PW allowlist, over the network
        outcome = self.outcomes.pop(0) if self.outcomes else "fail"
        with self._lock:
            self._account = account() if outcome == "ok" else None

    def sign_out(self, owner=""):
        with self._lock:
            self._account, self.signed_out = None, True


@pytest.fixture
def saved(tmp_path, monkeypatch):
    """A folder holding a saved token, chosen in Settings; restores tracked afresh."""
    (tmp_path / "tokens").mkdir()
    (tmp_path / "tokens" / "abc.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(signin.old_app, "choice", lambda: "no")
    monkeypatch.setattr(signin.old_app, "state_dir", lambda decision=None: tmp_path)
    monkeypatch.setattr(signin, "_restore", {"thread": None, "at": 0.0})
    monkeypatch.setattr(signin, "RETRY_GAP", 0.1)
    monkeypatch.setattr(signin, "RENEW_PAUSE", 0.0)
    monkeypatch.delenv("NOTE_STUDIO_OFFLINE", raising=False)

    def use(auth):
        monkeypatch.setattr(signin, "_state", {"auth": auth, "folder": tmp_path})
        return auth
    return use


def test_a_run_started_while_the_sign_in_is_restored_waits_for_it(saved, tmp_path):
    auth = saved(RestoringAuth(tmp_path, ["ok"], seconds=0.5))
    signin.warm()                                         # NoteCraft has just opened
    time.sleep(0.05)
    assert signin.snapshot()["state"] == "checking"       # not "Sign in" while it is being restored
    provider = signin.proxy_token_provider()              # before: "Sign in with Google in Settings"
    assert provider() == "tok" and auth.tries == 1
    assert signin.snapshot()["state"] == "ready"


def test_a_restore_that_failed_is_tried_again(saved, tmp_path):
    auth = saved(RestoringAuth(tmp_path, ["fail", "fail", "ok"], seconds=0.05))
    signin.warm()                                         # e.g. the Wi-Fi was not back yet
    found = signin.ready_account(wait=5)
    assert found is not None and found.email == "teacher@pw.live" and auth.tries == 3


def test_the_settings_page_heals_by_itself_when_the_network_is_back(saved, tmp_path):
    auth = saved(RestoringAuth(tmp_path, ["fail", "ok"], seconds=0.05))
    signin.warm()
    time.sleep(0.3)
    assert signin.snapshot()["state"] == "checking"       # it tries again instead of asking to sign in
    deadline = time.time() + 5
    while time.time() < deadline and signin.snapshot()["state"] != "ready":
        time.sleep(0.05)
    assert signin.snapshot()["state"] == "ready" and auth.tries == 2


def test_a_sign_out_is_never_undone(saved, tmp_path):
    auth = saved(RestoringAuth(tmp_path, ["ok"], seconds=0.05))
    assert signin.ready_account(wait=2) is not None
    signin.sign_out()
    started = time.time()
    assert signin.ready_account(wait=2) is None and time.time() - started < 0.5
    assert signin.snapshot()["state"] == "signed_out" and auth.tries == 1
    with pytest.raises(signin.SignInNeeded, match="Sign in with Google"):
        signin.proxy_token_provider()


def test_without_a_saved_token_it_asks_at_once(saved, tmp_path):
    (tmp_path / "tokens" / "abc.json").unlink()
    auth = saved(RestoringAuth(tmp_path, [], seconds=0.05))
    from note_studio import engine_catalog

    engine_catalog.put_shortnotes_on_path()                  # ensure_proxy imports the engine's transport
    started = time.time()
    with pytest.raises(signin.SignInNeeded, match="Sign in with Google"):
        signin.ensure_proxy()
    assert time.time() - started < 1 and auth.tries == 1
    time.sleep(0.2)
    assert signin.snapshot()["state"] == "signed_out"


def test_a_network_problem_renewing_the_token_is_not_called_expired(saved, tmp_path, monkeypatch):
    auth = saved(RestoringAuth(tmp_path, ["ok"], seconds=0.01))
    assert signin.ready_account(wait=2) is not None
    calls = []

    def flaky():
        calls.append(1)
        if len(calls) < 3:
            raise ConnectionError("network is unreachable")
        return "fresh"

    auth._account.access.token_provider = flaky
    assert signin.google_token() == "fresh" and len(calls) == 3          # asked again, then fine

    auth._account.access.token_provider = lambda: (_ for _ in ()).throw(ConnectionError("down"))
    with pytest.raises(signin.SignInNeeded, match="could not reach Google"):
        signin.google_token()

    from google.auth.exceptions import RefreshError

    def revoked():
        raise RefreshError("invalid_grant")

    auth._account.access.token_provider = revoked
    with pytest.raises(signin.SignInNeeded, match="has expired"):
        signin.google_token()
