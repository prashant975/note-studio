"""A short "What's new" tour after an update: QBG One's whats_new.py
(QBG_Studio_Vibecraft/backend/studio/qbg_studio/whats_new.py, 4 Oct 2026; the same rules).

A tour is shown on the first page NoteCraft opens after it starts, at most
SHOWINGS times in all (one start each): "Got it" ends it for good; closing it any
other way lets it come back once more on the next start. "What's new" (under the
version, in the account menu) opens it again any time. Each tour has its own id,
so the next release's tour is shown even to someone who finished this one.

Every release with a user-facing feature adds a tour here, newest first (CLAUDE.md).
"""
from __future__ import annotations

import json
import time
import uuid

from . import db
from .brand import APP_NAME as APP
from .version import EDITION, MAC_APP

SHOWINGS = 2
STATE = "whats_new_state"            # {tour id: {shown, boots, done, at}}
BOOT = uuid.uuid4().hex              # this start: a tour is shown once per start

# The newest tour first. Each step: title, a short text, and where "Show me" goes.
OMITTED = (["UPSC notes, Mains practice and DPP"] if "noupsc" in EDITION else []) + (
    ["PW Books"] if "nopwbooks" in EDITION else [])
TOURS = [
    dict(id="2026-12-16-answer-copy-maths-lines", title="Answer copies: fractions in their place on every maths line", steps=[
        dict(title="Fractions stay where the line has them", href="/new", icon="check",
             text="In a line with ∫ or √ and several fractions, each fraction now prints in its own place, never over the words beside it. A fraction such as d²y/dx² stays inside its sentence, and a fraction never runs into the large formula above it."),
        dict(title="A root over a group prints as one root", href="/new", icon="file-text",
             text="A root drawn over several terms, such as √(bxy · byx), prints as one root sign over all of them, never with brackets of code. Small letters such as the p in Cp print as small letters, never as empty boxes, and an arrow over a Greek letter (τ) sits over it."),
        dict(title="A folder link works in the sheet", href="/automation#answers", icon="file-text",
             text="In the answer-copy sheet, the question paper cell may link a Drive folder that holds the paper and a file named for its answers or solutions. The app takes the paper and its answers from the folder."),
        dict(title="A diagram the question asks for is drawn", href="/new", icon="file-text",
             text="When a question asks for a diagram, graph or sketch and your file has none for it, PW AI draws one from the question and the answer's own lines about it, and checks its labels. A diagram your file has is always the one printed. A file that writes ANSWER: on the answer's own line now keeps its diagrams too."),
    ]),
    dict(id="2026-12-15-answer-copy-parts", title="Answer copies: a diagram in every part, a clear Problem column", steps=[
        dict(title="Each part keeps its own diagram", href="/new", icon="file-text",
             text="In a file that sets every part in its own box, such as Question 3 (iii), the diagram drawn in that part is printed in that part's answer. An OR choice printed as (b) [OR] is taken from the file, and numbers such as 0.6990 or 34.5 are never cut."),
        dict(title="Maths prints as the file has it", href="/new", icon="check",
             text="Stacked fractions keep their whole top and bottom lines and their powers, and symbols such as π print as symbols, never as letters or code."),
        dict(title="The Problem column lists only what to fix", href="/automation#answers", icon="check",
             text="A note about marks the file itself does not print stays on the run page. A row says Done, needs a look only when someone must change something in the copy."),
    ]),
    dict(id="2026-12-15-answer-copy-pictures", title="Answer copies: every picture kept, no page headings", steps=[
        dict(title="Every picture of your file is in the copy", href="/new", icon="file-text",
             text="A map, a photograph or a figure in your solved file is always placed in its own answer, where the file has it, from a PDF or a Word file. A page's heading, footer or paper code is never printed inside an answer."),
        dict(title="The right diagram, the right order", href="/new", icon="check",
             text="In a file that sets each question in its own box, only the figure is taken as the diagram, not the whole box. A question that was read out of its place is put back between the questions around it."),
        dict(title="“Needs a look” only when there is something to look at", href="/automation#answers", icon="check",
             text="A file that numbers its questions by part, prints no marks, or lets students choose questions is no longer marked for a look. A symbol the file itself prints as an empty box no longer stops the Word file."),
    ]),
    dict(id="2026-12-14-answer-copy-fast", title="Answer copies from a solved file in about two minutes", steps=[
        dict(title="Read once, then set in copy style", href="/new", icon="file-text",
             text="A solved file is read by PW AI one time. Its answers are then set in the answer-copy style by the app itself, in the file's own words, so nothing is written again and nothing is waited for. A 13-page file takes about two minutes, not twenty."),
        dict(title="OR parts, fractions and diagrams from your file", href="/new", icon="check",
             text="From a typed PDF, every OR part, printed fraction and framed diagram is taken from the file itself and placed where the file has it. If PW AI misses a question, the file fills it in, with no second reading."),
    ]),
    dict(id="2026-12-14-answer-copy-checks", title="Answer copies: word for word, and from a sheet", steps=[
        dict(title="Your solutions, only formatted", href="/new", icon="file-text",
             text="A solutions file or marking scheme you add is printed in its own words, only set out in the answer-copy style. No labels or words are added, and an answer that drifts from the file is written again or taken straight from it."),
        dict(title="Nothing left out, the same checks as concise notes", href="/new", icon="check",
             text="Every page of your file is checked against what was read, so a question that was missed is read again rather than passed as done. The printed PDF then gets the final check concise notes get, and the run page lists what it found."),
        dict(title="Answer copies from a sheet", href="/automation#answers", icon="file-text",
             text="Your team pastes the Drive link of each question paper into a sheet. Sheet automation makes every row's copy, saves the Word file and the PDF in your Drive folder under Board / Class / Subject, and writes their links into the row."),
        dict(title=f"{APP} data", href="/settings/system#team-record", icon="check",
             text="Every finished run is written to the team's sheet: who made it, how many notes, the result and any problem. Files and notes are never sent. Settings → System shows what was sent."),
    ]),
    dict(id="2026-12-14-answer-copy-maths", title="Answer copies: matrices and neater maths", steps=[
        dict(title="Matrices, determinants and long formulas", href="/new", icon="file-text",
             text="Matrices and determinants print as grids with their brackets or bars, in the Word file and the PDF. A formula too wide for the page continues on the next line at its = signs, so nothing runs off the page."),
        dict(title="Maths sits in the sentence, on the line", href="/new", icon="check",
             text="In the PDF, fractions stay inside their sentence, the ruled lines no longer cross formulas, and vector arrows and hats sit over their letter. Table headings such as Total no longer break in the middle, and — OR — stays with the question after it."),
    ]),
    dict(id="2026-12-12-answer-copy-fixes", title="Answer copies: whole fractions, cleaner diagrams", steps=[
        dict(title="Fractions and diagrams print whole", href="/new", icon="file-text",
             text="Tall fractions and formulas get as many ruled lines as they need in the Word file, so their bottoms are no longer cut off. Large diagrams are no longer cut at the top, and maths typed without equation marks becomes a real equation."),
        dict(title="Cleaner drawn diagrams", href="/new", icon="check",
             text="Chemical structures, circuits, graphs, geometry and ray diagrams are drawn as clean line drawings with typed labels, so atoms and labels are never doubled. A long maths paper no longer stops part way: a long set of answers is written in smaller parts."),
    ]),
    dict(id="2026-12-10-answer-notebook", title="Solved answer notebook formatting", steps=[
        dict(title="Question numbers and ruled spacing", href="/new", icon="file-text",
             text="Question numbers appear centred in black. One ruled line separates answers and sub-parts. Hindi copies show numbers like 1(i) and start directly with the answer."),
        dict(title="Editable equations and original diagrams", href="/new", icon="check",
             text="Fractions, limits and powers are editable equations in Word. Diagrams from your question paper or key keep their original drawing and labels."),
    ]),
    dict(id="2026-12-09-answer-copy-print", title="Answer copies: logo, lines and diagrams", steps=[
        dict(title="The PW logo and its watermark", href="/new", icon="file-text",
             text="Each page of a solved answer copy carries the PW logo in the corner and a faded PW watermark behind the answers, under the header with the paper's name and code. The writing now sits on the ruled lines, in the Word file and in the PDF."),
        dict(title="Clearer maths, bigger diagrams", href="/new", icon="check",
             text="A formula on a line of its own prints its fractions at full size. Words inside the maths (Mode, Mean, cm) stand upright, and degrees print as °. Diagrams are sized to fit the page. Google lays out the PDF, and the Word file stays editable."),
    ]),
    dict(id="2026-12-09-sheet-rows-at-once", title="Sheet runs make 3 rows at a time", steps=[
        dict(title="3 rows at the same time", href="/automation", icon="layers",
             text="A Sheet automation run now makes the notes of 3 rows at the same time, so a sheet finishes about three times sooner. Each row costs the same, and the notes are filed and written into the sheet in row order. It follows the number at the top of the Smart Queue page (1 to 5). A PDF listed on several rows is still made once and copied."),
        dict(title="Stop after the rows being made", href="/automation", icon="stop",
             text="Stop now lets the rows being made finish and file their notes; the rows not started stay ready for the next run."),
    ]),
    dict(id="2026-12-09-answer-copy", title="Solved answer copies (Word)", steps=[
        dict(title="A question paper becomes a solved answer copy", href="/new", icon="check",
             text="Make notes → Foundation → Solved answer copy (Word): add the question paper as a PDF or Word file. Every question is answered, section by section, in the paper's language (English, Hindi or Sanskrit), in the PW answer-copy format. You get two downloads, the Word file and its PDF, and the run page lists what the checks found."),
        dict(title="Your answer key is followed", href="/new", icon="file-text",
             text="Add the answer key, marking scheme or solutions too, if you have it: the answers follow it exactly, and the run page says where PW AI doubts it. A solutions file without the questions works too. Diagrams come from your files; others are drawn by PW AI and their labels checked, or left as a labelled box."),
    ]),
    dict(id="2026-12-09-one-note-from-pdfs", title="One note from several PDFs", steps=[
        dict(title="Make one note from all these PDFs", href="/new", icon="layers",
             text="Make notes: add several lecture PDFs (or one ZIP of them) and tick Make one note from all these PDFs. They are joined in the order of their names (Lecture 1, Lecture 2 … Lecture 10) and made into a single note. Give it a name, or it is named after the first PDF. Leave the box off to make one note per PDF, as before."),
    ]),
    dict(id="2026-11-30-faster-notes", title="Notes made several at a time", steps=[
        dict(title="Up to 3 at once", href="/queue", icon="layers",
             text="The Smart Queue now makes up to 3 new notes at the same time, so a batch of lectures finishes about three times sooner. Each costs the same. Choose 1 to 5 at the top of the Smart Queue page."),
        dict(title="Audio notes, faster voices", href="/audio", icon="message",
             text="An audio note now speaks several lines of its script at once, and a PW AI call that hangs is asked again after a minute, so the audio is ready in minutes instead of half an hour."),
    ]),
    dict(id="2026-11-27-audio-zip", title="Audio notes from a ZIP of lectures", steps=[
        dict(title="One ZIP for the chapter", href="/audio", icon="download",
             text="Make notes → Audio notes: drop one ZIP of the chapter's lecture PDFs instead of each PDF. The app opens it, takes the PDFs inside in lecture order and leaves other files out. The ZIP's name becomes the chapter name when you leave that empty."),
    ]),
    dict(id="2026-11-27-csir-net", title="CSIR NET notes, with each PDF's own header and logo", steps=[
        dict(title="CSIR NET in the B.Sc. template", href="/new", icon="file-text",
             text="Make notes → CSIR NET: upload a lecture PDF. The notes come in the B.Sc. template, and the PDF's own header goes on every page: its name (e.g. CSIR NET - Life Sciences), its right-hand words (e.g. Unit 1: Biochemistry) and its logo when it has one."),
        dict(title="For any category", href="/settings/categories", icon="layers",
             text="Settings → Categories: set Header name and logo to Take them from each lecture PDF for any category with B.Sc.-style notes, or tick it when you add a category. A PDF without a header keeps the category's own words."),
    ]),
    *([dict(id="2026-11-25-mac-updates", title="NoteCraft updates itself on this Mac", steps=[
        dict(title="Updates by itself", href="/settings/system#updates", icon="download",
             text="A new NoteCraft for Mac downloads in the background and is checked. A pop-up then offers Install update: NoteCraft closes, puts the new version in Applications and opens again in about a minute. Your notes, runs and settings stay."),
        dict(title="Never during a run", href="/settings/system#updates", icon="shield",
             text="An update waits while notes are being made. The version you had is kept until the new one opens, so nothing is lost if an update does not finish; then it is removed to save space."),
    ])] if MAC_APP else []),
    dict(id="2026-11-26-audio-mp3", title="Audio notes: MP3, and the team's sound", steps=[
        dict(title="MP3 audio", href="/audio", icon="download",
             text="Audio notes now come as MP3: about 11 MB for a 15-minute episode, ready to play anywhere or share. Play it on the run page or download it."),
        dict(title="Like the team's episode", href="/audio", icon="message",
             text="Two friends, a young man (Raju) and a young woman (Riya), revise the chapter with short, quick turns at the pace of the team's reference episode. Change their names and voices under More options."),
    ]),
    dict(id="2026-11-25-audio-notes", title="Audio notes for a finished chapter", steps=[
        dict(title="Every lecture of the chapter", href="/audio", icon="message",
             text="Make notes → Audio notes: add the day-wise lecture PDFs of one finished chapter and the teacher's name. They are joined in lecture order into one PDF, and two friends revise the whole chapter in an energetic Hinglish conversation, written with the team's prompt. Uses PW AI credit."),
        dict(title="Checked, then spoken", href="/runs", icon="shield",
             text="Every line of the script is checked against the notes before PW AI speaks it in two voices. The run gives the audio (play it on the run page), its script and the merged PDF."),
        dict(title="Fix a line, speak it again", href="/runs", icon="pen",
             text="The run page shows the script. Fix any line and press Make the audio: only the voices are paid for, and parts you did not change reuse the audio already made. Choose \"After I check the script\" to read it before any audio is made."),
    ]),
    dict(id="2026-11-25-gdoc-again", title="Google Docs from a sheet: Try again", steps=[
        dict(title="Try the unfinished rows again", href="/runs", icon="arrow-right",
             text="A Google Docs sheet run with rows that did not finish has Try the unfinished rows again on its page. Only those rows are made; the formatting they already paid for and any Doc that passed its checks are reused, so nothing is made twice."),
        dict(title="Why a row did not finish", href="/runs", icon="info",
             text="Each row that did not finish says why in plain words, and how much PW AI credit it had already used."),
        dict(title="Long notes finish", href="/automation#gdocs", icon="file-text",
             text="Very long notes (a tab of a thousand paragraphs or more) are formatted in parts, and a PDF that Google sends back cut short is asked for again, so these rows finish instead of stopping part way."),
    ]),
    dict(id="2026-11-24-gdoc-bsc", title="B.Sc.-style Google Docs, from the app", steps=[
        dict(title="Ready in Nursing", href="/settings/categories", icon="shield",
             text="Nursing, and any category with the PW logo on its B.Sc.-style notes, offers Google Doc with tabs (B.Sc. style) by itself. Settings → Categories can switch it off, or on for B.Sc. Wallah."),
        dict(title="From Google Doc links", href="/new", icon="file-text",
             text="New notes: choose Google Doc with tabs and paste the final notes' Google Doc links. Each becomes an editable Google Doc in your Drive with the PW logo and watermark. Every word stays the source's; every tab is checked word for word. Uses PW AI credit."),
        dict(title="From a sheet", href="/automation#gdocs", icon="sheet",
             text="Sheet automation → Google Docs from a sheet: paste the sheet tab's link, press Check rows (free), then Make Google Docs. Each made Doc's link is written into its row's \"Google Doc (B.Sc. style)\" column; rows that already have one are skipped."),
    ]),
    dict(id="2026-11-20-signin-first", title="Sign-in comes first", steps=[
        dict(title="Same Google sign-in as QBG One", href="/signin", icon="key",
             text=f"{APP} now signs in through the same Google app as QBG One, so Google no longer shows an "
                  "'unverified app' warning. Sign in once more with your @pw.live account after this update."),
        dict(title="Starts on sign-in", href="/signin", icon="key",
             text=f"{APP} now opens on its sign-in page. Already signed in? It goes straight on to your work. "
                  "Sign in with Google opens one Google window in this browser."),
        dict(title="Set up sign-in from the app", href="/settings", icon="shield",
             text="On a computer where Google sign-in is not set up yet, choose the registration file your "
                  f"administrator gives you under Settings → Sign-in. {APP} keeps it protected for your account; "
                  "nothing is copied into hidden folders."),
    ]),
    dict(id="2026-11-04-nursing-pw-logo", title="PW logo on Nursing notes", steps=[
        dict(title="PW logo and watermark", href="/new", icon="file-text",
             text="Nursing notes in the B.Sc. template now have the PW logo in the top-right corner of every page and the faded PW logo watermark behind the text, as NEET/JEE notes do. Wording, tables and images are unchanged."),
        dict(title="Choose per category", href="/settings/categories", icon="shield",
             text="Settings → Categories: add or remove the PW logo for any category that makes B.Sc.-style notes. Categories you add get it; the built-in B.Sc. Wallah notes keep their own look."),
    ]),
    dict(id="2026-10-30-word-reference", title="Full Word references in the B.Sc. template", steps=[
        dict(title="Keep the complete reference", href="/new", icon="file-text",
             text="B.Sc. style now accepts .docx references, including Nursing notes. AI chooses formatting while every source paragraph, table and embedded image stays locked. No shortening or invented content."),
        dict(title="One file, one run", href="/queue", icon="shield",
             text="Add several reference files; each becomes its own queued run. NEET/JEE quality checks review every final PDF page, including notation, terminology, tables, figures and layout. Reports retain any concerns; source words stay unchanged. Uses PW AI credit."),
    ]),
    dict(id="2026-10-30-bsc-ai-default", title="B.Sc.: AI notes in the reference template", steps=[
        dict(title="Upload the lecture and make notes", href="/new?category=bsc", icon="file-text",
             text="AI reads and checks every lecture page by default. The B.Sc. template is fixed; wording, examples and order follow the uploaded lecture. No transcription checkbox is needed. Uses PW AI credit and Google sign-in."),
        dict(title="Review the lecture content", href="/runs", icon="shield",
             text="Formulas and diagrams retain their original source material. Review handwriting and symbols against the lecture. Retrying a failed run reuses its checked AI pages when the source and prompt match."),
    ]),
    dict(id="2026-10-30-bsc-reference-repair", title="B.Sc.: rebuild the reference layout", steps=[
        dict(title="Original lecture to reference-style notes", href="/new?category=bsc", icon="file-text",
             text="Text highlights and inline formulas no longer turn a whole page into an old-layout screenshot. Definitions and feature lists are framed in the reference style while keeping the source wording."),
        dict(title="Scanned lecture transcription", href="/new?category=bsc", icon="shield",
             text="Enable PW AI transcription to convert scanned or complex lecture pages into typed content. It uses credit, checks each page separately and requires source review. Upload the original lecture, not an incomplete earlier output."),
    ]),
    dict(id="2026-10-30-bsc-source", title="B.Sc.: preserve the lecture content", steps=[
        dict(title="Original wording and order", href="/new?category=bsc", icon="file-text",
             text="B.Sc. notes now preserve the lecture's wording and order by default. Original formulas, tables and diagrams are retained, with no AI rewriting or AI cost."),
        dict(title="Content checked before delivery", href="/new?category=bsc", icon="shield",
             text="Every source item is checked for changes, loss and order. Scanned or complex pages stay as original excerpts and need review. Upload compiled lecture PDFs, not LaTeX code printed as a PDF."),
    ]),
    *([dict(id="2026-10-28-" + EDITION, title="A smaller NoteCraft", steps=[
        dict(title="A smaller download", href="/new", icon="file-text",
             text="This edition includes hand-drawn and B.Sc. typeset notes, Sheet automation and Notes check."),
        dict(title="Engines in this edition", href="/settings/system", icon="info",
             text=" and ".join(OMITTED) + " are not in this installation. Updates stay with this edition."),
    ])] if OMITTED else []),
    dict(id="2026-10-26-bsc-typeset", title="B.Sc. typeset notes", steps=[
        dict(title="A new category: B.Sc.", href="/new?category=bsc", icon="plus",
             text="Choose B.Sc. on New notes, pick the subject and add lecture PDFs. The notes come in the B.Sc. "
                  "Wallah layout: numbered sections, coloured boxes, tables and Key Takeaways."),
        dict(title="Checked and illustrated", href="/new?category=bsc", icon="shield",
             text="PW AI checks the notes against the lecture before the PDF is drawn, and draws up to six labelled "
                  "figures with their spelling checked. Each run keeps a quality report."),
        dict(title="Rules in plain sentences", href="/settings/categories", icon="book",
             text="Edit the B.Sc. rules for every subject or for one subject in Settings → Categories, as for any "
                  "other category."),
    ]),
    dict(id="2026-10-23-gujarati-review", title="Cleaner Gujarati notes", steps=[
        dict(title="Chapters follow the source", href="/new", icon="book",
             text="Gujarati notes now check chapter order, repeated sections and terminology against the lecture. Unique source details stay together."),
        dict(title="Clearer numbers and page breaks", href="/runs", icon="layers",
             text="Prose numbers match the text size, minus signs are centred, ordinary table rows stay together and continued glossary boxes have one heading."),
    ]),
    dict(id="2026-10-14-gujarati-formulas", title="Readable Gujarati formulas", steps=[
        dict(title="Words inside fractions and equations", href="/automation", icon="sheet",
             text="Gujarati word labels in formulas now render as complete, readable words, with fraction bars and operators preserved."),
    ]),
    dict(id="2026-10-14-gujarati-sheets", title="Gujarati in Sheet automation", steps=[
        dict(title="Gujarati output for sheet rows", href="/automation", icon="sheet",
             text="Gujarati is detected automatically from Gujarat/Gujarati batch names or readable Gujarati text in the lecture PDF."),
        dict(title="Gujarati fonts and quality checks", href="/automation", icon="shield",
             text="Sheet runs use the same Gujarati prompts, fonts and quality checks as New notes."),
    ]),
    dict(id="2026-10-14-pdf-chips", title="PDF attachments in sheet automation", steps=[
        dict(title="Use Drive PDF chips", href="/automation", icon="sheet",
             text="Catalog sheets now read the Drive link behind an attached PDF's filename. Plain PDF links and linked text also work."),
        dict(title="Check before running", href="/automation", icon="shield",
             text="Use Try it first to inspect the ready rows before starting a run."),
    ]),
    dict(id="2026-10-12-engine-sync", title="Current Short Notes and UPSC updates", steps=[
        dict(title="Chemistry and notation repairs", href="/new", icon="plus",
             text="Hand-drawn notes use the current chemistry, percentage and temperature repairs and quality checks."),
        dict(title="Use an existing Drive transcript", href="/new?category=upsc", icon="video",
             text="Open More options and paste the full Drive transcript when it cannot be read automatically. The notes use it directly and skip audio extraction."),
    ]),
    dict(id="2026-10-09-gujarati", title="Gujarati Short Notes and automation quality", steps=[
        dict(title="Notes in Gujarati", href="/new?category=foundation&type=concise_handdrawn", icon="plus",
             text="Choose Gujarati (ગુજરાતી) to make concise notes in Gujarati using the Short Notes layout."),
        dict(title="Gujarati letters render correctly", href="/new", icon="book",
             text="Gujarati notes include a Gujarati font and text shaping for vowel signs and combined letters."),
        dict(title="The automation checks", href="/new", icon="shield",
             text="Manual hand-drawn notes now use the sheet automation's style, source reviews and final PDF checks by default."),
        dict(title="Inspect the result", href="/runs", icon="layers",
             text="Open a finished run to download its notes and quality report. Checks that need attention are shown clearly."),
    ]),
    dict(id="2026-10-08-engine-sync", title="Current engines and automatic updates", steps=[
        dict(title="Current Short Notes engine", href="/new", icon="plus",
             text="Hand-drawn notes now use the current Short Notes prompts, quality checks and PDF renderer."),
        dict(title="Current UPSC engine", href="/new?category=upsc", icon="video",
             text="UPSC notes use the current lecture processing, Word layout, PDF export and practice code."),
        dict(title="Keep working during updates", href="/settings/system#updates", icon="download",
             text="Automatic updates are on. New versions download and are checked in the background."),
        dict(title="Install when ready", href="/settings/system#updates", icon="layers",
             text="The install pop-up appears after the download finishes. Install now or ask for a reminder in ten minutes."),
        dict(title="Your queue waits during installation", href="/queue", icon="shield",
             text="Installation waits for active work to finish. Your notes and saved settings stay in place."),
        dict(title="Your existing sign-in", href="/settings", icon="sparkles",
             text="NoteCraft keeps using your PW Google sign-in and the team's update access. A gateway budget failure is shown clearly."),
    ]),
    dict(id="2026-10-04-notecraft", title="Welcome to NoteCraft", steps=[
        dict(title="All your note apps in one place", href="/", icon="sparkles",
             text="Hand-drawn notes, UPSC notes, PW Books notes, practice sets and notes checks: one app, "
                  "the same notes your old apps make."),
        dict(title="New notes", href="/new", icon="plus",
             text="Pick the category and the kind of notes, add the lecture (PDFs, a PowerPoint or a class "
                  "recording link) and press Make notes."),
        dict(title="UPSC notes", href="/new?category=upsc", icon="video",
             text="Paste a class recording link and add the slides if there are any: daily class notes, simple, "
                  "Mains or Prelims notes, with the error report."),
        dict(title="Practice", href="/practice", icon="target",
             text="Mains practice questions and model answers, and DPP sets from the question bank, made from "
                  "finished UPSC notes (also the old app's)."),
        dict(title="PW Books handwritten notes", href="/new?category=neet_jee&type=pw_books_handwritten", icon="book",
             text="Under NEET-JEE: a lecture PDF or PowerPoint becomes PW Books handwritten-style notes."),
        dict(title="Check notes", href="/check", icon="shield",
             text="An error report for any finished notes: press Check these notes on a run, or drop a file."),
        dict(title="Smart Queue and updates", href="/queue", icon="layers",
             text="Everything waits its turn in the Smart Queue. When a new version is released, a blue Update "
                  "button appears beside Smart Queue."),
    ]),
]


