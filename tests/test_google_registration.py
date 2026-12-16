"""The Google sign-in registration is added from Settings, never copied by hand.

Synthetic registrations only; the saved form is checked to carry no secret, and
the real Windows protection is exercised only on Windows.
"""
import json
import os

import pytest

from note_studio import google_registration, paths, signin

DESKTOP = {"installed": {"client_id": "synthetic.apps.googleusercontent.com",
                         "client_secret": "synthetic-registration-secret",
                         "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                         "token_uri": "https://oauth2.googleapis.com/token",
                         "redirect_uris": ["http://localhost"]}}


def _bytes(info) -> bytes:
    return json.dumps(info).encode("utf-8")


@pytest.fixture
def sealed(monkeypatch):
    """Platform protection replaced by a reversible stand-in (no Keychain/DPAPI needed)."""
    monkeypatch.setattr(google_registration, "_protect",
                        lambda text: json.dumps({"enc": "test", "value": text[::-1]}))


def test_a_google_registration_is_kept_protected_in_notecrafts_folder(sealed):
    saved = google_registration.save(_bytes(DESKTOP))
    assert saved == paths.home() / "google-client.json"
    record = json.loads(saved.read_text(encoding="utf-8"))
    assert record["enc"] == "test" and "synthetic-registration-secret" not in saved.read_text(encoding="utf-8")
    assert json.loads(record["value"][::-1]) == DESKTOP
    assert [p.name for p in saved.parent.iterdir() if p.name.startswith("google-client")] == ["google-client.json"]


def test_replacing_a_registration_keeps_the_earlier_one_as_a_backup(sealed):
    first = google_registration.save(_bytes(DESKTOP))
    before = first.read_bytes()
    second = dict(DESKTOP, installed=dict(DESKTOP["installed"], client_id="other.apps.googleusercontent.com"))
    google_registration.save(_bytes(second))
    assert first.with_name("google-client.json.bak").read_bytes() == before
    assert first.read_bytes() != before


@pytest.mark.parametrize("data, words", [
    (b"", "Choose the Google registration file"),
    (b"not json", "not a Google registration file"),
    (_bytes({"refresh_token": "1//synthetic", "client_id": "x.apps.googleusercontent.com"}), "saved sign-in"),
    (_bytes({"enc": "dpapi", "value": "AAAA"}), "saved sign-in"),
    (_bytes({"installed": {"client_id": "someone-else.example.com", "client_secret": "s"}}), "not a Google app registration"),
    (_bytes({"installed": dict(DESKTOP["installed"], token_uri="https://evil.example/token")}), "Google's own sign-in addresses"),
    (b"{" + b" " * google_registration.MAX_BYTES + b"}", "too large"),
], ids=["empty", "not-json", "saved-login", "protected-login", "other-client", "other-endpoints", "too-large"])
def test_anything_but_a_google_registration_is_refused_and_nothing_is_saved(sealed, data, words):
    with pytest.raises(google_registration.RegistrationError) as problem:
        google_registration.save(data)
    assert words in str(problem.value)
    assert not (paths.home() / "google-client.json").exists()


@pytest.mark.skipif(os.name != "nt", reason="Windows account protection (DPAPI)")
def test_on_windows_the_engine_reads_the_protected_registration_back():
    from note_studio import engine_catalog

    engine_catalog.put_shortnotes_on_path()
    from sheets_bridge import google_auth

    saved = google_registration.save(_bytes(DESKTOP))
    assert "synthetic-registration-secret" not in saved.read_text(encoding="utf-8")
    assert json.loads(saved.read_text(encoding="utf-8"))["enc"] == "dpapi"
    assert google_auth.client_config(saved) == DESKTOP
    assert google_auth.client_id_of(saved) == "synthetic.apps.googleusercontent.com"


def test_settings_adds_the_registration_and_sign_in_can_start_without_a_restart(client, sealed, monkeypatch):
    monkeypatch.delenv("SHEETS_BRIDGE_CLIENT_SECRET", raising=False)
    monkeypatch.setattr(signin, "registration_ready", lambda: False)
    page = client.get("/settings")
    assert 'action="/settings/signin/registration"' in page.text and 'name="registration"' in page.text
    assert "google-client.json" not in page.text            # nothing to copy by hand

    resets = []
    monkeypatch.setattr(signin, "reset", lambda: resets.append(True))
    answer = client.post("/settings/signin/registration", follow_redirects=False,
                         files={"registration": ("client_secret.json", _bytes(DESKTOP), "application/json")})
    assert answer.status_code == 303
    assert answer.headers["location"].startswith("/settings?toast=") and "kind=ok" in answer.headers["location"]
    saved = paths.home() / "google-client.json"
    assert saved.is_file()
    assert os.environ["SHEETS_BRIDGE_CLIENT_SECRET"] == str(saved)
    assert resets == [True]


def test_from_the_start_page_it_returns_to_the_start_page(client, sealed):
    answer = client.post("/settings/signin/registration", follow_redirects=False, data={"next": "/signin"},
                         files={"registration": ("client_secret.json", _bytes(DESKTOP), "application/json")})
    assert answer.headers["location"].startswith("/signin?toast=")


def test_a_saved_sign_in_is_refused_from_settings(client, sealed, monkeypatch):
    monkeypatch.delenv("SHEETS_BRIDGE_CLIENT_SECRET", raising=False)
    answer = client.post("/settings/signin/registration", follow_redirects=False, data={"next": "https://elsewhere"},
                         files={"registration": ("token.json", _bytes({"refresh_token": "1//x"}), "application/json")})
    assert answer.status_code == 303
    location = answer.headers["location"]
    assert location.startswith("/settings?toast=") and "kind=warn" in location   # never an outside address
    assert not (paths.home() / "google-client.json").exists()
    assert "SHEETS_BRIDGE_CLIENT_SECRET" not in os.environ


def test_a_registration_set_outside_the_app_is_left_alone(tmp_path, monkeypatch):
    outside = tmp_path / "admin registration.json"
    outside.write_text("{}", encoding="utf-8")
    monkeypatch.setenv("SHEETS_BRIDGE_CLIENT_SECRET", str(outside))
    monkeypatch.setattr(signin, "reset", lambda: None)
    signin.use_registration(paths.home() / "google-client.json")
    assert os.environ["SHEETS_BRIDGE_CLIENT_SECRET"] == str(outside)
