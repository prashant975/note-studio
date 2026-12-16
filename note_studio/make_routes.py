"""New notes: category -> note type -> subject -> language -> lecture PDFs -> options -> Make notes."""
from __future__ import annotations

from fastapi import Request

from . import categories, job_queue, make_service, note_types, requirements, setup_check, signin


AUDIO = categories.AUDIO_TYPE


def _form_context(category: str = "", note_type: str = "", values: dict | None = None,
                  audio_page: bool = False) -> dict:
    """The New notes form. The Audio notes page (/audio) is the same form with its type fixed,
    over the categories that offer it."""
    packs = [p for p in categories.all_packs(include_disabled=False) if categories.offered_types(p)]
    if audio_page:
        packs = [p for p in packs if any(t["id"] == AUDIO for t in categories.offered_types(p))]
        note_type = AUDIO
    pack = next((p for p in packs if p["id"] == category), None) or (packs[0] if packs else None)
    types = categories.offered_types(pack) if pack else []
    # Practice types are made from finished notes, on the Practice page.
    ready = [t for t in types if t.get("status") == "ready" and "finished_run" not in (t.get("inputs") or [])]
    chosen = next((t for t in ready if t["id"] == note_type), None) \
        or next((t for t in ready if pack and t["id"] == pack.get("default_note_type")), None) \
        or (ready[0] if ready else None)
    values = dict(values or {})
    defaults = note_types.option_defaults(chosen["id"]) if chosen else {}
    preview = None
    if pack and chosen:
        preview = requirements.resolve(pack["id"], chosen["id"], values.get("subject", "auto"),
                                       values.get("language", "auto"))
    options = [(name,spec) for name,spec in ((chosen or {}).get("options") or {}).items() if not spec.get("hidden")]
    advanced = [(name, spec) for name, spec in options if spec.get("advanced")]
    return {"queue_counts": job_queue.counts(), "hold_words": job_queue.hold_words(), "audio_page": audio_page,
            "packs": packs, "pack": pack, "types": types, "chosen": chosen,
            "subjects": categories.subject_choices(pack, chosen) if pack else [],
            "languages": categories.language_choices(pack, chosen) if pack and chosen else [],
            "values": {**defaults, **values}, "preview": preview, "signin": signin.snapshot(),
            "basic_options": [(name, spec) for name, spec in options if not spec.get("advanced")],
            "advanced_options": advanced, "advanced_open": any(values.get(name) for name, _spec in advanced),
            "no_pdf_maker": bool(chosen and "pdf" in (chosen.get("outputs") or []) and chosen.get("engine") == "pw_books"
                                 and not setup_check.office())}


def register(app, render, go):
    @app.get("/new")
    def new_notes(request: Request, category: str = "", type: str = ""):
        return render(request, "new.html", **_form_context(category, type))

    @app.get("/audio")
    def audio_notes(request: Request, category: str = ""):
        return render(request, "new.html", **_form_context(category, AUDIO, audio_page=True))

    @app.get("/new/rules")
    def rules_card(request: Request, category: str = "", note_type: str = "", subject: str = "auto"):
        context = _form_context(category, note_type, {"subject": subject})
        if not context["preview"]:
            return render(request, "_rules_card_empty.html")
        return render(request, "_rules_card.html", preview=context["preview"])

    @app.post("/new")
    async def make_notes(request: Request):
        form = await request.form()
        category = str(form.get("category", ""))
        note_type = str(form.get("note_type", ""))
        entry = note_types.get(note_type) or {}
        options = {}
        for name, spec in (entry.get("options") or {}).items():
            options[name] = form.get(name) == "on" if spec.get("type") == "bool" else str(form.get(name, "")).strip()
        values = {"subject": str(form.get("subject", "auto")), "language": str(form.get("language", "auto")),
                  "video_url": str(form.get("video_url", "")).strip(),
                  "doc_links": str(form.get("doc_links", "")).strip()[:20000],
                  "combine": form.get("combine") == "on",
                  "combined_name": str(form.get("combined_name", "")).strip()[:120], **options}
        try:
            if "gdoc_link" in (entry.get("inputs") or []):
                from . import gdoc_service

                added = gdoc_service.submit_links(category, note_type, values["subject"], values["language"], options,
                                                  values["doc_links"])
                new = sum(1 for _id, created in added if created)
                if not new:
                    return go("/queue", "Already in the Smart Queue: it was not added twice.", "info")
                words = "1 Google Doc" if new == 1 else f"{new} Google Docs"
                return go("/queue", f"Added {words} to the Smart Queue; each is made in turn.", "ok")
            if "video_link" in (entry.get("inputs") or []):
                slides = form.get("slides")
                upload = (slides.filename, await slides.read()) if hasattr(slides, "read") and slides.filename else None
                _id, created = make_service.submit_class(category, note_type, values["subject"], values["language"],
                                                         options, values["video_url"], upload)
                if not created:
                    return go("/queue", "Already in the Smart Queue: it was not added twice.", "info")
                return go("/queue", "Added the class to the Smart Queue; it is made when its turn comes.", "ok")
            if "paper_upload" in (entry.get("inputs") or []):
                from . import answer_service

                chosen = {}
                for field in ("paper", "key"):
                    item = form.get(field)
                    if hasattr(item, "read") and getattr(item, "filename", ""):
                        chosen[field] = (item.filename, await item.read())
                _id, created = answer_service.submit(category, note_type, values["subject"], values["language"],
                                                     options, chosen.get("paper"), chosen.get("key"))
                if not created:
                    return go("/queue", "Already in the Smart Queue: it was not added twice.", "info")
                return go("/queue", "Added the question paper to the Smart Queue: it becomes one solved answer "
                                    "copy (Word).", "ok")
            uploads = []
            for item in form.getlist("files"):
                if hasattr(item, "read") and getattr(item, "filename", ""):
                    uploads.append((item.filename, await item.read()))
            if "chapter_pdfs" in (entry.get("inputs") or []):
                from . import audio_service

                _id, created, count = audio_service.submit_chapter(category, note_type, values["subject"],
                                                                   values["language"], options, uploads)
                if not created:
                    return go("/queue", "Already in the Smart Queue: it was not added twice.", "info")
                lectures = "1 lecture" if count == 1 else f"{count} lectures"
                return go("/queue", f"Added the chapter ({lectures}) to the Smart Queue: it becomes one audio episode.",
                          "ok")
            if values["combine"] and "pdf_upload" in (entry.get("inputs") or []):
                _id, created, count = make_service.submit_combined(category, note_type, values["subject"],
                                                                   values["language"], options, uploads,
                                                                   values["combined_name"])
                if not created:
                    return go("/queue", "Already in the Smart Queue: it was not added twice.", "info")
                joined = "1 PDF" if count == 1 else f"{count} PDFs, joined in the order of their names"
                return go("/queue", f"Added one note made from {joined} to the Smart Queue.", "ok")
            added = make_service.submit(category, note_type, values["subject"], values["language"], options, uploads)
        except make_service.FormError as problem:
            return render(request, "new.html", status_code=400, problem=str(problem),
                          **_form_context(category, note_type, values,
                                          audio_page=str(form.get("from_page", "")) == "audio"))
        new = sum(1 for _id, created in added if created)
        if not new:
            return go("/queue", "Already in the Smart Queue: it was not added twice.", "info")
        words = "1 lecture" if new == 1 else f"{new} lectures"
        return go("/queue", f"Added {words} to the Smart Queue; each is made in turn.", "ok")
