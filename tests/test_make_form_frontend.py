"""Make notes: the ticked note type card and the form on the page always agree (app.js, with a DOM double).

The user (9 Dec 2026): picking "Solved answer copy (Word)" ticked the card but left the hand-drawn
notes form (Lecture PDFs) on the page, so a Word paper dropped there was refused."""
from pathlib import Path
import shutil
import subprocess

import pytest

ROOT = Path(__file__).resolve().parents[1]


def test_picking_a_note_type_opens_its_form_and_a_restored_tick_is_set_back():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node is not installed on this test machine")
    result = subprocess.run([node, str(ROOT / "tests" / "make_form_driver.js"),
                             str(ROOT / "note_studio" / "static" / "app.js")],
                            capture_output=True, text=True, timeout=20)
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "ok"


def test_the_make_form_says_which_type_it_was_made_for(client):
    page = client.get("/new?category=foundation").text
    assert 'data-make-form data-chosen="concise_handdrawn"' in page
    page = client.get("/new?category=foundation&type=answer_copy").text
    assert 'data-make-form data-chosen="answer_copy"' in page and 'name="paper"' in page
    assert 'data-make-form>' in client.get("/audio?category=foundation").text   # audio: one type, no cards