def _load() -> dict:
    try:
        value = json.loads(db.get_setting(STATE, "") or "{}")
    except ValueError:
        value = {}
    return value if isinstance(value, dict) else {}


def _save(value: dict) -> None:
    db.set_setting(STATE, json.dumps(value))


def current() -> dict | None:
    return TOURS[0] if TOURS else None


def state(mark: bool = True) -> dict:
    """What the page needs on load: the tour to show now, or none.

    mark: count this as one showing (once per start)."""
    tour = current()
    if not tour:
        return {"show": False}
    saved = _load()
    entry = saved.get(tour["id"]) or {}
    shown = int(entry.get("shown") or 0)
    boots = list(entry.get("boots") or [])
    show = not entry.get("done") and (BOOT in boots or shown < SHOWINGS)
    if show and mark and BOOT not in boots:
        entry.update(shown=shown + 1, boots=(boots + [BOOT])[-SHOWINGS:], at=time.time())
        saved[tour["id"]] = entry
        _save(saved)
    return {"show": show, "id": tour["id"], "title": tour["title"], "steps": tour["steps"],
            "last": bool(show and int(entry.get("shown") or 0) >= SHOWINGS)}


def finish(tour_id: str, done: bool = True) -> None:
    """'Got it' (done) ends the tour for good; closing it lets it come back once more."""
    saved = _load()
    entry = saved.get(tour_id) or {}
    if done:
        entry.update(done=True, at=time.time())
    else:
        entry["closed"] = time.time()
    saved[tour_id] = entry
    _save(saved)
