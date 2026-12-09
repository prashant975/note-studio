"""Contract tests: repo-root pw_access.py vs the pristine pw-app-kit template.

Since 19 November 2026 the root client IS the shipped pw-app-kit 2026-11-18,
with only APP_NAME set (the owner's decision). The earlier root client's own
divergences (a lock around minting, a call-time proxy URL, an 'expired' status,
PWAccessError.status_code, a force-aware token refresh, per-call timeout=) are
gone. These tests pin what this app relies on in the new kit, and the app's own
adaptations (ai_client.kit_call for its timeouts, passes kept per Google token),
so the next `pw-app-kit.zip` sync is a safe diff rather than a gamble.

Since 7 December 2026 the root client is pw-app-kit 2026-12-04 (kit file
2026-11-27.1). It keeps the same passes and gate, but every request goes
through one pooled session (_http_post), so the tests fake that step: a fake
requests.post would no longer catch the call, and the test would reach the proxy.

Runs standalone (python tests/test_pw_kit_contract.py) or under pytest. Offline:
nothing here touches the network.
"""
from __future__ import annotations

import ast
import inspect
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pw_access
from src import pw_auth

KIT_TEMPLATE = ROOT / "pw-app-kit" / "pw_access.py"

# Every public helper the kit doc promises an app can call.
KIT_PUBLIC_API = [
    "check_allowed",
    "check_allowed_status",
    "log_usage",
    "new_task_id",
    "UsageSession",
    "gemini_generate",
    "claude_generate",
    "gemini_tts",
    "gemini_image",
    "mathpix_ocr",
    "sarvam_tts",
    "elevenlabs_tts",
]

# The helpers this app actually routes provider traffic through. Each must
# accept task_id= so one run's rows can be grouped in `Raw Usage Ledger Export`.
APP_PROVIDER_HELPERS = ["gemini_generate", "mathpix_ocr", "gemini_image"]


class _FakeResponse:
    """Minimal stand-in for a requests.Response (offline; nothing hits the net)."""

    def __init__(self, status_code, payload=None, text=""):
        self.status_code = status_code
        self._payload = payload or {}
        self.text = text or json.dumps(self._payload)

    def json(self):
        return self._payload


def _template_public_names() -> set[str]:
    """Public top-level functions/classes defined in the kit template."""
    tree = ast.parse(KIT_TEMPLATE.read_text(encoding="utf-8"))
    names = set()
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            if not node.name.startswith("_"):
                names.add(node.name)
    return names


def test_root_client_is_a_superset_of_the_kit_template():
    """No kit capability may be lost in the merge."""
    assert KIT_TEMPLATE.exists(), f"kit template missing at {KIT_TEMPLATE}"
    missing = sorted(n for n in _template_public_names() if not hasattr(pw_access, n))
    assert not missing, f"root pw_access.py is missing kit functions: {missing}"
    print(f"PASS: root client exposes every public name in the kit template")


def test_documented_kit_api_is_present():
    missing = [name for name in KIT_PUBLIC_API if not hasattr(pw_access, name)]
    assert not missing, f"missing documented kit API: {missing}"
    print(f"PASS: all {len(KIT_PUBLIC_API)} documented kit helpers exist")


