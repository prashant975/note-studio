"""The solved answer copy as a PDF too (the user, 9 Dec 2026: "two download options: 1 the doc file,
then 2 the PDF").

This Mac has no Word or LibreOffice to print a .docx, so the signed-in Google account prints it: the
Word file is uploaded as a temporary Google Doc, Google exports that as a PDF, and the temporary Doc
is deleted at once (nothing is left in Drive). In a trial with run 29 (21 pages) the ruled page, the
header and footer, the native equations, the tab-stop layout and the page count all came through.
The export is the one the B.Sc. Google Doc PDFs use: retried while Google is not ready, and a PDF
cut short is never accepted.
"""
from __future__ import annotations

import io
import logging
import time
from pathlib import Path
from typing import Callable

DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
GDOC_MIME = "application/vnd.google-apps.document"
EXPORT_TRIES = 5
log = logging.getLogger("note_studio.answer_pdf")


class PdfError(RuntimeError):
    """Plain words: why the PDF copy could not be made."""


def _google():
    from . import gdoc_service
    from .typeset.gdoc_make import Google

    return Google(gdoc_service.google_creds())       # waits for a sign-in still being restored


def _export(google, document_id: str, say: Callable[[str], None]) -> bytes:
    import requests

    from .typeset.gdoc_make import complete_pdf

    url = f"https://docs.google.com/document/d/{document_id}/export?format=pdf"
    problem = ""
    for attempt in range(EXPORT_TRIES):
        try:
            answer = google.authorized.get(url, timeout=(20, 300))
            if answer.status_code == 200 and complete_pdf(answer.content):
                return answer.content
            problem = "an incomplete PDF" if answer.status_code == 200 else f"status {answer.status_code}"
        except requests.RequestException as exc:
            problem = type(exc).__name__
        if attempt + 1 < EXPORT_TRIES:
            say(f"Google is not ready to print the PDF yet; waiting {10 * (attempt + 1)} s")
            time.sleep(10 * (attempt + 1))
    raise PdfError(f"Google did not print the PDF ({problem})")


def make(docx: Path, pdf: Path, say: Callable[[str], None] = lambda _text: None, *, google=None) -> int:
    """The Word file ``docx`` printed to ``pdf``; returns the PDF's number of pages."""
    from googleapiclient.http import MediaIoBaseUpload
    from pypdf import PdfReader

    from .typeset.gdoc_writer import _execute

    docx, pdf = Path(docx), Path(pdf)
    google = google or _google()
    media = MediaIoBaseUpload(io.BytesIO(docx.read_bytes()), mimetype=DOCX_MIME, resumable=True)
    made = _execute(google.drive.files().create(
        body={"name": f"NoteCraft: temporary copy of {docx.stem} (deleted in a moment)", "mimeType": GDOC_MIME},
        media_body=media, fields="id"), outages=False)
    try:
        printed = _export(google, made["id"], say)
    finally:
        try:
            _execute(google.drive.files().delete(fileId=made["id"]))
        except Exception as exc:                     # noqa: BLE001 - the PDF still counts; the log says so
            log.warning("the temporary Google Doc %s was not deleted: %s", made["id"], exc)
    pages = len(PdfReader(io.BytesIO(printed)).pages)
    part = pdf.with_name(pdf.name + ".part")
    part.write_bytes(printed)
    part.replace(pdf)
    return pages
