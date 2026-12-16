"""The Google sign-in registration, added from Settings instead of by hand.

The registration is the app's Google OAuth client (an id and its secret), never
anyone's sign-in. An installed NoteCraft carries one; a computer without one
used to need a JSON file copied into a hidden folder. Here the operator chooses
the file their administrator gave them, it is checked to be a Google app
registration (not a saved login), and it is kept for this computer's account
only with the system's own protection: Windows DPAPI, or on macOS a key held in
the login Keychain (the engine's own sheets_bridge helpers, which read it back).

It is saved as ~/.note_studio/google-client.json, the place sign-in already
prefers (paths.signin_registration, old_app.environment). scripts/configure_google.py
uses the same checks.
"""
from __future__ import annotations

import json
import os
import shutil
import sys
from pathlib import Path

from . import paths

MAX_BYTES = 64 * 1024
FILE_NAME = "google-client.json"
GOOGLE_AUTH_URIS = ("https://accounts.google.com/o/oauth2/auth", "https://accounts.google.com/o/oauth2/v2/auth")
GOOGLE_TOKEN_URI = "https://oauth2.googleapis.com/token"
# What a saved sign-in (token) file carries; a registration never does.
_LOGIN_KEYS = ("refresh_token", "access_token", "token", "enc")


class RegistrationError(ValueError):
    """Plain words for the Settings page."""


def parse(data: bytes) -> dict:
    """The registration in `data`, or RegistrationError saying what is wrong."""
    if not data:
        raise RegistrationError("Choose the Google registration file first.")
    if len(data) > MAX_BYTES:
        raise RegistrationError("That file is too large to be a Google registration file.")
    try:
        info = json.loads(data.decode("utf-8-sig"))
    except (UnicodeDecodeError, ValueError):
        raise RegistrationError("That is not a Google registration file. Ask your administrator for the .json file.") from None
    if not isinstance(info, dict):
        raise RegistrationError("That is not a Google registration file. Ask your administrator for the .json file.")
    if any(key in info for key in _LOGIN_KEYS):
        raise RegistrationError("That file is a saved sign-in, not the app registration. "
                                "Never share a sign-in; ask your administrator for the registration file.")
    client = info.get("installed") or info.get("web")
    if not isinstance(client, dict) or not str(client.get("client_id", "")).endswith(".apps.googleusercontent.com") \
            or not client.get("client_secret"):
        raise RegistrationError("That is not a Google app registration file. Ask your administrator for the .json file.")
    if client.get("auth_uri") not in GOOGLE_AUTH_URIS or client.get("token_uri") != GOOGLE_TOKEN_URI:
        raise RegistrationError("That registration does not use Google's own sign-in addresses, so it was not used.")
    return info


def _protect(text: str) -> str:
    """The registration as this computer account's protected record (JSON text)."""
    from . import engine_catalog

    engine_catalog.put_shortnotes_on_path()
    if sys.platform == "darwin":
        from sheets_bridge.macos_credentials import protect

        return json.dumps(protect(text))
    if os.name == "nt":
        from sheets_bridge.windows_credentials import transform

        return json.dumps({"enc": "dpapi", "value": transform(text)})
    raise RegistrationError("Keeping the registration protected needs Windows or macOS.")


def target() -> Path:
    return paths.home() / FILE_NAME


def save(data: bytes) -> Path:
    """Check and keep the registration; an earlier one is kept as a .bak first."""
    info = parse(data)
    value = _protect(json.dumps(info))
    path = target()
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_file():
        shutil.copy2(path, path.with_name(FILE_NAME + ".bak"))
    temporary = path.with_name(FILE_NAME + ".tmp")
    temporary.write_text(value, encoding="utf-8")
    try:
        os.chmod(temporary, 0o600)
    except OSError:
        pass
    os.replace(temporary, path)
    return path