def test_every_app_call_site_matches_the_real_signature():
    """A kit sync must not drop a PARAMETER the app passes.

    Name-level checks above can't catch this: `gemini_generate` existed after
    one sync but had lost its `timeout=`, so every health probe and every note
    generation raised TypeError and the UI reported "No Gemini model is
    available". This walks each pw_access.* call in the app and binds its
    kwargs against the live signature, so the next sync fails HERE instead of
    at runtime.
    """
    import glob

    files = ["app.py", "run_cli.py"] + sorted(glob.glob(str(ROOT / "src" / "*.py")))
    problems: list[str] = []
    checked = 0
    for rel in files:
        path = ROOT / rel
        if not path.exists():
            continue
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if not (isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Attribute)
                    and isinstance(node.func.value, ast.Name)
                    and node.func.value.id == "pw_access"):
                continue
            attr = node.func.attr
            fn = getattr(pw_access, attr, None)
            if fn is None:
                problems.append(f"{path.name}:{node.lineno} pw_access.{attr} does not exist")
                continue
            if not callable(fn):
                continue
            try:
                params = inspect.signature(fn).parameters
            except (TypeError, ValueError):
                continue
            unknown = {k.arg for k in node.keywords if k.arg} - set(params)
            if unknown:
                problems.append(
                    f"{path.name}:{node.lineno} pw_access.{attr} does not accept {sorted(unknown)}")
            checked += 1

    assert not problems, "pw_access call sites broken by a kit sync:\n  " + "\n  ".join(problems)
    print(f"PASS: all {checked} pw_access call sites match the live signatures")


def _clear_passes():
    with pw_access._sessions_lock:
        pw_access._sessions.clear()


def test_the_apps_timeout_still_reaches_http():
    """The 2026-11-18 kit's gemini_generate takes no timeout= (an earlier sync that
    dropped it made every call raise TypeError). ai_client.kit_call must still
    carry the app's own limit to the HTTP request, and leave the kit's default
    when the app sets none."""
    from src.ai_client import kit_call

    seen = []
    original = pw_access._post

    def fake_post(path, google_token, payload, timeout):
        seen.append((path, timeout))
        return _FakeResponse(200, {"candidates": []})

    pw_access._post = fake_post
    try:
        kit_call(pw_access.gemini_generate, "tok", model="gemini-3.5-flash", request={}, timeout=5)
        kit_call(pw_access.gemini_generate, "tok", model="gemini-3.5-flash", request={})
    finally:
        pw_access._post = original
    assert seen == [("/api/gemini/generate", 5), ("/api/gemini/generate", pw_access._AI_TIMEOUT)], seen
    print("PASS: the app's timeout reaches HTTP through kit_call")


def test_the_timeout_wrapper_passes_the_kits_other_arguments_on():
    """The 2026-12-04 kit also calls _post(..., retry_network=...) (Mathpix, big
    uploads). Once kit_call has wrapped _post, such a call must reach the kit
    with that argument, inside kit_call and after it, not raise TypeError."""
    from src.ai_client import kit_call

    seen = []
    original = pw_access._post

    def fake_post(path, google_token, payload, timeout, retry_network=False):
        seen.append((path, timeout, retry_network))
        return _FakeResponse(200, {"ok": True, "result": {"text": ""}})

    pw_access._post = fake_post
    try:
        kit_call(pw_access.mathpix_ocr, "tok", request={"src": "https://example.invalid/p.png"}, timeout=7)
        pw_access.mathpix_ocr("tok", request={"src": "https://example.invalid/p.png"})
        pw_access._post("/api/gemini/upload-url", "tok", {"app": "x"}, pw_access._TIMEOUT, retry_network=True)
    finally:
        pw_access._post = original
    retry = pw_access.MATHPIX_NETWORK_RETRY
    assert seen == [("/api/mathpix/ocr", 7, retry), ("/api/mathpix/ocr", pw_access._AI_TIMEOUT, retry),
                    ("/api/gemini/upload-url", pw_access._TIMEOUT, True)], seen
    print("PASS: the timeout wrapper passes the kit's other _post arguments on")


def test_app_name_is_this_app_not_the_template_placeholder():
    assert pw_access.APP_NAME == "Handwritten Notes Automation", pw_access.APP_NAME
    template = KIT_TEMPLATE.read_text(encoding="utf-8")
    assert 'APP_NAME = "SET-YOUR-APP-NAME"' in template, (
        "template placeholder changed — re-check the sync note")
    print("PASS: APP_NAME is set to this app, not the template placeholder")


# ---------------------------------------------------------------------------
# The kit's newest hard requirement: a TOKEN PROVIDER, not a cached string.
# ---------------------------------------------------------------------------
def test_kit_style_zero_arg_provider_is_accepted():
    """The kit documents a ZERO-ARG provider:  def google_token(): return ...
    The root client must accept exactly that, or every other PW app's provider
    would break when this client is reused."""
    calls = {"n": 0}

    def kit_provider():
        calls["n"] += 1
        return "kit-token"

    assert pw_access._resolve_token(kit_provider) == "kit-token"
    # The provider is asked again on every call, so it can hand out a renewed token.
    assert pw_access._resolve_token(kit_provider) == "kit-token"
    assert calls["n"] == 2
    print("PASS: a kit-style zero-arg token provider works and is asked on every call")


def test_a_401_mints_a_fresh_pass_and_retries_exactly_once():
    """The 2026-11-18 kit has no force-aware provider refresh: on a 401 it mints a
    fresh session pass from the provider's current Google token and retries once."""
    _clear_passes()
    passes = iter(["pass-1", "pass-2"])
    used = []
    original = pw_access._http_post

    def fake_post(url, headers=None, json=None, timeout=None, **kw):
        if url.endswith("/api/session"):
            return _FakeResponse(200, {"session_token": next(passes), "expires_at_ms": 4102444800000})
        token = headers["Authorization"].split(" ", 1)[1]
        used.append(token)
        return _FakeResponse(401, {}) if token == "pass-1" else _FakeResponse(200, {"allowed": True})

    pw_access._http_post = fake_post
    try:
        assert pw_access.check_allowed_status(lambda: "google-token") == "allowed"
    finally:
        pw_access._http_post = original
        _clear_passes()
    assert used == ["pass-1", "pass-2"], used
    print("PASS: a 401 mints one fresh pass and retries exactly once")


def test_plain_string_token_still_works():
    """Backwards compatibility: the kit still allows a raw string."""
    assert pw_access._resolve_token("raw-token") == "raw-token"
    assert pw_access._resolve_token("") == ""
    print("PASS: plain string tokens still work (kit backwards compatibility)")


def test_pw_auth_provider_satisfies_the_kit_zero_arg_contract():
    """This app's real provider must be callable with NO arguments, because the
    kit template calls `google_token()` that way."""
    provider = pw_auth.token_provider_for("nobody@pw.live")
    assert callable(provider)
    signature = inspect.signature(provider)
    for name, param in signature.parameters.items():
        assert param.default is not inspect.Parameter.empty, (
            f"parameter {name!r} has no default — provider is not zero-arg callable")
    provider()  # must not raise
    print("PASS: pw_auth's provider is zero-arg callable, as the kit requires")


def test_broken_provider_fails_closed_instead_of_crashing():
    """The gate must answer, not crash, when the token provider itself fails."""
    def exploding():
        raise RuntimeError("oauth backend down")

    assert pw_access.check_allowed_status(exploding) == "error"
    assert pw_access.check_allowed(exploding) is False, (
        "a failing provider must close the gate (deny), not let a run start")
    print("PASS: a broken token provider fails closed instead of crashing the run")


# ---------------------------------------------------------------------------
# What the app depends on in the 2026-11-18 kit.
# ---------------------------------------------------------------------------
def test_concurrent_session_minting_is_safe():
    """The pipeline fans chunk calls across a ThreadPoolExecutor, so a cold start
    has every thread reach _auth_token at once. The 2026-11-18 kit guards its
    pass cache with _sessions_lock but does not serialise minting, so a cold
    start may mint more than one pass (each a valid 7-day pass). Every thread
    must still get a pass, and the cache must hold one entry for the token."""
    import threading
    import time

    mints = {"n": 0}
    results = []
    original = pw_access._http_post

    def slow_mint(url, **kw):
        assert url.endswith("/api/session"), url
        mints["n"] += 1
        time.sleep(0.05)          # widen the window a racing thread could enter
        return _FakeResponse(200, {"session_token": "pass-1",
                                   "expires_at_ms": (time.time() + 7 * 86400) * 1000})

    _clear_passes()
    pw_access._http_post = slow_mint
    try:
        threads = [threading.Thread(target=lambda: results.append(pw_access._auth_token("tok")))
                   for _ in range(8)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        assert len(pw_access._sessions) == 1, pw_access._sessions
    finally:
        pw_access._http_post = original
        _clear_passes()

    assert results == ["pass-1"] * 8, results
    assert 1 <= mints["n"] <= 8
    print(f"PASS: 8 concurrent threads all got a pass ({mints['n']} minted), one cache entry")


# ---------------------------------------------------------------------------
# Kit v2: raw per-call logging keyed by task_id, NOT client-side combined rows.
# ---------------------------------------------------------------------------
def test_provider_helpers_accept_a_task_id():
    """Kit v2 requires one task_id per multi-call task, passed to every call."""
    for name in APP_PROVIDER_HELPERS:
        params = inspect.signature(getattr(pw_access, name)).parameters
        assert "task_id" in params, f"pw_access.{name} does not accept task_id="
    print(f"PASS: all {len(APP_PROVIDER_HELPERS)} provider helpers accept task_id=")


def test_task_id_reaches_the_proxy_payload():
    """The id must actually be SENT — an accepted-but-dropped kwarg would leave
    every row unlinkable in the raw ledger."""
    seen = {}
    original = pw_access._http_post

    def capture(url, **kw):
        if url.endswith("/api/session"):
            return _FakeResponse(200, {})          # force the Google-token path
        seen["url"] = url
        seen["payload"] = kw.get("json") or {}
        return _FakeResponse(200, {"ok": True, "result": {}})

    _clear_passes()
    pw_access._http_post = capture
    try:
        pw_access.gemini_generate("tok", model="gemini-2.5-flash", request={},
                                  task_id="handwritten-notes-abc123")
    finally:
        pw_access._http_post = original
        _clear_passes()

    assert seen["payload"].get("task_id") == "handwritten-notes-abc123", seen["payload"]
    print("PASS: task_id is sent to the proxy on every provider call")


def test_no_client_side_combined_logging_is_sent():
    """Kit v2 forbids `log:false` — it was how the old kit suppressed per-call
    logging so the client could write one combined row instead."""
    source = KIT_TEMPLATE.read_text(encoding="utf-8")
    root = inspect.getsource(pw_access)
    for text, where in ((source, "kit template"), (root, "root client")):
        assert '"log"' not in text and "'log'" not in text, (
            f"{where} still suppresses per-call logging with a `log` flag")
    # And the compat shim must not secretly post a combined row either.
    assert "log_usage" not in inspect.getsource(pw_access.UsageSession.flush), (
        "UsageSession.flush() must be a no-op in v2, not a combined-row write")
    print("PASS: no log:false and no client-side combined row")


def test_new_task_id_is_unique_and_prefixed():
    a = pw_access.new_task_id("handwritten-notes")
    b = pw_access.new_task_id("handwritten-notes")
    assert a != b, "task ids must be unique per run"
    assert a.startswith("handwritten-notes-")
    print("PASS: new_task_id produces unique, prefixed ids")


def test_app_creates_one_task_id_per_run_and_passes_it_everywhere():
    """The pipeline must mint the id ONCE per file and thread it through every
    provider call — the whole point of task_id is that a run's rows share it."""
    source = (ROOT / "src" / "pipeline.py").read_text(encoding="utf-8")
    assert source.count("pw_access.new_task_id(") == 1, (
        "expected exactly one task_id per pipeline run")
    assert "task_id=task_id" in source, "the run's task_id is never passed on"
    assert "UsageSession" not in source, "pipeline still uses the legacy UsageSession"
    assert ".flush()" not in source, "pipeline still writes a client-side combined row"

    client_source = (ROOT / "src" / "ai_client.py").read_text(encoding="utf-8")
    assert "task_id=self.task_id" in client_source, (
        "GeminiClient does not forward its task_id to pw_access")
    print("PASS: one task_id per run, threaded through every provider call")


def test_proxy_url_comes_from_the_environment_at_start():
    """The 2026-11-18 kit reads PW_PROXY_BASE_URL once, when it is imported (it
    has no proxy_base_url()). NoteCraft sets a child engine's environment before
    the process starts, so a value set there is honoured; a .env loaded after the
    import is not."""
    import importlib.util
    import os

    original = os.environ.get("PW_PROXY_BASE_URL")
    os.environ["PW_PROXY_BASE_URL"] = "https://example.invalid/"
    try:
        spec = importlib.util.spec_from_file_location("pw_access_env_check", ROOT / "pw_access.py")
        fresh = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(fresh)
        assert fresh.PROXY_BASE_URL == "https://example.invalid"
    finally:
        if original is None:
            os.environ.pop("PW_PROXY_BASE_URL", None)
        else:
            os.environ["PW_PROXY_BASE_URL"] = original
    print("PASS: the proxy base URL comes from the environment the engine starts with")


def test_error_status_is_read_from_the_kit_message():
    """The 2026-11-18 PWAccessError carries no status_code; src/ai_client's retry
    logic reads the status from the kit's own message instead."""
    from src.ai_client import _status_from_error

    assert _status_from_error(pw_access.PWAccessError("gemini proxy error 429: rate limited")) == 429
    assert _status_from_error(pw_access.PWAccessError("gemini proxy error 503: busy")) == 503
    assert _status_from_error(pw_access.PWAccessError("no status")) is None
    print("PASS: the HTTP status is read from the kit's error message")


def test_allowlist_answers_fail_closed():
    """The 2026-11-18 kit answers allowed / denied / error (a sign-in the proxy
    still refuses after one fresh pass is 'error', not 'expired'). Anything but
    'allowed' keeps the gate shut."""
    answers = {}
    original = pw_access._http_post
    for name, response in (("allowed", _FakeResponse(200, {"allowed": True})),
                           ("not listed", _FakeResponse(200, {"allowed": False})),
                           ("forbidden", _FakeResponse(403, {})),
                           ("refused", _FakeResponse(401, {})),
                           ("down", _FakeResponse(503, {}))):
        _clear_passes()
        pw_access._http_post = lambda url, response=response, **kw: (
            _FakeResponse(200, {}) if url.endswith("/api/session") else response)
        try:
            answers[name] = (pw_access.check_allowed_status("tok"), pw_access.check_allowed("tok"))
        finally:
            pw_access._http_post = original
            _clear_passes()
    assert answers == {"allowed": ("allowed", True), "not listed": ("denied", False),
                       "forbidden": ("denied", False), "refused": ("error", False),
                       "down": ("error", False)}, answers
    print("PASS: only 'allowed' opens the gate")


def test_session_passes_can_be_dropped_on_sign_out():
    """The 7-day pass is the only cached credential: one per Google token in
    _sessions. Signing out must drop them instead of letting the next user of
    the machine ride the previous identity's pass (app.py does this)."""
    with pw_access._sessions_lock:
        pw_access._sessions["stale"] = {"token": "stale-pass", "expiry": 9e9}
    _clear_passes()
    assert pw_access._sessions == {}
    source = (ROOT / "app.py").read_text(encoding="utf-8")
    assert "pw_access._sessions.clear()" in source, "app.py's sign-out no longer drops the passes"
    print("PASS: session passes can be dropped on sign-out")


def _run_all():
    tests = [v for k, v in sorted(globals().items())
             if k.startswith("test_") and callable(v)]
    for test in tests:
        test()
    print(f"\n{len(tests)} kit contract tests passed.")


if __name__ == "__main__":
    _run_all()
