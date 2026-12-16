# Note Studio — Handoff (newest first)

## NoteCraft 2026.12.16.x: fractions in their place on every maths line, a root over a group, a folder link in the answer-copy sheet — 16 December 2026

The user: "yes fix the fraction overlap in row 47 and run for the rest new added". 30 rows (68-97) had been added to
the "Answer copy" sheet.

**Why row 47's fractions printed over the words (the copy Google prints).** Each fraction picture floats at a tab
stop the writer works out from its own text widths. `text_width.CAMBRIA_MATH` had ∫ at 450 (Google prints it at
587), √ at 600 (658), and the Greek letters, ℝ, ∥, ≪ ≫ ⇌ a little narrow. On "∫ (log x)²/x dx = ∫ t² dt = …" the
text ran 0.05 pt past the first stop, its tab jumped to the next stop, and every picture after it printed over the
wrong words (rows 33, 35, 37, 38, 44, 47 had it). The widths are now measured from the copies Google printed on
15 Dec (`scratchpad/r47/measure.py`: every character's advance, the last character of each font piece too).
- `docx_writer.TAB_SLACK` (1.5 % of the text since the last stop) is added to the room before each picture, in
  the line packing (`google_line.width_of`) and in the line itself, so a width a little off never runs past a stop.
- `AFTER_FORMULA_PT` 0.6 -> 1.5: "π/4)" printed the bracket against the 4.
- `INLINE_SHRINK` 0.9: a fraction a little too tall for a line (d²y/dx², 19.3 pt) is drawn 90 % in the line, not
  on lines of its own with the sentence running on under it.
- `_Writer.below`: `google_display` records how far a whole-line formula reaches into the next line;
  `google_text_line` starts a line one ruled line lower when its picture would reach into it (Q.6).
- `model._root_groups`: "√{b_{xy} · b_{yx}}" written in the text (with tagged fractions inside) is one
  `\sqrt{…}` picture (Q.12 printed the braces).

**Folder link (row 87).** The paper cell linked a Drive folder ("Hindi_Elective_2026") holding the paper PDF and
"…_Complete_AnswersBook.docx". `answer_sheet.read` keeps `paper_folder` when the cell has no file link;
`sheet_rows` -> `from_folder`: the file named for answers/solutions/key/marking scheme is the key, the one other
PDF/Word/Google Doc the paper; anything else leaves the row unlinked. Row 82 has only its task code (nothing to make).

**Also (2026.12.16.2, found on the remade and new rows).**
- `docx_writer._MARKED_LETTER` takes Greek letters: "τ⃗" printed its arrow beside τ, wider than counted, and row 33's
  "p⃗ × E⃗ = 0" moved onto the wrong words. It is now a small picture like "p⃗".
- `_SUB_LETTER` / `_SUP_LETTER`: "Cₚ", "aₙ", "xⁿ" printed an empty box (Google's Calibri and Cambria Math lack those
  letters; rows 83, 89). `google_text` and `google_atoms.add_text` set them as small letters, as "x_1".
- `checks._choices`: a choice question whose solutions answer one choice only ("any one passage", row 87) is not
  reported; the copy prints what the file has. With no solutions file, or when they answer the OR too, it still is.

**Also (2026.12.16.3).** The user, mid-turn: "if diagram is needed then use ai to generate the diagram", then
"and re edit them".
- `figures.asked_drawings(copy, paper)` (run after `checks.tidy` when diagrams are drawn): a question, or its OR
  side, whose reading says `asks_diagram` and whose answer shows no figure gets a figure with `new_drawing` and
  `asked` set, its description taken from the question and the answer's lines about a diagram, placed after the
  first of those lines. `_make` draws an `asked` figure even when the copy is formatted from the file. The run page
  lists "Diagrams the questions ask for". A diagram the file has always wins.
- `typed._ANSWER_LINE`: "ANSWER: …" / "FINAL ANSWER: …" on the answer's own line marks the question solved
  ("Verified Solutions" files, rows 68, 71, 76, had 0 solved questions, so their framed diagrams were never
  taken).
- 2026.12.16.4: `figures.ASKED_CHECK` / `ASKED_DRAW` (`ASKED_VERSION` in its identity). Row 41's histogram was
  refused 4 times (₹17): the check said "exactly these labels: (no labels)", so the drawing without axis labels
  and then the one with them were both unfit. An asked drawing is now checked for the names, units and values
  its description gives and asked to show them; offline it passed at the first try (₹1.71).
- 2026.12.16.5: `answer_sheet._same_paper`. Row 87 (paper cell = a Drive folder) was made and saved in Drive,
  but `mark` refused its links ("row 87 no longer links the same question paper"): the run keeps the paper file
  found in the folder, while the row read again has only the folder. A folder row is now compared by the paper
  its folder holds now; a folder that holds another paper is still never written over.
- `figures` imports `answer.number_key` at the top: imported inside the function it re-bound the package's
  `answer` attribute under the tests' stand-ins.

**Checked.** Row 47 rebuilt offline from its saved reading and printed through Google: every page clean,
`scratchpad/r47/overlap_scan.py` (a formula picture over a character of its line) finds none; the old copies of
rows 33, 35, 37, 38, 44, 47 have them and are made again on this version.

## NoteCraft 2026.12.15.9: a diagram in every part, OR choices printed as "(b) [OR]", whole numbers and fractions, and a Problem column that lists only what to fix — 15 December 2026

The user, after the sheet's 38 rows were made again: "if it was fixed then why in sheet there is still problem
is shown", then "yes clean the sheet and fix the wrong rows". 40 rows said "Done, needs a look". 25 of them had
been made on older versions (their notes were stale), most notes were about marks the file itself never prints,
and a few were real faults in the copy.

**Real faults found (each checked against the file, no AI).**
- Card files ("Complete Explanations & Answers": every part in its own box, "Question 3 (iii)") read by PW AI
  as one question per part lost the diagram drawn inside a part: rows 4, 5, 6, 30, 31, 32, 41, 42, 45.
  `typed.questions` now records which part each framed diagram sits in (`figure_parts`: the label's part, or the
  part a "(c) …" line opens; none when another question's heading lies between) and the last text line before
  it; `_part_figures` gives it to that part's answer when the reading gave none. A stroked card that holds a
  label is searched for an inner panel too (row 6 Q.1(d)). `pictures._held` still keeps each picture once.
- Numbers cut by the step pattern: "0.6990" printed as "6990" (row 36), "3) = 0" (37), "0.5 mol" (32),
  "34.5 = 30" (38), "1.390" (40). `exact._STEP` no longer takes a number that goes on as a step, and a wrapped
  line is joined back to its line (`_GOES_ON`, `_wrapped`).
- Maths: "\text…" eaten by JSON ("extpi", row 41) is mended (`model.printable`, `typeset.ai.latex_escapes`), a
  raw `[[MATH_INLINE:` tag is never printed (`model.mended_tags`), and text-mode symbols print as symbols
  (`docx_writer.KIT_SYMBOLS`). `typed._fractions` takes the whole line over and under the bar, with its scripts
  (rows 37 Q.4, 46 Q.20, 47).
- Row 55: the file prints OR choices as "(b) [OR]" under "28. (a)"; the reading had none of Q.21, 28, 30-33's
  OR answers. `typed._numbered_or` takes them from the file.
- Row 63: the file labels Q.2.(i) as just "2". `paper.first_part_named` renames a bare number read beside its own
  parts to the one part the key answers and the paper lacks, and drops the bare number's mixed answer.

**False alarms removed.**
- `answer_sheet.problems` leaves "Marks" and "Part marks" notes out of the row (they stay on the run page and in
  the report): the copy prints no marks label for a part the file gives none.
- `final_check._no_bad_glyph`: a "missing glyph" PW AI reports on a page whose text has no bad character is not
  kept (rows 57 and 60: an ordinary hyphen).
- `coverage.free_check` checks only the solution's words (never the question words PW AI guesses for a
  solutions-only file, row 4), skips answers that hold the file's pictures (row 16's map key), and allows words
  glued in the file (row 30).
- `checks.py`: "(A) I." and "1." parts are found; a choice the solutions file answers is enough (PW AI must
  still answer every part); a diagram the file itself never draws (`file_draws` False) is not reported lost.

**Tests.** New in test_answer_typed (part diagrams, OR from "(b) [OR]", whole fractions), test_answer_checks,
test_answer_sheet (marks notes stay out of the row), test_answer_paper (`first_part_named`), test_answer_quality
(free check, glyph), test_answer_model and test_answer_docx (maths printing). 309 answer tests pass.

**Built and installed 2026.12.15.9** (guards clean: nothing lost, no original touched, drift clean). The 16
flagged rows not remade (3, 9, 10, 11, 17, 18, 21, 22, 26, 29, 33, 39, 43, 44, 52, 66) had only marks notes:
their Status was rewritten to "Done" from their saved reports with `answer_sheet.problems` (free; every
question checked as printed in order in rows 29, 33, 39 and 44). The 27 wrong rows were pressed Try again.

**Found on the remake, fixed in 2026.12.15.10.** Try again reused two saved checks made by the old version:
- `final_check._identity` matched a saved review on the copy's words only. Today's maths fixes change how the
  same words print, so row 41's old review ("extpi", a raw tag) was reported for a Word file that no longer has
  them. The identity now holds the printed pages' text too: a copy that prints differently is checked again
  (about ₹2), one that prints the same is still reused.
- `coverage.ensure` reused a saved free check (row 4's old notes on question words the copy never prints). A
  saved check that the app made from the file's text is now made again (it costs nothing); a PW AI review is
  still reused.

**Also in 2026.12.15.10, from the remade rows' findings (each checked on the file or a test print).**
- `model._SUB/_SUP`: a script may hold one script of its own (`E°_{Sn^{2+}/Sn}` printed raw in row 36;
  `e^{-sin^{-1} y}` in row 37); the inner script's characters print inside the outer one.
- `model.math_markup`: "16⅔ m / 16.67 m" is no fraction: a one-letter top right after a number (or a maths
  piece) with a spaced slash is a quantity's unit (row 38).
- `docx_writer._ROOT_SIGN` in `for_mathtext` and `prepare_latex`: a typed "√" inside a formula is drawn as
  `\sqrt`. Drawn with the typed sign, "50/√3" was too deep for a line of text, so the copy Google prints set it
  large on a line of its own (rows 29, 35, 37, 38, 39, 44; confirmed with a test print through Google).
- `typed._other_letters` / `_other_fractions`: a part is taken from the file's own lines (when the file's lines
  are not rough) where the reading uses a Greek letter the file never prints there (row 46: f(2θ/3) for
  f(2π/3)), or a fraction the file prints otherwise while the words agree (row 37 Q.4: an older reading's
  broken "ex over x2"; row 39 Q.6: "OA = OB" read into 70°/2). The same maths written two ways (√ or \sqrt, ×
  or \times, ° or ^\circ, î or \hat\imath) counts as the same; a free survey of the sheet's 66 runs found 3
  parts, all real faults.
- `engines/answers.py`: `first_part_named` runs before the file check too, so PW AI checks the reading as the
  copy prints it (row 63's note on "2" merging 2.(i) and 2.(ii)).
- `checks._parts`: two parts printed as the question's two choices, "Main: …" and "OR: …", are both answered
  (row 54's Q.10 I and II).

**2026.12.15.11, from the .10 remake (16 rows: 13 clean, 34, 41 and 47 still flagged).**
- `docx_writer.for_mathtext`: text-mode symbols (`\textpi`, `\textsum`, `\textsurd` …) are drawn as their
  characters; matplotlib read `\text{\textpi}` as a tab and "extpi" in the formula pictures (row 41; the
  Word equations were already right).
- `model`: `E°_{Ag^+/Ag}` prints "Ag+/Ag" (a sign after the inner caret); "E_cell", "K_sp", "v_max" (a
  one-letter quantity) take the whole short word as subscript; "3d^54s^1" is 3d⁵ 4s¹ (an orbital's electrons,
  then the next shell's number); `math_markup` leaves a power inside a "_{…}" script to the script, so an
  answer line's "d_{x^2−y^2}" no longer prints its braces (row 34).
- A free scan of the saved answers of all 66 rows found these in rows 5, 30, 31, 33, 34, 35, 41, 43 and 46:
  they were made again on .11.

**2026.12.15.12, from the .11 remake (9 rows: 8 clean, row 35 flagged).**
- `docx_writer.lines_above`: the space above a line whose formulas float as pictures is written as empty
  ruled lines (kept with the line). At the top of a page Google drops a paragraph's space above for its text
  but not for its floating pictures, so an "OR:" answer line printed its fractions a line below its text
  (rows 35, 44, 47; found by a free scan of every row's PDF, `scratchpad/sheet_run/or_top_scan.py`).
- `model._MATH_BASE`: a number grouped by commas, Indian or western, is one side of its fraction ("99,994 /
  1,00,000" printed 99, then 994 over 1, then ,00,000; row 35).

**Still open.** In the copy Google prints, a long maths line with an integral sign and several fractions can
print a fraction out of place or over a sign (rows 37 Q.14, 47 Q.1); d²y/dx² is too tall for a line of text
and takes a line of its own (row 47). Test prints show it only on some lines (the en dash, θ and a plain "−"
lines print right), so the cause is not found yet. Scratch test: `scratchpad/sheet_run/root_frac.py "<line>"`.

## NoteCraft 2026.12.15.8: no page heading inside an answer, the team's other file layouts, and the whole "Answer copy" sheet run 3 at a time (all 66 rows made, the faulty ones made again) — 15 December 2026

A team member on the Science copy (WhatsApp, Q.14): "baaki sab sahi h bas ye beech m paper code vagera likha aa
gya h": the line "SECTION — B (SOLUTION KEY) Code No. 31/1/1" was printed inside Q.14's answer. The user: "there
is one correction and then start runing it from the sheet … if possible then run 3 note at a time and set it
default". Three at a time was already the default (`job_queue.AT_ONCE_DEFAULT = 3`, nothing stored over it).

**The fault.** `typed.py` took the heading printed at the top of the next page as the last ANSWER line of the
question before it (Section C's heading sat in Q.24 the same way), and `typed.complete` put that in place of
the reading's answer.

**What changed (all in `note_studio/answers` and `engines/answers.py`; no engine copy touched).**
- `paper.py`: `running_line`, `section_heading`, `_answer_lines`: a section heading, a paper-code line or
  "Page 3 of 13" is no line of an answer; `normalise_key` drops them from PW AI's answers too.
- `typed.py`, after a free survey of the 66 files the team had put in the sheet (their layouts differ):
  - `_mark_running`: a line is also a running line when the same words (numbers aside) sit at the same height in
    the top or bottom tenth of 3 or more pages (footers such as "… Q.P. Code 30/1/1 • Complete Explanations &
    Answers", multi-row section banners). A section heading ends the question before it.
  - Labels as the files print them: "Question 1 (a)", "Question 1 (a) & 1 (b)", "Question 6 (c) & Question 7 (a)",
    "Question 22 OR", "Question 22 (B) OR", "Question 1 (Main & OR)". Parts of one number are one question with
    "(a)" lines; an OR label fills the OR part.
  - `rough` / `mixed`: stacked maths, matrices and tables come out of a PDF in pieces. Such a part is not taken
    from the file; where the reading is short of it by a quarter, the question goes back to PW AI
    (`done["unread"]` -> `coverage.ensure(also=…)`).
  - A reading numbered by part ("1 (a)", "10 (a) & 10 (b)") is matched to the file's "Question 1" by base number
    (`typed._base`, `coverage.base_number`): run 36 had printed five questions twice and re-read 11 pages.
  - `_own_words`: question or part text the file does not print is blanked (PW AI writes it for a solutions-only
    file, whatever the prompt says). `_without_running`: the file's running lines are taken out of the reading.
- `checks.py` / `paper.check`, **after build .3 (in .4 and later)**: the sheet run marked almost every
  copy "needs a look" for things that are no fault. Now: a file numbered by part ("1(a) & 1(b)", "1(i)(a)",
  "1(क)") has its question numbers; a file that prints no marks at all is advice, not attention; more marks than
  the maximum with no instructions printed (a paper with a choice of questions, answered in full) is advice;
  a part labelled "10 (a)" or "(क)(a)" is found under its letters.

**Builds.** `packaging/build_macos.py --without upsc --zip`, each "Built and import-checked".
- 2026.12.15.1: the first, narrow fix. Not installed (the survey showed the other layouts).
- 2026.12.15.2: installed; rows 2-4 run on it.
- 2026.12.15.3: installed (answered in 4 s; database and categories backed up first, integrity ok; the replaced
  app deleted). `dist/` holds only `NoteCraft_Mac_NoUPSC_2026.12.15.3.zip` (692,131,998 bytes, SHA-256
  4029b478...0115c3b63). The sheet's 66 rows were run on it.
- 2026.12.15.4: installed; rows 37 and 44 made on it (runs 102-104).
- 2026.12.15.5: built, not installed (one more fault was found in row 44's copy while it built).
- 2026.12.15.6: installed (answered in 6 s, backup first, integrity ok, the replaced app deleted); committed as
  79acd9c and pushed. The 38 faulty rows were made again on it.
- 2026.12.15.7: built, not installed (the change below came while it built).
- 2026.12.15.8: **installed** (answered in 3 s, backup first, integrity ok, the replaced app deleted). `dist/` holds
  only `NoteCraft_Mac_NoUPSC_2026.12.15.8.zip` (692,145,540 bytes, SHA-256 248da393...4f91f2). Not published to the
  team folder. Windows has no build of this.

**The sheet run** (Automation → answer copies, Foundation, 3 at a time; the app's own route).
- Rows 2-4 on .2 (runs 34-36); row 4 again and rows 5-67 on .3 (runs 37-100): 15:44 to 16:28, 44 minutes for 64
  copies, about 2 minutes a copy on average.
- First pass: 63 of 66 made. Row 24 "could not be answered" (PW AI failed twice on one part): made by Try again
  (run 101). Rows 37 and 44: "the Word file could not be made".
- The user, during the run: "some are not generate so do it for that". Rows 37 and 44 were made on .4 and again
  on .6 (runs 105, 106) after the two faults below. **All 66 rows have a Word file and a PDF link.** Sheet:
  Done 6, "Done, needs a look" 60 (on .3 mostly for the false alarms above; a row made again on .6 is marked only
  for what is real).
- Cost: INR 610.70 for the 73 runs 34-106 (`runs.cost_inr`), plus INR 3.23 for two readings I made by script to
  find why Q.18 and Q.19 of row 37 were not read. A hedged second asking is charged late (it is in the totals).
- The team added a "Task code" column in A; the app finds its columns by header, so nothing shifted.

**Faults found in the copies while the run was watched, all fixed in .6** (all in `note_studio/answers`,
`engines/answers.py`):
- **Rows 37, 44 did not finish**: the source PDF prints a glyph with no letter behind it (an empty box); it reads
  as NUL and python-docx refused it. `model.printable` / `printable_all`, used in `paper._string`,
  `sources._read_pdf`, `typed._page_rows` and `docx_writer.build`.
- **Pictures of the file left out** (24 rows): PW AI's reading does not point at them. `pictures.py` (new):
  `keep(paper, key, sources)` ties every picture of a PDF or Word file that no answer holds to the solution it sits
  in (label above it, two-column order, "(or)" labels, logos and watermarks left out) with the line it follows
  (`exact.FIRST`: it opens the answer). `answer._file_pictures` prints every key picture the answer left out.
- **A question's whole box printed as a figure** (the "Complete Explanations & Answers" layout, 18 of 46 PDFs):
  `typed._page_rows` took the bordered card as a framed diagram, so the label inside it was not seen and the card
  went to the question before. Now a frame holding "Question N" / EXPLANATION / ANSWER is a card (`_CARD`), the
  bordered panel inside it is the diagram (typed symbols too), and a diagram above the explanation opens the
  answer. `typed._own_figures`: a reading saved before this (Try again reuses it) loses a figure box that holds a
  card heading, and a diagram the file frames in another question.
- **Questions out of order** (Q.30 printed last, Q.18 after Q.21): `paper.in_order`, called after the coverage
  step: a few questions read out of place go back between their neighbours, with their section. Left alone:
  numbers that restart per section, lettered numbers, a file that prints them in that order (pages).
- **Row 37: Q.18 and Q.19 never read**, also on Try again: asked for pages 6-9 and "only questions 12, 18, 19, 21"
  in one go, PW AI gives back Q.12 only (reproduced by script); asked for Q.18 and Q.19 on their own pages it gives
  both. `coverage._repair` now asks each page on its own, only for the questions that start on it
  (`ONE_BY_ONE = 10` pages; more: the 4-page groups as before); `paper.read_groups(numbers={group: [..]})`.
  `engines/answers.py` runs `typed.complete` once more after a repair, so a question read again gets the file's
  diagram (Q.18's semicircle).
- `whats_new.TOURS[0]` ("Answer copies: every picture kept, no page headings", 3 steps) and the "/new" guide.

**Tests and gates.** 858 passed, 21 skipped (new: `tests/test_answer_pictures.py`, card / saved-figure tests in
`test_answer_typed.py`, `in_order` tests in `test_answer_paper.py`, page-by-page re-read in
`test_answer_quality.py`). `data_guard` compare `_build/before_install_20261215_1.json` →
`after_install_20261215_6.json`: nothing lost, no original touched (new: runs 34-106 and the backups). `drift
--project .`: the known STOP (the originals are not on this Mac, every engine file counts as added; changed: 0;
no git change under `engines/`).

**The 38 faulty rows made again** (the user: "yes fixx it again and then paste that"; Try again on each row's
last run through the app, 3 at a time, on .6; runs 107-145). Each copy replaced its Drive files, so the links in
the sheet stayed the same.
- Pictures left out (rows 3, 7, 12, 15, 23, 24, 25, 27, 48-51, 54-59, 61, 63-67): every copy now has the file's
  pictures, in the answer the file prints them in (looked at: rows 7, 23).
- Card layout / order (rows 28-31, 33, 35, 36, 38-42, 45, 47): every copy has every question number its file
  prints, in order (row 38: 14 of 14, was 12; row 39: 1-14 in order, was 7, 8, 10 last; row 45: 3 (i), 6 (i) in
  place).
- Most took 16-80 s and INR 0-5 (the saved reading reused). Rows 51, 54 and 42 had a clean ("Done") earlier run, and
  `answer_service.reuse` reuses only a failed or flagged run, so they were read again from scratch: row 54 took 6
  minutes, INR 33.27 (PW AI's whole-file reading hung for 4 minutes).
- **Row 24 hung** in `answer._verified`: its file has explanations and no final answer lines, so PW AI writes its
  18 answers; they differed from the file's words, so PW AI was asked again, 6 at a time, one group after another,
  each asking waiting up to 4.5 minutes - over 25 minutes, INR 65.13 (not shown on the stopped run's page), and what
  still differed is printed from the file anyway. **Fixed in .8**: a changed answer is printed from the file at once
  (`exact.from_key`), no second asking ("AI once, then format"). Run 112 ended when NoteCraft was quit for the
  install; Try again (run 145): 35 s, INR 2.15, 18 questions, 4 diagrams, nothing to look at.
- **False alarms fixed in .8**: `paper._numbering` reads "1.1", "1.I", "1.(v)" as question 1 (rows 49, 50, 58, 63
  "Question 1 was not found"); `checks._labels_found` counts a part answered on a line that opens "II." (row 54).
  Rows 49, 50, 54, 63 made again on .8 (runs 146-149, INR 0, reused): 49 and 50 clean.
- The "missing glyph" the final check reports beside a hyphen (rows 50, 57, 60) is the checker's mistake: the PDF
  prints "high-value" correctly (looked at, run 122 page 9).
- Cost: INR 114.01 recorded for runs 107-149 + INR 65.13 of the stopped run 112 = INR 179.14. Today in all
  (runs 34-149): INR 789.84.
- Sheet: all 66 rows have a Word file and a PDF link; Status "Done" 26, "Done, needs a look" 40.

**Open.**
- What the 40 "needs a look" rows show is mostly no fault: marks the file does not print, a label style the part
  check does not know yet ("(A) I", row 54), PW AI's final check. Real ones: row 63's file labels 2.(i) as "2";
  row 55 (Social Science 2026) has Q.30's OR part and Q.28 (b) missing and 72 of 80 marks; row 45 (run 139) read
  2 of 40 marks.
- Maths set in stacked fractions still prints broken in places in Class 12 Maths copies (rows 35, 37, 41, 44, 46,
  47: the final check names the pages). Not fixed.
- `answer_service.reuse` does not reuse a clean run's reading on Try again (rows 42, 51, 54 paid a new reading).
- Board names in the sheet as typed: "ICS" in rows 21, 22, 26 (a Drive folder "ICS" was made), and "ICSE" for
  Class 12 papers that are ISC.
- The .8 zip is not in the team folder; Windows has no build.

**Gates (.8).** 858 passed, 21 skipped. `data_guard` compare `_build/before_install_20261215_8.json` →
`after_install_20261215_8.json`: nothing lost, no original touched. Drift: the known STOP, 0 engine files changed.

## NoteCraft 2026.12.14.3: a solved file becomes an answer copy in about two minutes (read once, formatted by the app, completed from the typed file) — 14 December 2026

The user uploaded the same 13-page solved PDF again (run 32, on 2026.12.14.2) and watched it for over twenty
minutes: "why it taking so much time in formating content is already there you have to just formati it in cpy
style", "my short note making process is more fast than this", "i need full qualified copy just in few minute",
"what ever content is availbe just made it". Run 32 was stopped at the user's word ("stop the running procees"):
an answer copy has no stop button, so NoteCraft was asked to quit.

**Why run 32 was slow (its own log).**
- 21:06-21:07 the whole file was read once, all 30 solutions (1 min 40 s, INR 5.85). Everything was in hand.
- Then the 2026.12.14.2 steps: a PW AI check of that reading flagged 12 of 13 pages; those pages were read again
  (11 min; one group sat unanswered for 4.5 min, twice); PW AI wrote the 30 answers again in 4 parts (one part
  INR 24.20), then was asked again for 22 answers it had reworded.
- Concise notes ask PW AI once and draw the PDF themselves. The answer copy now has that shape.

**What changed (all in `note_studio/answers` and `engines/answers.py`; no engine copy touched).**
- `exact.formatted` + `answer.write`: a question the file solves is set in the copy style by the app, from the
  file's own lines, with no PW AI call. The dot, number or label a line is printed with decides its block
  (subhead, bullet with bold label, step, equation). "Main:" / "OR:" are printed once. PW AI writes only an
  answer the file does not have.
- New `answers/typed.py`: a typed PDF read from the file itself (0.08 s for 13 pages): lines with subscripts and
  superscripts (span size and baseline), printed fractions (a short rule with words above and below becomes
  `\frac`), dotted lines (vector bullets), each question's main part, OR part and ANSWER box, and framed
  diagrams (a bordered box with line work, or a placed picture) cut closely and placed after the line the file
  prints above them. `typed.complete` puts back whatever the reading left out: a missed question, a missing
  answer, an OR part, a part with over 12% of its words missing, the diagrams, and the board / class / code / year
  the file's name or first page gives. A question paper without EXPLANATION / ANSWER headings is left alone.
- `coverage.free_check`: the reading is compared with the file's own text first (no AI). Words PW AI thinks were
  changed are reported, never read again; only a missing part or question is.
- `paper.py`: the prompt says a solutions-only file has no question text (PW AI had been writing questions from
  the solutions) and names the OR part and its diagrams (`or_figures`); an OR part given as a second item of
  the same number is kept. `read_groups` asks a slow group a second time beside the first (`HEDGE_AFTER`) and
  never waits for a hung asking.
- `engines/answers.py`: `typed.complete` runs right after the reading; PW AI draws no diagram for an answer
  formatted from the file; a "Taken from the file itself" line in the report.

**Two things tried and dropped, with the measurements.**
- Every field of an answer required in the schema: over 4 minutes for 2 pages. Only number and answer are
  required.
- Reading the page groups at the same time first (the user: "do multiple ai call at a time"): 208 s and
  INR 13.41 against 97 s and INR 5.57, and questions 24-28 were lost. Every PW AI call waits 30-60 s whatever
  its size. One reading of the whole file stays first; the groups are the fallback.

**PW AI's reading differs from one asking to the next** (the same file and prompt): complete at 57 s
(INR 4.20), then thin at 21 s (INR 1.30) with Q.1 empty and no board or code. That is why the typed file decides.

**Real runs on the user's file (scratchpad, the project's code, the app's settings).**
- Fresh reading: Word and PDF at 66 s, done at 97 s with the final check; INR 5.57, 2 PW AI calls.
- From the thin reading: 30 questions formatted, 6 diagrams from the file, name
  `CBSE_Class10_Science_31-1-1_2020_Answer_Copy`; Word at 0.8 s, PDF at 11 s, final check done at 29 s.
- The final check caught a real fault on the way (diagram boxes in the wrong order: thin strips), and with the
  close cut it reports two faults that are in the file's own drawings (a clipped "Benzene (C6H" label, a wire
  over "Battery + Key").
- The copies given to the user: `~/Downloads/CBSE_Class10_Science_31-1-1_2020_Answer_Copy_first.*` (before the
  OR parts and diagrams) and `..._Answer_Copy_full.*` (complete).
- Paid while testing: about INR 70 (readings, final checks, and two trial runs that went the slow way).

**Tests.** 839 passed, 21 skipped (829 before), run after the last edit. New: `tests/test_answer_typed.py` (6);
changed: `test_answer_quality.py`, `test_answer_paper.py`, and `test_answer_copy.py` (the What's new order: the
new tour is first). pyflakes clean on the changed files.

**Mac 2026.12.14.3 built and installed (the user: "so fix it").**
- `packaging/build_macos.py --without upsc --zip`: "Built and import-checked"; zip
  `dist/NoteCraft_Mac_NoUPSC_2026.12.14.3.zip` (692,127,066 bytes, SHA-256 537d9416...f67f9e17). Not published.
- Database and categories backed up first (`~/NoteStudio_backups/note_studio-before-install-20261214-221647.db`,
  integrity ok). The app was swapped, answered in 3 s as 2026.12.14.3 (noupsc), signed in; the replaced
  2026.12.14.2 app was deleted.
- **The installed app is 4 lines behind the working tree**: `typed.py` got `done["figures"].append(number)` for
  a whole answer taken from the file after the build. It changes only the count in the report line.

**The proof in the installed app: run 33** ("Try again" on run 32, the user's 13-page file).
- 22:17:14 start; one reading done at 22:18:05 (51 s, INR 4.57); "Taken from the file itself (no AI needed):
  9 OR parts, the diagrams of 6 questions"; 30 questions formatted and 6 diagrams cut in under a second; Word
  and PDF by 22:18:13 (59 s from the start).
- The final check then took 1 min 54 s: PW AI did not answer the first asking for about 90 s and was asked
  again (INR 1.97).
- Complete at 173 s, INR 6.54, 2 PW AI calls. Quality report: passed; all 17 pages inspected, nothing wrong;
  98% of the file's words in the reading; 30 answers compared word for word.
- Q.29's diagram (the mirror of the OR part) is printed above "OR" because the file draws it there.

**Gates.**
- `after_install_20261214_2` -> `before_install_20261214_3`: nothing lost, no original touched; new are run 32's
  files.
- `before_install_20261214_3` -> `after_install_20261214_3`: **the guard prints STOP** for two files gone,
  `note_studio.db-shm` and `note_studio.db-wal`. They are SQLite's working files, folded into the database when
  the app closed for the install. The database's integrity check is ok and it holds all 33 runs; nothing else is
  gone and no original changed.
- Drift `--project .`: the known STOP, changed 0 in all four engines.

**Release items.** `whats_new` tour "2026-12-14-answer-copy-fast"; the /new guide.

**Still open.**
- Not committed or pushed.
- The final check runs after the files are made but before the run says Done, so a slow PW AI answer adds up
  to 2 minutes of waiting. The Word file and PDF could be handed over first.
- A scan (no text layer) still depends on PW AI's reading alone; `typed.py` gives nothing for it.
- A solution with an explanation but no final answer line still goes to PW AI for its Ans line (slow, costly).
- `tidy` joins equation coefficients to formulas ("2 NaCl" -> "2NaCl"); the user has not been asked whether
  that counts as changing the file.
- The 2026.12.14.2 and .3 zips are not in the team folder; Windows needs its own build.

## NoteCraft 2026.12.14.2: answer copies use the concise-notes checks and keep verified solutions word for word; NoteCraft data sheet; answer copies from a sheet — 14 December 2026

The user showed the Windows Runs page ("there are many issue while generating copy") and uploaded run 31 here
(2020 CBSE Class 10 Science 31/1/1, a 13-page solutions PDF). Then:
- "follow each relevent quality which are used in consice note making and also make notecraft data …
  no need to store their pdf but store what the error they are facing", with the data sheet;
- "dont use there own check use the concise note check", "because it was failng write now",
  "all content are already verified so you have to just format them in copy style";
- later: answer copies run from a sheet, with a second sheet and a Drive folder.

**Run 31, what went wrong.**
- The single whole-file PW AI reading of the 13 pages failed twice and returned only Q.1.
- Every check compared against that reading, so the run passed as "complete" with 1 question.
- The answer prompt also reworded the verified solutions and added "Definition:" / "Example:" labels.

**A. Answer copies (engines/answers.py order: paper read → coverage → paper check → answers → tidy/local checks
→ figures → Word → PDF → final check → report).**
- `paper.read`: when the whole-file call fails, the PDF is read 4 pages at a time (`read_groups`, 3 in parallel).
- New `answers/coverage.py`, from concise `source_coverage.py`:
  - the question labels printed in the file are counted (`printed_numbers`);
  - a PW AI review checks every page against the reading;
  - missing questions are read again once from their pages;
  - a copy still missing questions is "attention", never complete;
  - Try again reuses `coverage.json` and does not pay twice.
- New `answers/exact.py`:
  - when the key is solutions or a marking scheme, the prompt says to format the file's words, never change
    them, and add no labels;
  - every such answer is compared word for word;
  - a changed answer is asked again once; if it still differs, it is built straight from the file
    (`from_key`).
- New `answers/final_check.py`, from concise `final_quality.py`:
  - the printed PDF is checked locally and by a PW AI review with the concise blocking kinds;
  - only notation-only edits are accepted, then the copy is printed again;
  - `notation_artifacts`, `chemistry_findings` and `CHEMISTRY_QUALITY_RULES` are imported from
    engines/shortnotes (not edited).
- The old PW AI "Second check" (`checks.review`, check.json) was removed.
- `answer_service.reuse` copies coverage.json, answers-exact.json and final_check.json.

**B. NoteCraft data (`team_record.py`, sheet "Notecraft data" 1lMhpncA…).**
- A background thread (installed app only) scans finished runs and sends new or changed ones as one row each
  to the "Runs" tab. It is nudged by `make_service.finish`.
- Each row holds: key, finished, person, computer, system, version, note type, category, subject, language,
  title, from, result, notes made, cost, minutes, and the problem in run-page words (home path removed).
- No files are sent.
- "People" is formulas: notes made, runs, cost and last run per person, plus a count per result.
- Settings → System shows a "NoteCraft data" card.
- Local table `team_record`.
- Writes go as the team service account first, then the signed-in person.
- On the real sheet:
  - this Mac's 31 runs were sent as prashant.kumar15@pw.live;
  - Sheet1 became Runs, and People was added;
  - a bug found there was fixed: rows inserted under the header made the People formula's range move and took
    the header's bold. Appends now OVERWRITE and the formulas use whole columns.
- The sheet is shared with qbg-studio-bot@sage-tribute-501712-e9.iam.gserviceaccount.com as editor (it already
  was when checked on the user's go). That account read the tabs and header with the build's key, so every
  install can write.

**C. Answer copies from a sheet (`answer_sheet.py`, Sheet automation → "Solved answer copies from a sheet").**
- The user chose:
  - columns Board, Class, Subject, Year, Question paper (Drive link), Solutions / answer key (Drive link, if
    separate), Title, then Status, Word file, PDF, Problem (NoteCraft fills these);
  - folders Board / Class / Subject;
  - the Word file (.docx) itself as the "doc" link.
- How it works:
  - Write the header (empty row 1 only), Check rows (free), Make answer copies.
  - Each row becomes one ordinary Notes-lane answer-copy run, 3 at a time, with `options["sheet"]`.
  - The run downloads its files from Drive at its turn; a Google Doc is exported as .docx.
  - After the copy is made, it uploads the .docx and .pdf under Board / Class / Subject. The folders fall back
    to the paper's own board, class and subject.
  - Uploaded files carry the appProperty `notecraft_paper`, so a copy made again replaces its files and the
    links stay the same.
  - It writes Status, the links and Problem into the row, only while the row links the same paper and never
    over a filled link cell.
- The header was written into the user's sheet "Answer copy" (1RKrC8E2…, Sheet1); the folder is "Anwer copy"
  (1AOXYJqt…).
- No copy has been made from the sheet yet: that is paid.

Tests: test_answer_quality.py (11), test_team_record.py (18), test_answer_sheet.py (16). test_answer_copy,
test_answer_checks and the tour test were changed. Full suite 829 passed, 21 skipped (it was 789 / 21). One run
earlier had a one-off failure in `test_notes_qc_engine` (a queue timing test); it passed alone and on the rerun.

Gates: `data_guard` snapshots `_build/after_answer_concise_checks_20261214.json` and (after C)
`_build/after_answer_sheet_20261214.json`, each compared with `after_install_20261214_1.json`:
- nothing lost, no original touched;
- new: run 31's files; changed: `note_studio.db` and the sheet token;
- drift `--project .`: the known STOP, with 0 engine files changed.

Release items are ready: `whats_new` tour "2026-12-14-answer-copy-checks", and the /new, /automation and
/settings guides.

The user then said "yes share it, build and install and push".

**Mac 2026.12.14.2 built (`--without upsc --zip`) and installed** (21:05). Log: `_build/build_macos_20261214_2.log`.
- The open NoteCraft was the one opened at 11:47 after the morning install; nothing was running or waiting in
  it. It was asked to quit (AppleScript) and closed.
- The database (SQLite backup, integrity ok) and categories were copied to
  `~/NoteStudio_backups/*-before-install-20261214-210529`.
- The new app was moved in, quarantine cleared, and opened. It answered in 3 s as 2026.12.14.2:
  - Settings says "Signed in as prashant.kumar15@pw.live";
  - Sheet automation shows "Solved answer copies from a sheet";
  - Settings → System → NoteCraft data says "Up to date", 31 sent, 0 waiting.
- The replaced 2026.12.14.1 app was deleted. Only `/Applications/NoteCraft.app` remains.
- `dist/NoteCraft_Mac_NoUPSC_2026.12.14.2.zip` (692 MB, SHA-256 96817369…a213) is kept for the team folder.
  It is not published. The Windows PC already showed a 2026.12.14.2 of its own; the file names keep the Mac and
  Windows updates apart.
- Gates `before_install_20261214_2` → `after_install_20261214_2`: nothing lost, no original touched;
  `note_studio.db` changed. Drift: the known STOP, changed 0.

## Answer copy: 16 print issues from a CISCE Class 12 Maths copy fixed; Mac 2026.12.14.1 built and installed — 14 December 2026

The user sent a generated PDF (CISCE Class 12 Mathematics 1226-860, 28 pages) and 3 screenshots: "see what are
the issue is commimng and list it down", then "yes fix all of them". That run was made on the Windows PC, so it
was checked with a test copy modelled on that paper. The test copy was printed the app's way: a temporary Google
Doc in prashant.kumar15@pw.live, exported, then deleted. Then the user said "build and install", "and push".

What was wrong, and what changed:
- **Matrices and determinants printed as "b−c & c−a \ …"** (Q.2, Q.7, Q.15(iv)).
  - New `typeset/latex_blocks.py` splits `\begin{…matrix}`, `cases`, `array` and `aligned` into rows and cells.
  - Word: `docx_writer.build_omath` writes native `m:m` grids inside `m:d` brackets, with `^T` / `^{-1}` after
    a block.
  - Google: `formulas.render` composes the grid itself (`_composed`) and draws the brackets with PIL.
  - Text fallback: "[2, 3; 1, 2]".
  - `model.bare_latex` keeps a whole `\begin…\end` as one formula when it has no tags.
  - `formulas.py` is shared with the B.Sc. notes, so their matrices are now drawn too (before, they were refused
    and printed as text). `test_typeset_notes` was changed to match.
- **The Google copy's lines with formulas** (Q.7 ran off the page; fractions dropped onto lines of their own,
  leaving lines with only "." or ","; the ")" of "(iii)" moved; a rule ran through each formula's middle).
  - `docx_writer.google_line` now breaks these lines itself, using Calibri widths from the new
    `answers/text_width.py`. Those widths were checked against the user's PDF: 0 to 1.8 % wide, never narrow.
  - A small formula floats at a tab stop in its place, on the text's baseline and above the rule (it may sit up
    to 4 pt higher). A formula too tall or too wide gets its own line, and the "." or "," after it goes with it.
  - Each laid-out line is its own paragraph, and only the last keeps with the next, so no keep chains leave big
    gaps at a page's foot.
  - `display_slot`: a whole-line formula's baseline sits 0.3 pt above a rule, so the rule passes between a
    fraction's bar and its denominator.
  - `split_at_relations`: a formula wider than the line is cut at its top-level = ⇒ ≤ … onto more lines.
  - A marker ("Ans.", "1.") before a tall formula prints level with it.
  - `_float` adds the paragraph's space before, because Google measures a float from the top of that space.
    Without it, a formula printed one line too high after a blank rule.
  - Hindi and Sanskrit lines keep the old route (`print_mixed_line`, since their widths are not measured), now
    without keep chains.
- **Accents.** Google drew → ^ ¯ beside the letter (k̂, x̄, a⃗) and over the space after it. These letters are now
  small formula pictures (`picture_maths`, `_MARKED_LETTER`).
- **Fonts.** Google text keeps Calibri. Only characters Google's Calibri lacks (− ≠ ∠ Greek …) go in Cambria
  Math, so nothing falls back to Arial or a Japanese font (`google_text`, also used for maths written as text).
- **Markup** (`model.py`):
  - The part label "(iii)" stays text.
  - `(4 − x)^{1/3}` stays a superscript.
  - `d^2y` was read as d to the power "2y". The cause: "[+-−]" in a regex is a range holding every letter.
  - An interval keeps its "]" (`_MATH` ends at the last "]]").
  - Invisible maths characters (U+2061…) printed as a box; they are removed.
  - "dx" / "dy" count as maths, so `d^2y/dx^2` is one formula.
  - `\mathbb{R}` prints as ℝ, and mathtext gets `\ge` `\le` `\iff` … through `_ALIASES`.
- **Tables:** each column is at least as wide as its longest word ("Total" had broken as "Tota/l").
- **"— OR —"** keeps with the line after it.
- **Gap after a long answer:** an Ans block of 2+ ruled lines has a blank rule before the working (as space before;
  not before a table).

Checked by eye in the Google PDF (scratchpad `cisce/make_copy.py`, 3 pages):
- inline fractions stay in their sentences, on the line;
- the determinant and matrix products print as grids, and the long one is cut at "=";
- "Total" fits;
- vectors and hats sit over their letters;
- ℝ prints.

Limits:
- Formula pictures use mathtext's serif maths font beside Calibri text.
- A fraction inside a line sits up to about 3 pt above the text's baseline, so that the rule never crosses it.
- Word is not on this Mac, so the Word copy's grids were checked only in the XML.

Tests: `test_answer_model.py` +1, `test_answer_docx.py` +6 and 2 changed (the Google layout; the gap after a
2-line answer), `test_typeset_notes.py` 1 changed. Full suite 789 passed, 21 skipped (it was 782 / 21).

Gates:
- `data_guard` snapshot `_build/after_answer_cisce_20261214.json`, compared with `after_install_20261212_2.json`:
  nothing lost, no original touched. Changed: `note_studio.db` and the sheet token.
- Drift `--project .`: the known STOP (the originals are not on this Mac). Changed 0 in all four engines;
  `git status engines/` is clean.

Release: `whats_new` tour "2026-12-14-answer-copy-maths" (matrices and long formulas; maths on the line), the /new
page guide names grids, = line breaks and vector arrows, and `test_answer_copy` checks the tour order. Full suite
again 789 passed, 21 skipped.

**Mac 2026.12.14.1 built (`--without upsc --zip`) and installed** (11:48). Log: `_build/build_macos_20261214_1.log`.
- NoteCraft was not running. Database (SQLite backup, integrity ok) and categories copied to
  `~/NoteStudio_backups/*-before-install-20261214-114710`.
- The new app was moved in, quarantine cleared, and opened. It answered in about 1 s as 2026.12.14.1. Settings
  says "Signed in as prashant.kumar15@pw.live", /new shows the new guide words, and the new tour was shown (and
  closed with "Got it").
- The installed runtime built the test copy: Word has 6 `m:m` grids and no raw LaTeX; the Google copy's XML is
  the same as the project build that was checked by eye.
- The replaced 2026.12.12.1 app was deleted. Only `/Applications/NoteCraft.app` remains.
- `dist/NoteCraft_Mac_NoUPSC_2026.12.14.1.zip` (692 MB, SHA-256 b61d1469…bc2f) is kept for the team folder. Not
  published: other Macs and Windows don't get 2026.12.14.1 until it is put there. Windows needs its own build on
  the Windows PC; then "Try again" on the CISCE run remakes its copy from the saved answers, with no AI cost.
- Gates `before_install_20261214_1` → `after_install_20261214_1`: nothing lost, no original touched; changed
  `note_studio.db` and the sheet token. Drift: the known STOP (the originals are not on this Mac), changed 0.

## Answer copy fixes in NoteCraft 2026.12.12.1 — 12 December 2026

The user sent screenshots of solved answer copies: "there are some issue while generaating solved copy answer see
them and fix the code". Then: "build and install", "and push it to github".

What the screenshots showed, and what changed:
- **Fraction bottoms cut off** (R_A, μ, 1/C₂, the lens formula). Word sets an exact line's baseline 80 % of the
  way down, so a two-line (44 pt) line keeps 8.8 pt below it; a display fraction with subscripts reaches about
  14 pt. `docx_writer.maths_extent` estimates how far each formula reaches (Cambria Math constants over
  equation_kit's parse tree). Word lines with tall maths are now **at least** that many whole ruled lines
  (`lineRule="atLeast"`), so Word grows a line instead of cutting it. Nested fractions get 3 lines. The Google
  print copy sizes each formula picture's lines from the picture itself.
- **Diagram tops cut off** (the Zener circuit's "R_S"). Exact picture slots of ceil(h/22)+1 lines cut large
  pictures, and the 1.4× enlargement made it worse. Word slots are now at least ceil((h + 11 pt)/22) lines. The
  Google copy is unchanged (floats). `figures.crop_pdf` renders WIDEN (25/1000) more of the page and moves a box
  edge out only when ink runs through it and stops within that margin (`_widened`), so a cut label is kept whole
  and the next question's text is not.
- **Raw LaTeX** ("∴ K = \frac{…} \quad \left(\text{or } … \right)"). Only each `\frac` became maths.
  `model.bare_latex` now makes the whole stretch of maths round any command one equation; `\text{or }` stays a
  word, and part labels stay text. Plain maths in answer lines also reads `^(−1)` and bracketed fractions
  (`1/(ωCR)`, `(a + b)/2`), never "(i)/(ii)".
- **XeOF4 drawn with "Xe" twice; a meter bridge left as a box.** `figures` now has two drawing routes: SVG written by
  the text model (kind "figure svg", the "notes" models, drawn with PyMuPDF) and the picture model. Structures,
  circuits, graphs, geometry and ray diagrams try SVG first; biology, apparatus and the rest try the picture
  model first. Each route has two tries, then the other route. The check also checks chemistry (each atom once,
  the right shape), graphs and geometry. `PROMPT_VERSION` is now answer-figures-v2, so Try again redraws AI
  diagrams.
- **7 ICSE Class 10 Maths runs "Did not finish"** (Windows, 11:58–13:56). Their messages are on the Windows PC
  and were not seen. Two likely causes are fixed:
  - `ai.loads` / `latex_escapes`: a single backslash before a LaTeX command inside the JSON answer made it
    unreadable (`\left`), or silently turned `\frac`, `\times`, `\right` into control characters.
  - `answer._asked`: a batch whose answer is cut off or unreadable is asked again in halves, down to one question.
    The answer prompt is unchanged, so the failed runs' saved batches are reused by Try again.
  - Ask the user for a run page's message if one still stops.
- Several screenshots ("Q.30 [3 Marks]") were made by 2026.12.9.x. 2026.12.10.1 had already removed the marks,
  but it still cut fractions and diagrams.

Tests: +11 (`test_answer_checks.py` +3, `test_answer_model.py` +2, `test_answer_docx.py` +1 and the at-least
rules, `test_answer_figures.py` +5, the tour order in `test_answer_copy.py`). Full suite 782 passed, 21 skipped.
Word is not on this Mac, so the Word layout was not checked by eye.

**Mac 2026.12.12.1 built (`--without upsc --zip`) and installed** (19:08). Log: `_build/build_macos_20261212_1.log`.
- NoteCraft was not running.
- Database (SQLite backup) and categories were copied to `~/NoteStudio_backups/*-before-install-20261212-190620`.
- The new app was swapped in by move, quarantine cleared, and opened. It answered in about 2 s as 2026.12.12.1.
  Settings said "Signed in as prashant.kumar15@pw.live", and /new showed the new guide words.
- The installed runtime made a Word copy: the nested fraction at least 1320, others 880, no raw LaTeX left. SVG
  drawing and the JSON repair worked.
- The replaced 2026.12.10.1 app was deleted.
- `dist/NoteCraft_Mac_NoUPSC_2026.12.12.1.zip` (692 MB) was kept for the team folder. Not published: other Macs
  and Windows don't get 2026.12.12.1 until it is put there. Windows needs its own build on the Windows PC.
- Gates `before_install_20261212_1` → `after_install_20261212_2`:
  - compare said STOP for `note_studio.db-wal` / `-shm` "gone". These are SQLite's temporary files: the
    before-snapshot caught a WAL left from the old app's last session, which the new app merged into
    `note_studio.db`.
  - Checked: every table has the same row count as the backup, integrity is ok, and a full `.dump` differs only
    in `update_checked` and `whats_new_state`. Nothing was lost.
  - The sheets token was refreshed. Drift: the known STOP (the originals are not on this Mac), changed 0.

## Solved answer notebooks in NoteCraft 2026.12.10.1 — 10 December 2026

- Question numbers print centred in black. Per-question marks are omitted from the notebook and retained for the run checks. A blank ruled line separates answers and sub-parts. Hindi copies use numbers such as `1(i)`, start directly with the answer, and place the Devanagari headline on the rule.
- Word uses native equations for fractions, limits and powers. The PDF export renders stacked maths on display lines. Supplied diagrams retain their framing, colours and labels. When an identified source diagram cannot be recovered, the run reports it and leaves a labelled box.
- Built the matching macOS edition and installed it as `/Applications/NoteCraft.app`. The running app reported 2026.12.10.1, restored the saved Google sign-in and opened the answer-copy form. The installed runtime generated a Word file with an editable fraction and hidden marks.
- The full NoteCraft suite passed with 771 passed and 21 skipped. Google Docs rendered and printed the synthetic English and Hindi notebooks, including the fractions, limit and framed diagram. Google Docs also imported the native Word equations. Microsoft Word was unavailable for a direct visual check.
- The data check found no losses. The local database and saved Google Sheets token changed during the install and PDF checks. Original engine directories were absent for the drift comparison. The release has no engine copy changes relative to the GitHub branch.

## GitHub update on Windows (answer copies, sheet rows 3 at a time, new PW kit); installer without UPSC, named as QBG One's; 2026.12.9.3 built and installed — 9 December 2026 (22:45)

**What the user asked (Windows PC):**
- "build and install".
- Then: "tell the folder where i have to upload the exe".
- Then: "never add upsc notes part in the installer but dont menstion that on the installer name make installer formate just like qbg one".

**Merged:**
- `main` fast-forwarded `e0c0a6f` → `origin/codex/macos-windows-compatibility` @ `5142028`, 3 commits:
  - pw-app-kit 2026-12-04 in all four engines;
  - Mac launcher reopen;
  - 2026.12.9.2: answer copies, sheet rows 3 at a time, one note from several PDFs.
- The 20 Nov Windows fixes stay uncommitted on top.
  - Backup: `_build/github_update_20261209_local_backup/`.
  - Stash entry "… (before GitHub update 2026-12-09)" kept.
- Conflicts were `HANDOFF.md` (both kept) and `data_guard.py`: the Mac's new-kit reasons, plus the Windows wrapper/test reasons.

**Fixed for the new kit (Windows-only files, all in `ENGINE_COPIES`):**
- The new kit calls `_post(..., retry_network=...)` for big uploads and Mathpix.
  - The 20 Nov timeout wrappers in `shortnotes/sheets_bridge/pw_openai.py` and `pw_books/src/ai_client.py` took 4 arguments, so those calls would raise TypeError.
  - They now pass `*args, **kwargs` on.
  - New tests: `test_the_timeout_wrapper_passes_the_kits_other_arguments_on` (PW Books contract) and `test_the_gpt_timeout_wrapper_passes_the_kits_other_arguments_on` (Short Notes). They fail on the old wrapper with exactly that TypeError.
- The new kit sends all HTTP through `pw_access._http_post`, a pooled session.
  - Tests that faked `requests.post` would have reached the real proxy.
  - The local kit tests now fake `_http_post`.
  - Engine suites ran with `PW_PROXY_BASE_URL=http://127.0.0.1:9`, so nothing could reach the proxy. Because of that, `test_app_name_matches_the_whitelisted_header` fails by design.

**Installer: never UPSC, QBG One's names (the user's standing rule, added to `CLAUDE.md`):**
- `build_installer.py` always adds `upsc` to `--without`.
- `version.setup_name()` gives `NoteCraft_Setup` on Windows for every edition. The Mac keeps `NoteCraft_Mac[_NoUPSC…]`, so installed Macs still find their zips.
- Output, as QBG One's "QBG One.exe" + `QBG_Studio_Setup_<v>.exe`/`.txt`:
  - `NoteCraft.exe` (`OutputBaseFilename={#AppName}`);
  - `NoteCraft_Setup_<v>.exe` and `.txt`.
- `QUICK_START.txt` follows QBG One's layout: `NOTECRAFT <v> - TEAM UPDATE`, WHAT'S NEW (from `--notes`), GET STARTED. It names only what is included, never what is left out.
- Tests updated: `test_noupsc.py` (names and builder run), `test_mac_updates.py` (Windows names). README updated.
- **Old installs** (2026.11.30.3 and earlier No-UPSC builds) look for `NoteCraft_Setup_NoUPSC_NoPWBooks_<v>.exe`. They do not see the new name, so each needs one install by hand with `NoteCraft.exe`.

**Test fix:** `test_audio_notes::test_a_zip_that_cannot_be_used_is_named_in_plain_words` got short `ids`.
- Its ids were the ZIP bytes. pytest puts the id in `PYTEST_CURRENT_TEST`, and today's bytes passed Windows' 32,767-character limit.
- That made 2 errors, and the next test (`test_automation`) failed to set up.

**Tests:**
- NoteCraft (`_build/github_update_20261209_tests_merged.*`): 776 passed, 1 failed, 9 skipped, 3 errors.
  - The 1 failure is Mac-only `…keeps_nothing_old`, as always.
  - The 3 errors are the id limit above. After the fix, audio + automation gave 46 passed.
  - Name tests rerun after the change: all pass except that Mac-only one.
- Engines, offline, GitHub as-is → merged:
  - Short Notes 9 → 4 failed: the 3 known since 20 Nov, plus the address test above.
  - PW Books 29 → 5: the same 5 Google-refresh tests as on 20 Nov.
  - notes_qc 219 passed.

**Build** (`--without pw_books --keep-package --notes "…"`; UPSC added by the builder; log `_build/github_update_20261209_build.log`):
- `dist/team/2026.12.9.3-noupsc-nopwbooks/`: `NoteCraft.exe` and `NoteCraft_Setup_2026.12.9.3.exe` (same file, 195,383,430 bytes, SHA-256 `f6f1b77eab1f2718c3c49a1778c888d27ff009acf31f8db33961281c61284b31`), plus `NoteCraft_Setup_2026.12.9.3.txt` (5 lines), `QUICK_START.txt` and `SHA256.txt`.
- All builder checks passed: team key and QBG One's registration; imports 54 + 50; clean package; `--check` with 13 pages; QC mock run.
- Engines packaged: shortnotes and notes_qc. The 2026.11.30.3 build was pruned (keep 1).

**Install** (`_build/install_update_20261209.py`):
1. Backup of 36 runs and 253 files. Idle and integrity confirmed.
2. Launcher 14360 (2026.11.30.3) closed through its own Quit (WM_CLOSE).
3. Silent installer 22:40:06–22:41:53, exit 0, no restart.
4. Started `NoteCraft.exe`: launcher 22136, :3100, 2026.12.9.3.
5. Checks:
   - 357/357 app files identical to staging; 10 pages 200;
   - `/new` offers Solved answer copy, "Make one note from all these PDFs" and CSIR NET;
   - the Smart Queue says "up to 3 at the same time"; automation makes 3 rows at the same time;
   - signed in with no new sign-in;
   - Settings → System says "put NoteCraft_Setup_<version>.exe (and its .txt notes)"; no page shows NoUPSC.
6. History: tables identical; only `update_checked` and `whats_new_state` changed.
   - One saved file changed by design: `categories/foundation/category.json` got `answer_copy` (the release offers answer copies in Foundation). Its `.bak` equals the old file.
   - The install script's strict file check stopped on it; the record (`history_verification.json`) was written naming it.
- The install folder still holds `engines/upsc` and `engines/pw_books` from an older full install. Updates never delete. The drift gate reads that PW Books copy.

**Gates:**
- compare `before_github_update_20261209` → `after_install_20261209`: nothing lost, no original touched.
  - Changed: `note_studio.db`, the protected sheet token, `categories/foundation/category.json`.
  - New: its `.bak`.
- Drift passes (approved reference): merged tree, and installed copy 81/81.

**Not done (needs the user):**
- Upload `NoteCraft_Setup_2026.12.9.3.exe` and `.txt` to the team folder `1vQXzi3kWd-k_LnVcvF-Izeq2tKEND0zO` by hand. The connected Google account cannot see it.
- Commit/push.
- The Mac zip name still carries `_NoUPSC`.

## Answer copy: logo + watermark, text on the lines, full-size fractions, bigger diagrams — 9 December 2026

The user, with a Word screenshot of run 29's Q.2: "header paper code water mark / logo / fractions / equations
correction / diagram enlarge", and "letters sit in the middle between the lines" ("etter bich line me a rhe h").
All of it is in `answers/docx_writer.py` and `engines/answers.py`. The engine copies are unchanged.

**Mac 2026.12.9.2 built (`--without upsc`) and installed** (21:45). The user: "build and install the mac app and
push". It carries this and everything since 2026.12.9.1: Word + PDF downloads, run 29's fixes and the type
card / form fix. Log: `_build/build_macos_20261209_2.log`.
- No run was active. Sheet: "Nothing is running". Run 11's one item still marked running is left over from that
  run, which failed on 25 Nov.
- Database (SQLite backup) and categories copied to `~/NoteStudio_backups/*-before-install-20261209-214521`.
- Quit by AppleScript (closed after 1 s), swapped by move, quarantine cleared, opened. It answered in 4 s as
  2026.12.9.2 (Mac app).
- Settings says "Signed in as prashant.kumar15@pw.live". Foundation offers the answer copy, the /new guide names
  the watermark, and run 29 shows Try again.
- The replaced 2026.12.9.1 app was deleted; `dist/` is empty.
- Gates `before_install_20261209_2` → `after_install_20261209_2`: nothing lost, no original touched; only
  `note_studio.db` changed. Drift: the known STOP, 0 changed.
- Committed and pushed with this entry. Not published to the team folder: other Macs and Windows don't get
  2026.12.9.2 until the zip is put there.

- **Header:** it already carried the paper code ("CBSE Class 10 · Maths · Code No. 430/1/1") and stays as it is.
  It gains the official PW corner logo and a faded PW watermark, both from `render.pw_logos()` (the NEET/JEE notes'
  logos: shortnotes `center-logo.png`, faded to 0.1 by `pdf_branding`). The watermark is 124 mm, centred,
  `behindDoc`, and drawn over the ruled sheet (relativeHeight 1 over 0). The Settings logo switch turns both off.
- **Text on the lines:** Word sets the baseline 4.4 pt above the bottom of each 22 pt line. The ruled sheet
  (`ruled_png(lift)`, cached) is now drawn higher, so each rule falls under the writing: 3.4 pt for Word, 8.5 pt
  for the Google print.
- **Maths ("equations correction"):**
  - `prepare_latex`: `\text{Mode}`, `\mathrm`, `\operatorname`… and words like cm, HCF, Area are held out of
    the kit (it wrote them as slanted single letters) and put back upright (`m:sty p`, `b` on bold lines).
    `^\circ` becomes °. LaTeX spaces are dropped (the kit made each one a run, doubling Word's own spacing).
  - `finish_math`: function names (sin, log) are upright. A final-answer line's maths is bold.
  - A line that is one formula becomes a display equation (`m:oMathPara`), so its fractions are full size: centred
    for an equation line, left for the final answer.
- **Diagrams enlarged:** `trimmed_picture` cuts away empty margins and a drawn frame (numpy). It does nothing if
  the crop keeps over 90 %. Pictures are then sized ×1.4 (`ENLARGE`), between 6 and 15 cm wide and at most 12 cm
  tall. Run 29's figure prints at 12.6 × 3.9 cm.
- **The PDF has its own layout** (`build(..., printer="google")`), made in `run/print_copy/` and removed after
  printing. Google Docs import, as measured on 9 Dec 2026 (scratch probes):
  - Google prints an exact line height 1.73 % taller, so the band is 433 twips, not 440. `space_before` is not
    scaled and stays in 440s.
  - Each table row border adds 0.75 pt, so each row loses 15 twips (30 for the first).
  - A line of Cambria Math alone prints lower, so a zero-width Calibri character leads it.
  - Google makes a line taller for an inline picture or one of its own equations. It prints fractions small and
    words slanted, and ignores `m:sty`, bold and colour.
  - So inline maths is Unicode text (Cambria Math, a/b for fractions).
  - A whole-line formula is a matplotlib mathtext picture (`typeset/formulas.render`, navy, `\mathbf` when bold).
    It floats (`wp:anchor`, wrapNone) over empty lines of the same height. Diagrams float the same way.
    `for_mathtext` maps what mathtext lacks (`\implies`, `\cosec`, `\boxed`…).
  - Measured on run 29's 19 pages: every line sits 2.0–2.2 pt above its rule (largest 3.1). Logo, watermark,
    stacked full-size fractions, upright words and the enlarged diagram all show.
- **Engine:** "Making the PDF: Google prints the answer copy". The check says "…: N pages, printed by Google
  Docs." `_pdf` makes the `print_copy` folder itself. A writer without `PRINTERS` (an older stand-in) gives Google
  the Word file.
- **Limits:**
  - Inline fractions in the PDF read a/b; whole-line formulas are stacked.
  - The Word file's look cannot be checked on this Mac (no Word, LibreOffice or Pages). It is checked by its XML in
    the tests and by the Google print of the same content.
  - Run 29's Q11 has an "Ans" line with raw LaTeX (`\frac{16}{5} \text{ (or } 3.2\text{)}`) and no maths tags.
    That is a content fault in the saved answer, not fixed here.
- **Tour and guide:** new tour `2026-12-09-answer-copy-print` ("Answer copies: logo, lines and diagrams", 2 steps,
  /new). The /new guide's answer copy step names the logo, watermark, lines, fractions and diagrams.
- **Tests:**
  - `test_answer_docx`: 30 (+5): logo and watermark, lifted rules, trimmed picture, upright words / display
    equations / bold final, and the Google copy (band 433, no `m:oMath`, floating formula and diagram, Calibri
    lead, table borders, lifted sheet).
  - `test_answer_copy`: the stand-in writer has `PRINTERS`; the print copy is made in `print_copy` and removed.
    The new tour comes first.
  - Full suite 753 passed, 19 skipped.
- **Gates:**
  - `data_guard` snapshot `_build/after_answer_print_20261209.json`, compared with `after_answer_pdf_20261209.json`:
    nothing lost, no original touched. Changed: `note_studio.db` and the sheet token (the app running).
  - Drift `--project .`: the known STOP. The originals are not on this Mac, so every copied file counts as
    "added". Changed 0 in all four engines; `git status engines/` is clean.

## Answer copy: Word + PDF downloads, run 29's "needs attention" fixed — 9 December 2026

The user, with a screenshot of run 29 (CBSE Class 10 Maths 430/1/1, ₹19.60, "Needs attention"): "resolve it and
give me two download option 1 doc file then 2 pdf".
- **Why it needed attention:** the upload was a *solutions* file. It has "Question 1 [1 Mark]", the explanation and
  an ANSWER box, but no question text and no options. The paper reader was right ("No options were read for Q1–10").
- **A worse fault behind it:** with no options known, PW AI still wrote "Why not (a), (c), (d): 9 is a common factor…,
  6 and 36…" for every MCQ. Those option values were invented, which breaks "follow exactly".
  - `answer._parts` now tells PW AI, for the MCQs without options, to give the key's letter and text and no "Why not"
    bullet. It goes in the batch's own text, not the system text, so saved answers stay reusable.
  - `checks.tidy(copy, paper)` takes out a "Why not" bullet from an option question whose options the paper does not
    show (Main and OR parts separately), with a plain note. This repairs saved answers at no cost.
  - `paper._options_check`: when no question in the file has text (`paper.without_text`: "Question 1", "Q.2",
    "प्रश्न 4"…), missing options are **advice**: "The file gives the solutions but not the questions… Add the
    question paper as well to have them checked". A real paper with unread options is still **attention**.
  - `checks._mcq`: options unknown → advice ("could not be checked against the paper"), not a false "ok".
- **"△ADB sim △ABC":** the engine copy's equation_kit writes ~90 LaTeX symbols as words (`\sim`, `\simeq`, `\ncong`,
  `\square`, `\odot`, `\dots`, `\hbar`, `\ell`, floor/ceiling, `\wedge`, `\vee`, `\ll`, `\gg`, `\leqslant`, `\nmid`,
  `\dagger`…). `docx_writer.kit_symbols` turns them, and `\not=`/`\not\in`…, into the symbols before `build_omath`.
  Function names (sin, log, gcd) stay words. The engine copy is unchanged.
- **PDF:** new `note_studio/answer_pdf.py`. The Mac has no Word or LibreOffice, so the signed-in Google account
  prints it. The .docx is uploaded as a temporary Google Doc and exported as a PDF (the B.Sc. PDFs' export: retried,
  a cut-short PDF refused). The temporary Doc is always deleted. A trial on run 29's copy: 21 of 21 pages; ruled page,
  header, footer, equations and tab layout intact; about 6 s.
  - `engines/answers.make(pdf_maker=…)` adds the PDF after the Word file, with a "PDF file" check. A failed PDF (or no
    sign-in) leaves the Word file and says "press Try again to make the PDF (no AI cost)".
  - `answer_service.make_pdf` is the hook that tests replace.
- **Run page:** answer copies have two downloads, Word then PDF. `quality_report.json` stays in the run folder but
  is no longer listed (older runs' report item is hidden too). The checks that need a look are listed under the
  yellow note, and "All checks (n)" is folded below (`answer_service.checks_of`). The message now says "Some checks
  need a look: they are listed on this page." The note says "download it above" (the files are above it).
- **Replay of run 29** with the fixes, offline from its saved work (scratch copy of the home; PW AI calls made
  impossible): ₹0.00, verdict **passed**. "Why not" lines are out of Q1–10, Q.32 reads "△ADB ∼ △ABC", and only
  advice remains (no max marks, solutions-only, length, tidied). Its PDF through Google: 21 pages. So Try again
  on run 29 in the app costs nothing.
- Guide (/new), the form's words and the answer copy tour now say "the Word file and its PDF; the run page lists
  what the checks found".
- **Tests:** `test_answer_pdf.py` (2, fake Google: printed, retried on 429 and on a cut-short PDF, temp Doc deleted
  even on failure); `test_answer_checks` +3; `test_answer_paper` +1; `test_answer_docx` +1; `test_answer_copy` +1
  (PDF after Word, failure words) and updated (two downloads, report read from the run folder, stand-in tidy takes
  the paper). Full suite 748 passed, 19 skipped.

## Fix: the note type card and the Make notes form disagreed — 9 December 2026

The user, on 2026.12.9.1 (screenshot): in Foundation, "Solved answer copy (Word)" was ticked, but the page still showed
the hand-drawn form ("Lecture PDFs", "What you will get: Concise hand-drawn notes"). Their Word paper went in as a
lecture file, and the answer copy was refused: "Add the question paper (PDF or Word)." The refusal re-showed the right
form, so the second try worked.
- **Cause:** the note type cards are radio buttons that only changed their look. The form under them is made by the
  server for one type (the first, unless `?type=`). It never mattered while Foundation had one type, but every
  category with several types had it.
- **Fix:** `new.html` puts `data-chosen="<type>"` on the form (not on the audio page). In `app.js`, picking another
  type card opens `/new?category=…&type=…`, as category cards already do. On load and on `pageshow`, the ticked card
  is set back to the form's type, because Chrome can restore an old tick after a reload or Back.
- **Tests:** `tests/test_make_form_frontend.py` (2). One runs `app.js` in Node against `tests/make_form_driver.js`, a
  DOM double; it fails on the script without the fix. One checks the form's `data-chosen`. Full suite 740 passed, 19
  skipped.
- Not built or installed yet: the installed 2026.12.9.1 still has the bug. Until the next build, open the answer copy
  with `/new?category=foundation&type=answer_copy`.

## Sheet automation: 3 rows at a time — 9 December 2026

The user: "speed the notes generation process by generating 3 note at a time also on the sheet". (Google Docs from a
sheet already made 3 at a time: `gdoc_service.PARALLEL`.)
- **`note_studio/automation_parallel.py`**, installed in `app._prepare` after `automation_languages`. It wraps the
  engine copy's `sheets_bridge.runner.Runner` from outside: the copy is not changed. Its loop still takes each row's
  result in sheet order (claims, sheet writes, progress, cost cap and budget stop as before). While it waits for one
  row, the next rows are made in worker threads, up to `rows_at_once()` in all. That is the Smart Queue's Notes number
  (`job_queue.at_once("notes")`, 3 by default, 1–5); 1 is the original one-by-one run.
  - Google Sheets/Drive calls take turns (one lock around the client).
  - Each row runs in a copied context, so its PW task and cost stay its own.
  - Dry runs stay one by one.
  - **Catalog tabs** (exam/batch/subject/chapter): rows take turns for everything except PW AI making the notes.
    Planning, the claim and the download happen in sheet order, and filing as the notes are ready. So files get the
    names a one-by-one run gives ("(2)" for the later row) and each folder is made once. A PDF on several rows is made
    once: a row whose PDF another row is making waits for it, then copies its notes or records the same failure. The
    file name is held for the row while its notes are made.
  - Log lines of a row made ahead show its own "[n/total row r]".
- **Stop / cost cap / PW budget:** rows not started stay untouched and ready. Rows already being made (up to 2 more)
  finish and are written to the sheet. The summary counts them as they ended, and the log names them. The cost cap
  can therefore be passed by up to 2 rows' cost instead of 1. Rows that fail on the budget are tried again by the next
  run, like every "failed" row. The engine's own `test_sheets_bridge.py` shows exactly these 4 differences when run
  with the hook (stop, cost cap, Ctrl-C, budget); its other tests pass unchanged.
- **Words:** the stop button says "Stop after the rows being made" (/automation live card) and "Stop after these
  rows" (run card), with "They finish and are filed; rows not started stay ready". The Smart Queue page and Sheets lane
  say "each making up to N rows at the same time". The /automation and /queue page guides are updated. New tour
  `2026-12-09-sheet-rows-at-once`.
- **Tests:** `tests/test_automation_parallel.py` (9): 3 at once in sheet order with each row's own cost; 1 = one by
  one; Stop; dry run; catalog names and folders; one PDF on two batches made once while both are in flight; a failing
  shared PDF not paid twice; the setting; and the engine copy's own `test_catalog_sheet.py` run unchanged with the hook
  at 3 (subprocess). `test_automation` (stop text) and `test_answer_copy` (looks its tour up by id) updated. Full
  suite 738 passed, 19 skipped.
- **Guard:** `after_answer_copy_20261209` → `after_sheet_rows_20261209`: nothing lost, no original touched. The
  database changed and run 26 (a hand-drawn note made in the installed app) is new. Drift: the known STOP; 0 changed,
  `git status engines` clean.
- **Mac 2026.12.9.1 built (`--without upsc`) and installed** (12:38). It carries this, the answer copy below, "one
  note from several PDFs" and the Dock-click launcher change in `packaging/macos_launcher.swift` (another session's
  work: committed on its own as `a299e2d` and pushed, with the owner's approval; no build of its own).
  - No run was active. Database and categories copied to `~/NoteStudio_backups/*-before-install-20261209-123809`.
  - Quit by AppleScript, swapped by move, quarantine cleared, opened. It answered in 3 s and serves 2026.12.9.1 (noupsc).
  - Checks: /new?category=foundation offers "Solved answer copy (Word)" (the first start added `answer_copy` to the
    Foundation pack, with `category.json.bak`); the Smart Queue page and /automation show the 3-rows wording.
    Settings says "Signed in as prashant.kumar15@pw.live", and no sign-in was asked.
  - The replaced 2026.11.30.2 app was deleted; `dist/` is empty.
  - Gates `before_install_20261209_1` → `after_install_20261209_1`: nothing lost, no original touched. Changed: the
    database, the Foundation `category.json` (+ `.bak`) and the saved Google token (refreshed on start). Drift: the
    known STOP, 0 changed.
  - Not committed, not published to the team folder (Windows/team users don't get it until it is).

## Foundation: "Solved answer copy (Word)" — 9 December 2026

The user: operators upload their question paper (and answers, if they have them) and get a Word answer copy "exactly"
in the format of `CBSE_Class10_Science_31-1-1_Answer_Copy (2).docx`, but better (that file has errors). The user's
decisions (9 Dec): PDF or Word uploads; follow an uploaded key **exactly**; **all subjects**; diagrams **from the file
when it has them, else drawn by PW AI**; build the whole phase with several agents.
- **Spec:** `note_studio/answers/SPEC.md` (the reference's exact format, its faults, the "better" checklist). The
  reference is `tests/data/answer_copy/reference.docx`; its ruled page and PW logo are in `note_studio/answers/assets/`.
- **Contract:** `note_studio/answers/model.py`: PAPER, KEY, REF, COPY (blocks: subhead, bullet, step, equation,
  final, text, table, figure, or), FIGURE(_RESULT), and the inline markup (`**bold**`, `H_2O`, `SO_4^{2-}`,
  `[[MATH_INLINE: …]]`), with `runs()`, which the Word writer and the checks share.
- **Steps** (each its own module; each saves its work in the run folder, so Try again pays only for what is left):
  `sources` (PDF/.docx → text, pictures, AI parts; .doc, ZIP and locked files refused in plain words) → `paper`
  (stage "paper": questions, marks, OR, "any four", figures; the key's answers copied as written) → `answer` (stage
  "notes": batches of ≤10 questions/40 marks, 3 at a time; board style: Ans = final answer only, Main/OR both,
  labels, Given/Formula/Substitution/final, length by marks, NCERT terms; the key's answers printed exactly, PW AI's
  doubts only in the report) → `checks` (tidy; local: coverage, MCQ letter vs option, key agreement, length, plain
  formulas, `chem.balance` on every reaction, diagrams where asked; stage "qc": PW AI re-solves the short and
  numerical answers; a correction is applied only where the key is silent) → `figures` (cut from the uploaded PDF
  page/Word picture; else PW AI line art + a label/physics check, 2 tries; else a labelled box; maps are always
  boxes) → `docx_writer` (A4, the reference's margins, ruled page and logo anchors, "– n –" footer, Calibri,
  black/navy #1F3A93, every line exact 22 pt, real sub/superscripts, native Word equations, numbered captions,
  tables, Devanagari font; the spec's fixes: TAB-aligned hanging indents, 44 pt before each question instead of
  blank lines, no thumbnail, real metadata).
- **App:** type `answer_copy` (engine `answers`, in process; models gemini-3.7-flash only for paper/notes/qc,
  gemini-3.1-flash-image → 2.5 for figures; new stage "paper" in Settings → AI models). Foundation offers it
  (`categories.BUILTIN`; `_offer_new_types` adds it to the installed pack with a .bak on the next start, and now
  respects `offer_<type>: false`); Settings → Categories switch (`set_answer_copy`, POST
  `/settings/categories/{id}/answer_copy`). New notes: two drop zones (paper; optional key/marking scheme/solutions),
  answer language (Same as the paper / English / Hindi / Sanskrit), diagrams choice, title, logo. Run page: the
  .docx and the quality report. `answer_service` (submit/execute/retry/reuse). Tour `2026-12-09-answer-copy`; /new
  page guide.
- **Tests:** +206 (`test_answer_model` 13, `test_answer_docx` 24, `test_answer_paper` 41, `test_answer_checks` 64,
  `test_answer_figures` 33, `test_answer_copy` 31 incl. an end-to-end Smart Queue run with the real modules and a fake
  PW AI); `test_note_types`, `test_pages`, `test_pw_books_engine` updated. Full suite 729 passed, 19 skipped.
- **Guard:** snapshot `before_answer_copy_20261209` → `after_answer_copy_20261209`: nothing lost, no original touched,
  only the database changed (the installed app). An agent's one-off script had seeded the real Foundation pack
  (answer_copy added, .bak written) at 10:22; restored byte for byte from its .bak and the .bak removed. Drift: the
  known STOP (originals not on this Mac); `git status engines` clean.
- **Known limits:** Word papers whose maths is MathType (WMF pictures) read poorly; a PDF of them reads better. Mac
  Quick Look/Pages ignore the tab stops and Word equations (Word shows them right). "Ans.", "Q." and "— OR —" stay
  English in Hindi copies. No paid run yet: the first real papers need the user's go.
- Installed on the Mac in 2026.12.9.1 (see the entry above); not published.

## New notes: "Make one note from all these PDFs" — 9 December 2026

The user: "make one check box which make user flexible to generate one single short notes from the multiple notes,
like … a single note from the 6 pdf".
- **Form** (`templates/new.html`, `static/app.js`): for every note type that takes PDFs (Concise hand-drawn, B.Sc.
  typeset, PW Books), a checkbox under the drop area, and an optional "Name of the one note". Ticked, the file list
  shows the join order (as audio notes do) and the drop area also takes a ZIP.
- **`make_service.submit_combined`**: ZIPs opened (`audio_service.unpack`), PDFs only, at most 20, the same file twice
  refused, joined in the order of their names (`audio.chapter.lecture_order`, Lecture 2 before 10) by
  `audio.chapter.merge` (a bookmark per PDF, 1,000-page cap), joined size ≤ the type's MB limit. One queue item whose
  upload is the joined PDF named after the note (default "Lecture 1 and 5 more"); `payload["joined_from"]` lists the
  PDFs and the run's first step names them. One ticked PDF is an ordinary note. Engines get one ordinary PDF: no
  engine change. `submit` (box off) is unchanged except that a ZIP now gets "Tick Make one note … to use a ZIP".
- Tour `2026-12-09-one-note-from-pdfs`; the /new page guide says how.
- Tests: `tests/test_make_notes.py` +10 (form, order and bookmarks, default name, ZIP, one PDF, plain-word refusals,
  added once, a real fake-model run). Full suite 523 passed, 19 skipped. Guard: compare `final_bscn_resume_20261207` → `after_one_note_20261209`:
  nothing lost, no original touched (new: runs 22-25 made in the installed app); drift: engine copies match.
- Not built or installed: the installed NoteCraft gets it with the next build.

## BSc Nursing notes with editable equations — 7 December 2026

- Notes Testing → Bsc Nursing Notes had 878 source rows, with 853 Doc and PDF pairs already linked in P and M. The 25 pending rows matched the saved source list before the run.
- `gdoc_make.read_source` now reads the affected tab's Word export and checks the source revision when Google provides it. `gdoc_source` carries equations through paragraphs, boxes and tables with editable subscript and superscript ranges. Fractions and roots stay on one line. The writer keeps these ranges alongside existing inline math.
- Read all 25 live sources. Kept eight pictures. Omitted 12 confirmed empty image placeholders in row 376 and the divider in row 691. The omissions appear in the source reports.
- All 25 Docs passed the text, picture and branding checks, with ₹26.68 in model charges. Live readback verified the character offsets of the subscripts and superscripts on rows 340 and 347.
- Adjusted page breaks or spacing on rows 334, 340, 345 and 347. Visual checks of the fresh PDFs confirmed the complete charts, table row and list stayed together. Rows 343, 347 and 817 retain their flagged source text. The spacing flagged on row 840 was present in the actual PDF.
- The full suite passed 513 tests with 19 skipped. Engine copies matched the Git baseline. The data guard found no lost data. The app database and refreshed sign-in cache changed during preflight.
- The owner approved running these 25 with NoteCraft's usual formatting and quality checks. The run and receipts are under `_build/bscn_20261207`, outside Git.
- Linked all 25 new Docs in P and their 25 PDFs in M (88 pages). The final sheet read confirmed all 878 pairs, matched each new PDF to its Doc, and verified the original 853 pairs against the baseline. Final data guard passed. The PDF ledger and run log updated during export.

## GitHub update on Windows (3 notes at once, faster audio, saved sign-in kept); 2026.11.30.3 built and installed — 30 November 2026 (14:50)

**What the user asked (Windows PC):** "build and install by updating code from the github".

**Merged:**
- Local `main` fast-forwarded from `2b46873` to `origin/codex/macos-windows-compatibility` @ `e0c0a6f` (5 commits).
- The 20 November Windows fixes stay uncommitted on top.
  - Backup: `_build/github_update_20261130_local_backup/` (git patch + the two untracked files).
  - A new stash entry "local uncommitted fixes 2026-11-20 (before GitHub update 2026-11-30)" is kept beside the older one.
- Only `HANDOFF.md` conflicted (both sides kept). `signin.py`, `guides.py`, `whats_new.py` and `build_installer.py`
  merged by themselves.
- The branch changed no file under `engines/` or `NoteStudio_Kit/`, and no `requirements*.txt`.

**Drift reference kept safe:** the Mac's new rule makes `build_installer.py` keep 1 build. That prunes
`_build/2026.10.26.1-hv0lxkzl`, whose `verification.json` is the approved PW Books drift reference. It was copied first
to `_build/drift_reference/2026.10.26.1-hv0lxkzl-verification.json`. `_build/github_update_20261130_drift_gate.py`
reads it there; use that gate from now on.

**Tests** (`_build/github_update_20261130_tests_merged.*`): NoteCraft **534 passed, 2 failed, 9 skipped**.
- `test_mac_updates::test_a_mac_build_removes_the_earlier_builds_and_keeps_nothing_old`: fails on Windows only.
  `sorted(dist.iterdir())` sorts WindowsPath without case, so `kept-…` comes before `NoteCraft…`. The Mac builder is
  Mac-only and the right files are removed. Left as on GitHub.
- `test_make_notes::test_without_sign_in_the_run_says_what_to_do_and_the_queue_holds`: failed once under full-suite
  load. The first item took over `STAGGER = 5` s to fail, so a second item started.
  - It passed alone, and 3 times in a row with `test_queue.py` and `test_signin_restore.py` (34/34 each).
  - In use, at worst a second queued item also stops for the sign-in, at no cost.
- Engine suites not rerun: no engine file changed.

**Build** (`--without upsc --without pw_books --keep-package`, default `--keep 1`, no publish; log
`_build/github_update_20261130_build.log`):
- `dist/team/2026.11.30.3-noupsc-nopwbooks/NoteCraft_Setup_NoUPSC_NoPWBooks_2026.11.30.3.exe`, 195,196,332 bytes.
- SHA-256 `d0f083714dec4ecdc2b1cbc8088a9f6acf18a0496b9904154d24c03125b51f89`.
- All builder checks passed: team key and QBG One's registration built in; imports 50 + 48; clean package;
  `--check` with 13 pages; QC mock run.
- As the rule says, the builder removed every older build: 9 folders in `dist/team` (2026.10.23.1 … 2026.11.27.3) and 15
  old `_build/<version>-…` staging records.

**Install** (`_build/install_update_20261130.py`, data only, no app copy):
1. Backup of 36 runs and 253 files; idle and integrity confirmed. NoteCraft was not running, so nothing was closed.
2. Silent installer 14:46:14–14:47:44, exit 0, no restart.
3. Started `NoteCraft.exe`: launcher 14360, :3100, version 2026.11.30.3.
4. Checks:
   - 339/339 app files identical to staging;
   - 10 pages 200; the Smart Queue says "up to 3 at the same time";
   - `/audio` takes `.zip`; CSIR NET offered on `/new`;
   - the sign-in card says "Signed in as …" with no new sign-in;
   - history tables identical; only `update_checked` and `whats_new_state` changed.
- The installed folder still holds `engines/upsc` (170 files) and `engines/pw_books` (81) from an older full install.
  The No-UPSC installer leaves them, and the drift gate reads that PW Books copy.

**Gates:**
- compare `before_github_update_20261130` → `after_install_20261130`: nothing lost, no original touched.
  - Changed: `note_studio.db` and the protected sheet token `89bee3….protected.json` (refreshed by the app at start).
- Drift passes with the approved reference: merged tree, and installed copy 81/81.

**Not done (needs the user):**
- Commit/push.
- Uploading the installer to the team folder.

## The saved Google sign-in is kept: no more "Sign in" again and again — 30 November 2026

The user: "this app ask again and again for sign in fix this it was not saving the sign in tokken".
- **The token was saved:** `~/.note_studio/sheets/tokens/<sha>.json`, encrypted with a key in the login Keychain
  (`live.pw.NoteCraft`). After the 14:07 install the app restored it by itself.
- **Causes, in the copied `sheets_bridge.auth_session.AutomationAuth._restore_once` (engine copy, not edited):**
  - It restores once per process and sets `_restored = True` before the slow work (token refresh plus the PW
    allowlist, about 1.2 s).
  - So for the first seconds after NoteCraft opens, `account()` is None. A run started then fails with "Sign in with
    Google in Settings" and holds the queue, and the Settings page shows "signed out".
  - A restore that failed (no Wi-Fi yet after sleep, a network hiccup) was never tried again in that process.
  - Closing NoteCraft's window quits it: `studio.log` shows at least 4 starts before run 19 (30 Nov 13:37), which
    failed so.
  - Shown on the real sign-in with `scratchpad/signin_race.py`: the old way gave no account right after the start;
    the fixed way gave the account after 1.2 s.
- **Fix, in `note_studio/signin.py`:**
  - `warm()` runs the restore in a thread NoteCraft tracks (`_restore`).
  - `_ready_account()` / `ready_account()` wait up to `RESTORE_WAIT = 30` s for a restore under way. While a saved
    token exists, they try a failed restore again every `RETRY_GAP = 10` s, by clearing `_restored`.
  - Never after an explicit sign-out, during a sign-in, or when no token file exists (then they answer at once).
  - Used by `google_token`, `proxy_token_provider`, `ensure_proxy` and `gdoc_service.account`.
  - `snapshot()` says "checking" while restoring, and starts a new try (at most every 10 s) instead of
    "signed_out", so the Settings page heals itself when the network is back.
  - `google_token()` asks Google 3 times. Only a `RefreshError` reads "has expired"; a network failure reads "could
    not reach Google … Check the internet connection".
- **Tests:** `tests/test_signin_restore.py` (6), with a stand-in that restores as the engine copy does. Full suite 510
  passed, 19 skipped.
- **Committed** `22e31a4` and pushed. **Mac 2026.11.30.2 built and installed** (14:17, as 2026.11.30.1):
  - Database and categories copied to `~/NoteStudio_backups/*-before-install-20261130-141648`.
  - Quit by AppleScript, swapped by move, opened. It answered in 4 s.
  - Settings first said "Checking the saved Google sign-in with PW…", then "Signed in as prashant.kumar15@pw.live" a
    few seconds later, with no sign-in asked.
  - The replaced app was deleted; `dist/` is empty.
  - Gates `before_install_20261130_2` → `after_…`: nothing lost (only the database changed); drift clean.
  - Not published to the team folder.

## New notes made 3 at a time; audio lines spoken 4 at a time — 30 November 2026

The user: "can we increase the notes making process by running multiple generation one at a time". They chose
3 at a time, and the audio voice step faster too.
- **Smart Queue (`job_queue.py`):**
  - The Notes lane makes up to `at_once()` items at the same time: default 3 (`AT_ONCE_DEFAULT`), 1–5 chosen on the
    Smart Queue page (`POST /queue/at-once`, setting `queue_notes_at_once`). Sheets stays one.
  - `_group()`: engines inside NoteCraft (notesbot, typeset, audio; `"runs": "in_process"`) run side by side. Their
    run state is per run: the shortnotes copy keeps task, cost, calls and exam profile in ContextVars, and typeset and
    audio make a session per run.
  - An engine that runs as its own program (upsc, pw_books), a Notes check and a practice set run one at a time each,
    since the copy keeps its own files. A later item of another kind may start meanwhile.
  - `STAGGER = 5` s between starts: a lost sign-in fails the first item and holds the queue before the next one starts
    (the test `test_without_sign_in_the_run_says_what_to_do_and_the_queue_holds` caught that).
  - Lane threads are a list per lane; the page and guide words changed; tour `2026-11-30-faster-notes`.
- **Audio voice:**
  - `voice._lines_at_once()` speaks a group's lines `LINE_WORKERS = 4` at a time, joined in the script's order. Parts
    and fingerprints are unchanged, so earlier parts are still reused.
  - `ai.Session.speech_line` gives up on a call after `SPEECH_WAIT = 60` s (`_within`, a daemon thread) and asks again,
    as for a busy answer. A late call may still be billed by PW AI (about ₹0.3 a line); its answer is not used.
  - `Session._paid` is under a lock.
- **Tests:** `test_queue.py` +5 (3 at once in order, own-program engines one at a time, the stagger, real hand-drawn
  runs side by side, the setting); `test_audio_notes.py` +2 (order kept with lines at once, a hung line asked again).
  Full suite 503 passed, 19 skipped (before the last test was added), and the queue + audio files passed 3 times in a row.
- **Committed** `ab8e7aa` and pushed. Then **Mac 2026.11.30.1 (No UPSC) built and installed** (14:07), the same way as
  2026.11.27.3:
  - Build log `_build/build_macos_20261130_1.log`; nothing active in the app.
  - Database and categories copied to `~/NoteStudio_backups/*-before-install-20261130-140652`.
  - Quit by AppleScript, swapped by move, opened. It answered in 4 s as 2026.11.30.1, and the Smart Queue shows "up to
    3 at the same time".
  - The replaced app was deleted. Only `/Applications/NoteCraft.app`; `dist/` is empty.
  - Gates `before_install_20261130_1` → `after_…`: nothing lost (only the database changed); drift clean.
  - Not published to the team folder.
- The user's first own audio note: run 19 (6 Hindi "निश्चित समाकलन" lectures, 30 Nov 13:37) stopped for the Google
  sign-in. Their Try again, run 20, completed: 18 min 18 s of audio, ₹58.78, in 21.6 min (on 2026.11.27.3, lines one at a
  time).
- **Gates:** compare `after_install_20261127_3` → `after_faster_notes_20261130`: nothing lost, no original touched. New:
  runs 19–20; changed: the database and the sheet token. Drift clean.

## Mac 2026.11.27.3 (No UPSC) built and installed: ZIP for Audio notes, no old versions kept — 27 November 2026 (20:32)

The user: "build and install, then commit and push".
- **Build:** `build_macos.py --without upsc` (no zip, not published) → 2026.11.27.3. The bundle holds the ZIP upload and
  the no-old-versions code. Log: `_build/build_macos_20261127_3.log`.
- **Install:**
  - Database (SQLite backup API) and categories copied first to `~/NoteStudio_backups/*-before-install-20261127-203129`.
  - No run active. Quit NoteCraft by AppleScript; it was closed after 2 s.
  - Swapped `/Applications/NoteCraft.app`: old aside, `dist/NoteCraft.app` moved in (a move, so no copy stays in
    dist), quarantine cleared, opened.
  - It answered on 3100 after 4 s as 2026.11.27.3, and `/audio` accepts `.zip`.
  - The replaced app was then deleted. Only `/Applications/NoteCraft.app` remains, and `dist/` is empty.
- **Not published:** other Macs and Windows don't get 2026.11.27.3 until a build is published with `--publish`, with
  the user's go.
- **Gates:** compare `_build/before_install_20261127_3.json` → `after_…`: nothing lost, no original touched (changed:
  `note_studio.db`, the sheet token). Drift clean. Full suite 497 passed, 19 skipped.

## No old NoteCraft versions kept; 54 GB of old copies deleted — 27 November 2026 (18:15)

The user (screenshot of Storage → Applications listing many NoteCraft copies): "delete these and avoid keeping the old
version, add this in the project itself".
- **Deleted** (none was open; checked by process path):
  - `dist/`: 7 old apps, 5 disk images, the 2026.11.27.2 zip (already in the team folder) and 5 `kept-*` folders;
  - `~/NoteStudio_backups/`: 6 `NoteCraft-installed-*.app`;
  - `~/.note_studio/update_backups/NoteCraft-2026.11.27.1.app`.
- **Result:** free space went from 95 to 149 GiB. Only `/Applications/NoteCraft.app` (2026.11.27.2) remains, and it
  answers on 3100. The small database and categories copies in `~/NoteStudio_backups` were kept.
- **In the project:**
  - `packaging/build_macos.py` `clear_old_builds()` removes dist/'s earlier Mac builds (`NoteCraft*.app`/`.dmg`,
    `NoteCraft_Mac*.zip`, `kept-*`) before building, instead of stopping with "Move it aside". It leaves `dist/team`
    and other files alone, and stops if one of those apps is open.
  - `note_studio/updater.py` `drop_backups()`: after a Mac self-update, the replaced app in `update_backups` is
    removed once the new version opens (`settle_state` → done). Until then it stays, for a swap that fails. The tour
    text says so.
  - `packaging/build_installer.py`: `--keep` defaults to 1 (was 3).
  - `CLAUDE.md`: new rule "No old app versions are kept".
- **Tests:** `test_mac_updates.py` (+2: removes earlier builds, never an open one), `test_updates.py` (the backup
  goes only after the new version opens). Full suite 497 passed, 19 skipped.
- **Not built, installed or committed.** The installed 2026.11.27.2 still keeps its next update's backup until a
  build with this change is installed.

## Audio notes take a ZIP of the chapter's lectures — 27 November 2026

The user: "also give option to upload zip file for audio notes".
- **`audio_service.unpack()`:**
  - A `.zip` upload (judged by its name: Word and PowerPoint files are ZIPs inside too, and stay "not a PDF") is opened
    with Python's `zipfile`, with no program. Its PDFs join the other uploads; other files, `__MACOSX` and hidden files
    are left out.
  - Folders shared by all the PDFs (a zipped "Chapter 5" folder) are dropped from the names; deeper folders lead them
    ("Day 2 - notes.pdf"), so lecture order follows the folders.
  - Plain-words refusals: a ZIP that does not open, one locked with a password, one with no PDF inside, more than 20
    PDFs, a PDF over the size limit, or a ZIP over 1,000 MB.
- **`submit_chapter`:** unpacks first and returns `(id, created, lectures)`, so the toast counts the PDFs inside. With
  one ZIP and an empty chapter name, the ZIP's name becomes the chapter name.
- **Form:** accepts `.zip`, the drop-area words say so, and `app.js` lists a chosen ZIP without a join order (the app
  gives that). Page guide `/audio` updated; tour `2026-11-27-audio-zip`.
- **Tests:** `test_audio_notes.py` 29 (+6): a Mac-made ZIP through the app, folders and order, and four refusals. Full
  suite 495 passed, 19 skipped.
- Not built, installed or committed: the installed 2026.11.27.1 still takes PDFs only.

## GitHub update on Windows (audio notes, CSIR NET, Google Docs, one team folder); 2026.11.27.3 built and installed — 27 November 2026 (15:30)

**What the user asked (Windows PC):** "i have updated the code on github check and use it and then build and install",
then "ok continue with build and install".

**Merged:**
- Local `main` fast-forwarded from `19a087d` to `origin/codex/macos-windows-compatibility` @ `2b46873` (8 commits, PR #1).
- The 20 November Windows fixes (QBG One's sign-in, `google_registration.py`, kit timeouts, …) stay uncommitted on top.
  - Backup before merging: `_build/github_update_20261127_local_backup/` (patch + the two untracked files). The git
    stash entry "local uncommitted fixes 2026-11-20 …" is still kept.
  - Two overlaps, both sides kept: `whats_new.py` (both imports; the Mac's tours, then `2026-11-20-signin-first`) and
    this file. `guides.py`, `settings_routes.py` and `tests/test_installed.py` merged by themselves.
- The branch changed no file under `engines/` or `NoteStudio_Kit/`.

**Build Python:** `lameenc` 1.9.0 (cp313 win_amd64 wheel, the Mac's version) installed into Python 3.13. The branch's
`requirements.txt` lists it for MP3 audio, and the builder stops without it.

**Tests** (`_build/github_update_20261127_tests_merged.*`):
- NoteCraft: **509 passed, 6 failed, 9 skipped** before `lameenc`. All 6 failures were in `test_audio_notes.py`
  (WAV instead of MP3).
- With `lameenc`: `test_audio_notes.py` **23 passed**, so the suite is 515 passed, 9 skipped.
- Engine suites not rerun: no engine file changed since the 20 November run.

**Build** (`--without upsc --without pw_books --keep 1000 --keep-package`, no upload; log `_build/github_update_20261127_build.log`):
- `dist/team/2026.11.27.3-noupsc-nopwbooks/NoteCraft_Setup_NoUPSC_NoPWBooks_2026.11.27.3.exe`, 195,191,419 bytes.
- SHA-256 `7adc9f94c6b6a67a19e23ed6567f82372e673eeaba35fde41df5083c21827d92`.
- Staged: `_build/2026.11.27.3-noupsc-nopwbooks-fvx46sx3`.
- All builder checks passed: team key and QBG One's registration built in; imports 50 + 48; clean package;
  `--check` with 13 pages; QC mock run.
- The package carries `lameenc`, `note_studio/audio` and the `csir_net` pack.
- The builder removed the 2026.11.20.1 staging copy itself (`--keep-package` keeps only the current one).

**Install** (`_build/install_update_20261127.py`):
1. Backup of 36 runs and 251 files; idle and integrity confirmed. NoteCraft was not running, so nothing was closed.
2. Silent installer 15:25:58–15:26:52, exit 0.
3. Started `NoteCraft.exe`: launcher 22916, :3100, version 2026.11.27.3.
4. Checks:
   - 339/339 app files identical to staging;
   - 10 pages 200 (`/`, `/signin`, `/new`, `/audio`, `/runs`, `/queue`, `/automation`, `/settings`,
     `/settings/categories`, `/settings/system`);
   - CSIR NET offered on `/new`;
   - signed in on `/signin` with the QBG One client;
   - history tables identical; only `update_checked` and `whats_new_state` changed.

**Gates:**
- Drift passes with the approved PW Books reference (`_build/github_update_20261120_drift_gate.py`): merged tree and
  installed copy (81/81).
- `compare before_github_update_20261127 → after_install_20261127`: **STOP**, reported to the user, waiting for them.
  - "Data gone": only `note_studio.db-wal` (0 bytes before) and `note_studio.db-shm` (SQLite's shared-memory index).
    SQLite removed them when it closed the database cleanly.
  - JSON entries lost: 0; originals touched: 0.
  - Changed: `note_studio.db` and the protected sheet token `89bee3….protected.json` (refreshed by the app at start).
  - New: the seeded `categories/csir_net` pack.

**Not done (needs the user):**
- Accepting the compare STOP above.
- Commit/push.
- Uploading the installer to the team folder (the Mac session asks for the `.exe` to be dropped there by hand).
- A paid Audio notes or CSIR NET run on Windows.

## Mac and Windows update from one folder (the team folder), as in Doubt Desk; Mac 2026.11.27.2 — 27 November 2026 (13:00)

The user: "i want to give both update from the same folder check it like it was in dout desk". They chose the team
folder, the team key in the Mac app, and build, install, publish, commit and push.

- **Doubt Desk** (`~/Projects/doubt-solving-bot`, read only) works like this:
  - one Drive folder, "Doubt Desk Releases";
  - every Windows and Mac installer carries the QBG service account `qbg-studio-bot@…`, encrypted; its Mac build
    takes the key from `~/.config/qbg-toolkit/QBG-One-Service-Account.json`;
  - file names carry the platform.
- **NoteCraft now does the same:**
  - Mac and Windows both read the team folder `1vQXzi3kWd-k_LnVcvF-Izeq2tKEND0zO`, which is the project's
    `release.json` "releases".
  - The names already keep them apart: `NoteCraft_Setup[_NoUPSC…]_<v>.exe` and `NoteCraft_Mac[_NoUPSC…]_<v>.zip`,
    each with a `.txt` of notes. Each platform and edition takes only files with its own name (tested both ways).
  - `packaging/build_macos.py`:
    - the separate Mac folder is gone: `packaging/macos_release.json` is deleted and `mac_folder()` removed;
    - every Mac app carries the team key at `Contents/Resources/source/deployment/service_account.json`, where
      `updater.team_key()` finds it, as the Windows installer does. Only its email is printed.
    - `team_key_source()` finds the key: `--team-key`, else the key added in Settings, else the QBG toolkit key on
      this Mac. A key that is not a service account is refused. With no key the build stops, unless
      `--no-team-key` is passed.
    - `--publish` uploads into the team folder; `--publish <link>` uploads into that folder instead, and the app
      still reads the team folder.
  - Settings → Updates says "The team folder" on the Mac too. The hints say that both platforms share the folder and
    that the Mac app carries the key.
- **Move-over release 2026.11.27.2** (No UPSC): published once into the old "NoteCraft Mac updates" folder
  (`1NomCq…`, private), because the installed 2026.11.27.1 reads only that folder. Zip 691,658,295 bytes,
  SHA-256 `7cead972…825a`, Drive file `1dvOHiEwzoeGTu1w6v_R0uW9WPY3FjmVG`.
- **Publishing into the team folder from this Mac is not possible yet.** The NoteCraft sign-in cannot see it, and
  the service account owns no storage. Until the folder's owner gives the NoteCraft Google account edit access,
  drop the Mac zip (and a `.txt`) into the team folder by hand, as the Windows `.exe` is.
- **Tests:** `tests/test_mac_updates.py` 16 (+4: one folder, each taking its own; the Mac app reads the team folder;
  the key is carried and only its email shown; a Mac with the key reads with it first). Full suite **489 passed,
  19 skipped**.
- **Installed by self-update:**
  - The running 2026.11.27.1 found .2 in the old Mac folder, then downloaded and checked it.
  - With no run going, Install update brought it back as 2026.11.27.2 ("Updated to 2026.11.27.2.").
  - Its Check for updates now reads the team folder as `qbg-studio-bot@…`, with no error. No Mac zip is there yet,
    so "Newest in the folder" is empty; the Windows files are skipped.
  - Settings → Updates says "The team folder".
- **Gates:**
  - compare `_build/before_one_folder_20261127.json` → `after_…`: STOP only from the update's backup rotation. The
    29,437 files of the kept `NoteCraft-2026.11.26.2.app` were replaced by `NoteCraft-2026.11.27.1.app`.
  - No JSON entries lost and no original touched. Changed: `note_studio.db` and the sheet token.
  - Drift (`--project . --baseline-ref HEAD`) is clean.
- Committed: this change only. The audio session's work stays uncommitted.

## First real audio note (run 18), and the voice fix in 2026.11.27.1 — 27 November 2026 (01:30)

The user: "make a test audio note from my lecture pdfs" → "foundation notes which i make today", Rahul Sir, 15 minutes.
- **Input:** the two Concise Notes PDFs from runs 15–16 (`chapter-16-loci`, 3 pages; `chapter-22-heights-and-distances`,
  2 pages), sent to the running app (POST /new, category foundation) as one chapter, "Loci and Heights and Distances".
- **Run 17 (00:34):** the script was made and checked (₹3.10). It then stopped at voice part 1: "This Google account is
  not on the PW list".
- **Cause:** PW AI's `/api/gemini/native` refuses both speech models for the app's key, with 403
  `key_model_access_denied`. The account is allowed: the allowlist answered "allowed" and the script calls worked.
  `/api/gemini/tts` (one voice per call) works for both models and answers WAV. `ai.py` read every 403 as the account.
- **Fix (in 2026.11.27.1, built and installed by the CSIR NET session):**
  - `typeset/ai.py` `_model_refused()`: that 403 is no longer a sign-in stop. Speech falls back to one line at a time;
    a JSON call tries the next model.
  - `audio/voice.py` `line_text()`: each line spoken alone is led by "Say this as Raju, a young Indian man chatting
    with a college friend: natural, lively spoken Hinglish … urban Indian accent:". It was tried on one line and
    transcribed back: followed, not read out. REVISION `audio-voice-v3`.
  - Tests: `test_audio_notes.py` 23 (+2). The real 403 completes line by line, and a refused account still stops in
    plain words. Full suite 484 passed, 19 skipped (the one failure then was the CSIR NET session's test, since fixed).
- **The episode:**
  - Spoken from the fixed source into a scratch copy of run 17: 94 calls, ₹26.02, 37 min.
  - Parts 2 and 3 took 18 and 13 min: PW AI requests that hung until the 300 s timeout, then asked again.
  - The parts were copied into run 17's `audio_parts`, then **Try again** in the app made **run 18**: complete, ₹0,
    every part reused.
  - Result: 9 min 12 s, MP3 6.6 MB, quality report "passed".
  - Gemini listening check (₹1.28): no instruction read aloud, a male and a female voice taking turns, natural Hindi,
    no glitches.
  - Total paid: **₹30.41** (script 3.10, voice 26.02, check 1.28; tiny probes besides, under ₹2).
- **Short episode:** 15 minutes asked, but the 5 pages gave a 1,374-word script, about 7 minutes of words.
- **Not done:** speaking lines in parallel or with a shorter speech timeout, which would shorten the 37 minutes.
- **Gates:** compare `_build/after_csir_net_20261127.json` → `after_audio_test_20261127.json`: nothing lost, no
  original touched. Only `note_studio.db`, the sheet token, run 17's new `audio_parts` and run 18 changed or are new.
  Drift is clean.
- Audio files stay uncommitted: the user has not asked for a commit.

## CSIR NET category: B.Sc.-style notes with each lecture PDF's own header name and logo; Mac 2026.11.27.1 — 27 November 2026

The user asked for "more categories for notes generation which follow the B.Sc. style, but the name and logo come by
auto-fetching from the PDF", then to build, install, commit and push. They sent four CSIR NET notes PDFs, made in the
same LaTeX template family:
- `LifeScience_Biomolecules Part 1_ Proteins.pdf`
- `Physics_Potentials.pdf`
- `Mathematical Fundamental Handbook.pdf`
- `Chemistry _Periodicity_ Rules for Electron Filling.pdf`

Each prints a running header: the name on the left (e.g. "CSIR NET - Life Sciences") and the unit on the right
(e.g. "Unit 1: Biochemistry"). None of them has a logo.

- **New** `note_studio/typeset/source_brand.py` reads a lecture PDF's running header. Nothing is guessed:
  - Text in the top 10 % of the page counts when it repeats on the same side on at least 60 % of the first 12 pages,
    is at most 13 pt, and is not a page number. Its left part becomes `header_left` and `footer_left`; its right
    part becomes `header_right`.
  - A logo-sized picture repeated in the top 15 % becomes the corner logo and the faded watermark, drawn as the PW
    logo is (`render.Branding.logo`, `render.own_logos`, `render.logo_box`). A wide logo is 11 mm tall and at most
    3.5× as wide.
  - A one-page PDF counts only small text in the top 4.5 %.
  - The words come out right on all four PDFs. A PW concise-notes PDF gives the PW logo.
- **The notes:** `engines/typeset.make_notes` reads the header first when the category has `branding.from_pdf`.
  - `source.extract(furniture=…)` leaves out of the content the header lines (AI-read or text), bare page numbers at a
    page's top or bottom, and the header logo. They are listed in `source_map.json` `excluded_furniture`.
  - The quality report's first check is "Header name and logo": what was taken, or why the category's words stayed.
  - With no logo in the PDF, the category's PW logo choice applies.
  - A Word input keeps the category's words.
  - Categories without `from_pdf` are unchanged.
- **Category** `note_studio/packs/csir_net` (built in, seeded on start like B.Sc.):
  - subjects Life, Physical, Chemical, Mathematical and Earth Sciences;
  - offers `typeset_notes`, plus Audio notes, which every category gets from the audio session's work;
  - `from_pdf: true` and `pw_logo: false`, so no Google Docs type;
  - fallback words "CSIR NET" | "CSIR NET Notes".
- **Settings → Categories:**
  - per category with B.Sc.-style notes, the switch "Header name and logo: From each lecture PDF / This category's own
    words" (`/settings/categories/{id}/from_pdf`, `category_admin.set_from_pdf`, a `.bak` first);
  - Add a category has the checkbox for it, kept only when B.Sc.-style notes are chosen.
- **Also:**
  - What's new tour `2026-11-27-csir-net`;
  - the New notes and Settings page guides;
  - `tests/test_gdoc_pdf.py` no longer depends on the order of PDFs made in parallel (it failed now and then).
- **Tests:**
  - `tests/test_source_brand.py` (11) and `test_category_packs` (csir_net seeded);
  - full suite in the working tree passed;
  - the committed tree alone (without the audio session's uncommitted files) also passed, except
    `test_gdoc_app::test_a_missing_sign_in_holds_the_queue`, which is old and timing-dependent and passes when rerun.
- **Not checked with AI:** no paid run was made. The default path reads every page with AI; the header lines it
  transcribes are dropped by the same rule, which is tested with saved page answers.
- **Not done:** vector-drawn logos and Word headers are not read.
- **Mac 2026.11.27.1** (No UPSC):
  - The 26.2 output was moved to `dist/kept-20261126-2-noupsc/`.
  - Built with `build_macos.py --without upsc --zip --publish`: zip 691,655,292 bytes, SHA-256 31c506d9…5abe,
    Drive file 1IXh51UHpk5JwOPNctr64hES1x2-vkqUQ. It includes the audio session's voice-step fix as it was in the tree.
  - Installed by self-update at 00:55 (no run active; the audio session was told before and after). It was back on
    3100 as 2026.11.27.1 within a minute. `~/.note_studio/categories/csir_net` was seeded, and New notes and Settings
    show CSIR NET with its switch.
- **Gates:**
  - `data_guard` snapshot `_build/before_csir_net_20261127.json`;
  - compare with `after_csir_net_20261127.json`: STOP only from the update's backup rotation. The 29,429 files of
    `update_backups/NoteCraft-2026.11.26.1.app` were replaced by `NoteCraft-2026.11.26.2.app`; no JSON entries
    lost; no original touched. Changed: `note_studio.db`. New: the `csir_net` pack;
  - drift: STOP only for the known reason (the originals are not on this Mac); `git status engines` is clean.
- **Commit:** only this session's files and hunks. The audio session's work stays uncommitted at its request: `audio/`,
  `audio_service.py`, `engines/audio.py`, its hunks in shared files and its HANDOFF sections.

## "Bsc Nursing Notes": a PDF of every made Doc, its link in Concise Notes Link (853 rows) — 26 November 2026 (night)

The user asked to "convert doc into pdf and paste the link"; they chose all 853 B.Sc.-style Docs, links in column M
"Concise Notes Link" (empty in every row before).
- **New code** `note_studio/gdoc_pdf.py` (+ `gdoc_sheet.write_pdf_link`, `gdoc_sheet.asked_again`, now also used by
  `gdoc_service.write_link`; `gdoc_sheet.read` returns each row's `pdf` and the tab's `pdf_column`):
  - the PDF is the Doc's tabs exported one by one (`gdoc_make.export_tab`) and joined with pypdf, a bookmark per tab
    when there are several. A whole-Doc export breaks pages differently from what the quality check passed
    (row 113: 4 pages instead of 3), so it is not used;
  - one Drive folder per sheet tab, "Bsc Nursing Notes - PDFs (B.Sc. style)" (id 1afLbw9EbCaiCcaaMXPlhCH3ScbHBAYcC),
    in the NoteCraft sign-in's My Drive; folder and PDFs readable by anyone at the account's domain with the link;
  - each Doc is uploaded once: `~/.note_studio/gdoc/pdfs.json` remembers it, so asking again only writes missing links;
  - a link goes into M only while that row's P still links the same Doc, only into an empty cell, never by adding a column.
  - Tests: `tests/test_gdoc_pdf.py` (6). Full suite 472 passed, 19 skipped.
- **Run** (`_build/gdoc_pdfs_20261126.py`, the app's code path with NoteCraft's sign-in; no AI, no cost): rows 113 and
  251 as a pilot (checked by eye: logo, watermark, footer, bookmarks), then the other 851 in 44 min, 3 at a time.
  Result: 853 of 853 rows have M = the PDF of their P Doc; 8,684 pages, 1.33 GB. Results JSON `_build/gdoc_pdfs_20261126_*.json`.
- **Not yet in the app:** no button, and new sheet runs do not make the PDF by themselves. A PDF does not follow later
  edits of its Doc. The 25 rows still without a Doc (equations, drawings) have no PDF either.

## Mac 2026.11.26.2 (No UPSC) built, published and installed by self-update — 26 November 2026 (13:15)

The user said "when it complete then build and install" once the other session's MP3 audio work was finished (its last
message, 13:00: 466 passed, 19 skipped; no file changed after 12:57).
- **Tests:** 466 passed, 19 skipped (full suite, 13:08).
- **Build:** the other session's 2026.11.26.1 output was moved (not deleted) to `dist/kept-20261126-1-noupsc/`, then
  `build_macos.py --without upsc --zip --publish --notes "…MP3…Raju and Riya…"` → 2026.11.26.2, zip 691,633,093 bytes,
  SHA-256 2c3825c6…6c92, Drive file 1LlPAMEVG57h-2CyNuJ0xqJaTnilnLv1a in "NoteCraft Mac updates". `lameenc` is in the bundle's libs.
  Log: `_build/build_macos_20261126_2.log`.
- **Install by the app's own update:** Check for updates (POST /update/check) → downloaded and checked in 2 min →
  no run or job active → Install update at 13:14 → reopened 13:15 as 2026.11.26.2 ("Updated to 2026.11.26.2.");
  backup `~/.note_studio/update_backups/NoteCraft-2026.11.26.1.app`. The startup "Sign in" message cleared on the next check.
- **Gate:** compare says STOP only because the one kept backup rotated (old `NoteCraft-2026.11.25.2.app` replaced by
  the 2026.11.26.1 one, by design); otherwise only `note_studio.db` changed, nothing lost, no original touched,
  engines have no diff against HEAD. Not committed (the tree still holds both sessions' uncommitted work).

## Audio notes as MP3 — 26 November 2026

The user: "okay give me mp3", after being offered the `lameenc` library (an install, no program) or an MP3 voice route.
- `lameenc` 1.9.0 (LGPL; a 126 kB wheel with LAME inside) was installed into `.venv`; the Mac build bundles
  `.venv`'s packages. It is in `requirements.txt` for the Windows builder's environment. No ffmpeg or other program.
- `audio/voice.py`:
  - `mp3_of()` writes the joined PCM as MP3: mono, 44.1 kHz (MPEG-1, like the reference episode), 96 kbps,
    quality 2. That is about 11 MB for 15 minutes; the sample was 14.6 MB at 128 kbps stereo.
  - `join(..., mp3=True)` is used for the episode only. Saved parts stay lossless WAV, so a reused part is never
    encoded twice.
  - Without the library the episode is a WAV, and the quality report says so.
- Registry "You get" says MP3. Tour `2026-11-26-audio-mp3`: MP3 audio, and the reference sound (Raju and Riya).
- Tests: `test_audio_notes.py` 21 (+1: MP3 frames, size at 96 kbps, the WAV fallback). Full suite **466 passed,
  19 skipped**.
- The installed app (2026.11.26.1) still writes WAV until the next build.

## "Bsc Nursing Notes": 16 more rows made on 2026.11.26.1 (853 of 878 rows have a Doc) — 26 November 2026 (midday)

The user shared the 14 unreadable sources and said to make the remaining rows once the other session had built and
installed 2026.11.26.1 (it has the link retry, code-block marker and Drive rate-limit fixes; checked in the bundle).
- **The tab changed overnight:** one row near the top was removed, so every row after it moved up by one (old 114 is
  now 113), and a new row 879 ("Communication and Utilization of Research") was added. All 837 made Docs were still
  in column P (checked by Doc id against every done run item), so nothing was lost; the app writes a link by
  matching the source Doc, not only the row number.
- **Run 14** (app, Sheets lane, 3 at a time; 12:47–12:56; ₹51.62): rows 113, 251, 255, 286, 314, 327–330, 334,
  338–341, 343, 345, 347–349, 352, 376, 383, 384, 398, 410, 416, 431, 461, 462, 469, 470, 478, 486, 688, 691, 706, 817,
  829, 840, 841, 879.
  - **16 made:** 13 of the 14 newly shared rows, the 2 code-block rows (now 410 and 688) and the new row 879.
    Row 251 (Myocardial Disorders) is a whole unit: 13 tabs, 100 pages, ₹30.12.
  - **25 not made, nothing spent:** 23 have a Google Docs equation (327–330, 334, 338–341, 343, 345, 347–349, 352,
    383, 384, 486, 706, 817, 829, 840, 841; row 341 was one of the unshared ones and turned out to have an equation),
    and 2 have a drawing (376, 691).
  - **5 flagged:** 251 ("Mostimportant"), 398 and 469 (raw LaTeX in the source), 478 (source typos `20{-22G`, `→$`)
    are the sources' own text. 462 is a real layout point: the "Dysplasia (Pre-malignant)" table row splits across the
    page and leaves page 2 almost empty.
- The old unlinked failed-check Docs for these two code-block rows (made in run 11/12) are still in Drive; trash them only if the user says so.

## Audio notes follow the team's reference episode — 26 November 2026

The user downloaded their audio-notes sample ("WhatsApp Audio 2026-11-25 at 5.13.21 PM.mpeg") and asked to take it as
the reference.
- **The file, read for free:** MP3, 15 min 14 s, 128 kbps, 44.1 kHz stereo, 14.6 MB. Its tag shows an M4A
  converted by ffmpeg (Lavf), likely a NotebookLM download sent over WhatsApp.
- **Heard once** by PW AI (Gemini 3.7, the NoteCraft sign-in; the user approved; ₹4.79):
  `_build/audio_reference_20261126.py` → `.json` (transcript, speakers, segments, delivery) and `.txt`.
  - A is a young man: he opens and asks, recaps with analogies. B is a young woman: she explains most and sums up
    lectures. Names are never said; the teacher is "Amit Sir".
  - 170 turns, 2,823 words (about 185 a minute), a median of 16 words a turn, with many 1–3-word reactions
    ("Wahi toh.", "Sahi baat.", "Mhm."), fillers and laughs.
  - Formulas are said "W is equal to F dot s", "F is equal to minus dU by dx".
  - The flow goes lecture by lecture and ends with praise of the teacher's notes and a confident wrap-up.

**Changed** (code; tests pass; not built)
- `audio/script.py` (`audio-script-v2`):
  - each friend's gender, with Hindi verb agreement;
  - roles from the sample;
  - short turns with quick reactions in between;
  - fillers, and laughs written as "haha";
  - formulas said the classroom way;
  - which lecture each idea came from;
  - 185 words a minute and 16.6 words a turn, so 15 min is about 2,775 words in about 167 turns.
- `audio/reference_excerpt.txt`: 31 turns of the sample (the banter, the teacher's praise, lecture 1 and a formula).
  They are sent as manner only ("Never copy its content, sentences or opening"), with the run's friends and
  teacher in place of A, B and "Amit Sir".
  The team's prompt is unchanged; only its example names are swapped, as before.
- `audio/voice.py` (`audio-voice-v2`): the speaking style names each friend as a young man or woman (from the voice),
  with a brisk natural pace, quick reactions, light laughs and an urban Indian Hinglish accent.
- Defaults: Raju (Puck, male) and Riya (Kore, female). The prompt's "Raju aur Ram" were examples ("jaise"), and a
  woman's voice needs a woman's name. Both are editable under More options, with hints.
- Tests: `test_audio_notes.py` 20 (+1). Full suite **465 passed, 19 skipped**.
- **Not changed:** the audio is still WAV (about 43 MB for 15 min, against the sample's 14.6 MB MP3). MP3 without
  ffmpeg would need the `lameenc` library bundled into the app (an install), or a voice route that answers MP3
  (ElevenLabs or OpenAI, one line per call). This is the user's call.
- **Built and installed 2026.11.26.1, No UPSC** (the user: "build and install"). It also carries the Nursing
  session's three Google Docs fixes below.
  - The .4 build was moved to `dist/kept-20261125-4-noupsc/`.
  - `build_macos.py --without upsc --dmg --zip` → PACKAGE_OK. Log: `_build/build_macos_20261126_audio_ref.log`.
    - dmg: 956,334,044 bytes, SHA-256 `e930720a…599d4`.
    - zip: `NoteCraft_Mac_NoUPSC_2026.11.26.1.zip`, 691,499,534 bytes, SHA-256 `11df0859…ffd9a4`. Not published.
  - NoteCraft was idle (13 runs, nothing waiting or running) and was quit by a normal Quit.
  - Backups in `~/NoteStudio_backups/`: `note_studio-before-install-20261126-124634.db` (integrity ok),
    `categories-before-install-20261126-124634`, and the old app `NoteCraft-installed-20261125-4-noupsc.app`.
  - `ditto` → identical to the build. Reopened: v2026.11.26.1, signed in; `/audio` shows Riya and Kore.
  - Gate: nothing lost, no original touched. Changed: the database (app start). Drift clean; `engines/` no diff.
  - Note: other apps on this Mac (QBG One, Doubt Desk, QBG Data, Doubt Desk Data) also run a program named
    `DesktopLauncher`. Check that NoteCraft has quit by its PID or path, never by that name.

## "Bsc Nursing Notes" rows 108–879 made (837 of 877 rows have a Doc); 3 fixes in code — 26 November 2026 (night)

The user asked: "did you remember bsc nursing note continue the remaining note", then "start runing i will charge it".
Everything below ran from the installed app (2026.11.25.3, No UPSC), 3 rows at a time. PW AI, Gemini 3.7, no cap.

| Run | What | Made | ₹ |
|---|---|---|---|
| 11 | rows 108–879 (772) | 513, then stopped at 02:21 (see fix 1) | 1,118.59 |
| 12 | Try again from run 11 (259 rows; row 651's checked Doc reused) | 217 | 558.67 |
| 13 | rows 764 and 835 (Google's rate limit, fix 3) | 2 | 4.71 |

- **Total: 732 notes, ₹1,681.97.** The sheet check (free) shows 837 of 877 rows with a Doc in P. 40 are left.
- **40 rows without a Doc**, none of them paid:
  - **Source Doc cannot be opened by the NoteCraft account** (14): 114, 252, 256, 287, 315, 342, 399, 417, 432,
    462, 463, 470, 471, 479. These need sharing, or a correct link in the sheet.
  - **Google Docs equation in the source** (21): 328–331, 335, 339–341, 344, 346, 348–350, 353, 384, 385, 487,
    707, 818, 830, 841, 842.
    - Google gives no API (not even an export) for what is inside an equation.
    - The gaps sit at things like "High-flow [O₂?] via…" and "Delayed ([?]) / Rapid ([?])".
    - The content team must type them as text.
  - **Google Drawing / object without a picture** (2): 377, 692.
  - **Code block** (2): 411, 689. Fixed in code (fix 2). These need the new app, then Try again.
    - Each left an unlinked, failed-check Doc in Drive: 411 → `1r148YZU…`, and one for 689 in run 12.
- **Quality review: 120 made notes "need attention"** (139 points).
  - 71 "language" points (missing spaces and the like) and 33 "formula_render" points (raw LaTeX such as
    `$30^\circ$` or `\text{ mmHg}`, sometimes pasted twice) are the sources' own text. The Docs passed word for
    word, and 276 and 343 were checked against the source. Content is locked, so they are kept.
  - 35 "layout" points in 29 notes: 160, 169, 179, 249, 269, 276, 402, 405, 420, 426, 431, 449, 460, 464, 475,
    484, 499, 582, 594, 608, 655, 694, 703, 716, 719, 735, 750, 847, 855.
    - 23 are a heading at a page bottom before a table or box. Google ignores keep-with-next before a table, and
      headings already have it.
    - The rest: narrow table columns (269), a trailing empty page (276), a last line alone on a page (426, 484,
      594), a split flowchart (475), a cropped table picture (582), and a bulleted heading (655).
  - The full list is in the run folders' `result.json` → `quality`.
- **Fixes in code** (not in the installed app yet; they need a release):
  1. `gdoc_service.write_link()`: writing a row's link tries 3 times on a dropped connection or a busy Google.
     If it still fails, only that row fails ("Made and checked… Try again writes it"), not the run.
     - Run 11 stopped on "Connection reset by peer" while re-reading the sheet for row 651's link.
  2. `gdoc_source._clean()` drops U+E907, Google Docs' hidden code-block start/end marker. Docs will not insert it,
     so the word-for-word check failed on rows 411 and 689.
  3. `gdoc_writer.rate_limited()`: Drive's 403 "userRateLimitExceeded" waits and retries like a 429. The template
     copy now uses `_execute(..., outages=False)`; after a 5xx a copy may exist, so it is not retried.
  - Tests: +1 in `test_gdoc_app.py`, +2 in `test_typeset_gdoc.py`.
- Gate: nothing lost, no original touched. Changed: the database and token. New: 8,071 run files.
- Claude kept the Mac awake with `caffeinate -i -t 36000` during the run, and stopped it afterwards.

## Audio notes: a finished chapter's revision podcast — 25 November 2026 (evening)

The user wants audio notes once a chapter is finished: the day-wise lecture notes are merged, and two friends
revise the chapter in a podcast. The team does this today in NotebookLM, with the prompt in
`~/Downloads/Voice Note.docx`. The user's choices:
- Later the lectures come from a sheet; for now they are uploaded by hand in the app.
- "dont use local ffmpeg use ai for this".
- An "Audio notes" section in the Make notes menu (the user sent a screenshot).

**Built** (code only: not committed, not built, nothing paid; the user will test it)
- `note_studio/audio/`:
  - `prompt.txt`: the docx text word for word (SHA-256 `e45783f0…`, pinned by a test). Only its example names
    change per run: "Rahul Sir" becomes the Teacher name, "Raju aur Ram" the friends' names.
  - `chapter.py`: PDFs joined in lecture order (Lecture 2 before 10) with a bookmark each. PW AI gets a lighter
    copy when the join is over 40 MB.
  - `script.py`: the system text asks only for a voice-readable form (two speakers, spoken words only) and the
    length. Gemini 3.7 writes JSON lines, then a second call checks every line against the notes. A correction
    is placed only where it fits; topics left out are listed. The script is also plain text ("Raju: …").
  - `voice.py`: groups of about 1,800 characters, each spoken in one native Gemini call with two voices
    (`gemini_native`, `speechConfig.multiSpeakerVoiceConfig`).
    - If PW AI refuses that request (4xx), the rest is spoken line by line through `gemini_tts`.
    - PCM is joined into one WAV with Python's `wave` module; an MP3 answer is joined as frames. No ffmpeg.
    - Parts are saved under a fingerprint of their lines and voices, so Try again or a fixed script pays only
      for changed parts.
- `typeset/ai.py`: `Session.speech()` / `speech_line()` (same retries, budget and sign-in stops) and `audio_of()`.
- `engines/audio.py`: join → script → check → voice.
  - "After I check the script" stops after the check.
  - A run stopped at the voice keeps its script, and Try again reuses it.
  - Outputs: `<chapter> Audio notes.wav`, `… Audio script.txt`, `… merged notes.pdf`, `Quality report.json`.
- `audio_service.py`: the whole chapter is one queue item and one run (source `audio`). Also: Make the audio
  from a fixed script (a new voice-only run, which reuses unchanged parts), and Try again.
- Registry `audio_notes` (engine `audio`):
  - Models: Gemini 3.7 for the script and check; voice `gemini-3.1-flash-tts-preview` then `gemini-2.5-flash-preview-tts`.
  - Hinglish only (`own_languages`).
  - Form options: teacher name, chapter, length 10/15/25 min, when the audio is made; under More options the
    friends' names and voices (12 Gemini voices).
- Categories: every category offers it by itself (last in its list). Settings → Categories can stop offering it
  (`"offer_audio": false`, `.bak` first). A category whose own types are all missing (UPSC in the smaller
  installer) offers nothing.
- Pages:
  - Make notes menu → Audio notes (`/audio`, the New notes form with the type fixed); also a type card on New notes.
  - Run page: an audio player, the script in a box with Make the audio, and Start another goes to `/audio`.
  - Settings → AI models has the "Speaking the script" stage.
  - Tour `2026-11-25-audio-notes`; guides for `/audio`, `/new`, `/runs` and `/settings`.

**Tests and gates**
- 461 passed, 19 skipped (the baseline this afternoon was 440). `tests/test_audio_notes.py` is new (19).
  `test_note_types`, `test_gdoc_app` updated: types now end with `audio_notes`, and the newest tour is the audio one.
- Looked at in a scratch copy (port 3299, scratch data, fake PW AI): `/audio` and a finished run's page.
- `data_guard` compare (`_build/before_audio_notes_20261125.json` → `after_…`): nothing lost, no original touched.
  - New: 29,421 files, all `~/.note_studio/update_backups/NoteCraft-2026.11.25.2.app`. The installed app updated
    itself to 2026.11.25.3 during the session.
  - Changed: the database and the token (the running app). Drift clean; `engines/` no diff.

**Not known until the first real run** (needs the user's go: it is paid)
- Does the proxy's `/api/gemini/native` route accept the speech models with `speechConfig`? If not, the line-by-line
  route is used, if `/api/gemini/tts` answers. Its answer shape is guessed (`result.audio_base64`); `audio_of`
  also reads Gemini's inline data.
- How Gemini's voices sound reading romanised Hinglish. Sarvam and ElevenLabs routes exist in `pw_access`, but
  are not wired.
- Size: WAV at 24 kHz is about 2.9 MB a minute (15 minutes ≈ 43 MB). MP3 needs a route that answers MP3.
- Next: the sheet as the source of a chapter's lectures.

**Built and installed 2026.11.25.4, No UPSC** (the user: "build and install"; then "Quit it and install")
- The .3 build was moved to `dist/kept-20261125-3-noupsc/` (app, dmg, zip).
- `build_macos.py --without upsc --dmg --zip` → PACKAGE_OK. Log: `_build/build_macos_20261125_audio.log`.
  - `dist/NoteCraft.dmg`: 962,225,163 bytes, SHA-256 `d3c3d16f…a23e8e6`.
  - `dist/NoteCraft_Mac_NoUPSC_2026.11.25.4.zip`: 691,491,826 bytes, SHA-256 `94f4da1a…3052c`, carrying the
    update pop-up notes.
  - The built app holds `note_studio/audio/` (prompt byte-identical) and `audio_service.py`.
- **Not published.** `--publish` was refused by the permission check (an upload the user had not asked for), so the
  Mac release folder still holds .3. To publish later: `build_macos.py --publish` per the section below, or upload
  that zip.
- Install:
  - The user's NoteCraft .3 was idle (no run or queue item waiting or running). It was quit with their OK, by
    a normal Quit (`osascript … quit`).
  - Backups in `~/NoteStudio_backups/`: `note_studio-before-install-20261125-182025.db` (integrity ok, 10 runs),
    `categories-before-install-20261125-182025`, and the old app `NoteCraft-installed-20261125-3-noupsc.app`.
  - `ditto` → `/Applications/NoteCraft.app`; `diff -rq` shows it identical to the build. Opened: port 3100 answers
    v2026.11.25.4 and is still signed in.
  - The live app shows Make notes → Audio notes; `/audio` offers B.Sc., Foundation, NEET-JEE and Nursing (no UPSC
    in this edition). Settings has the switch and the "Speaking the script" stage.
- Gate (`_build/before_install_audio_20261125.json` → `after_…`): nothing lost, no original touched, nothing new.
  Changed: the database and the token (app start). Drift clean; `engines/` no diff.
- Nothing was committed. The tree also holds the other session's uncommitted Mac-update work (see the next section).

## Mac app: No UPSC edition that updates itself (2026.11.25.2 → .3 proven) — 25 November 2026 (evening)

The user asked: "is auto update is workin on this app", then "i dont want that version it was with upsc exclude it
then make it for auto update".

**Why it did not work on the Mac**
- The updater was QBG One's Windows flow: `NoteCraft_Setup_<v>.exe` from the team release folder, run by PowerShell.
  It switched itself off unless `NoteCraft.exe` was found.
- The team folder (`1vQXzi…`) is not shared with the NoteCraft sign-in on this Mac.
  - Drive answers an empty list for a folder you cannot see, so the app said "Up to date". It now says the folder
    is not shared.

**What was built**
- `version.setup_name(edition, mac=True)` gives `NoteCraft_Mac[_NoUPSC…]`. `version.mac_app_root()` finds the
  `.app` this Python runs inside.
- `updater.py` on the Mac app (`MAC = version.MAC_APP`):
  - looks for `NoteCraft_Mac_<edition>_<v>.zip` (never a Windows `.exe`, never another edition);
  - `installed_root()` is the `.app`, so the 5-minute background check and download run;
  - the download is refused unless Drive's SHA-256 and size match and the file starts `PK`;
  - `install()` → `unpack_mac()` unzips with `ditto` next to the download and checks the version, edition,
    launcher and runtime. Then the zip is deleted.
  - `MAC_HELPER` (`/bin/sh`, its own session) waits for NoteCraft's own programs to end (matched by program path
    via `ps comm`, never by command line) and moves the old app to
    `~/.note_studio/update_backups/NoteCraft-<old>.app` (one backup kept). It then moves the new app in, opens it
    and writes `exit N` to `<log>.result`.
  - Any failure puts the old app back and opens it. Log: `$TMPDIR/notecraft_update/install_<v>.log`.
  - When the first check at start-up runs before the sign-in is back, it tries again in 30 s, not 5 min.
- `update_delivery.py`: the file ending and first bytes come from the updater (`.zip`/`PK` on the Mac).
- Settings → Updates: "The Mac release folder", and a Mac hint.
- What's new tour `2026-11-25-mac-updates`, shown only in the Mac app.
- `packaging/build_macos.py`:
  - `--without upsc` (and/or `pw_books`) uses the Windows builder's `edition_release`. It leaves out that
    engine's code, libraries and wrapper; `packaged()` is the file filter.
  - `--zip` writes `dist/NoteCraft_Mac_NoUPSC_<v>.zip`.
  - `--publish [folder link]` uploads it as the NoteCraft sign-in and checks the SHA-256. The folder id is in
    `packaging/macos_release.json` and is built into the Mac app's `release.json` "releases". The project's
    `release.json` keeps the team (Windows) folder.
  - The build's own temporary folder had overwritten the release-folder variable. It was renamed to
    `release_folder`; 2026.11.25.3 was then uploaded with the same `publish()`.
- Mac release folder: "NoteCraft Mac updates" in the NoteCraft sign-in's My Drive, id
  `1NomCqCouPrJwwkl7UzL-OrMGTc__pUMN`. It is private (owner only).
- Tests: `tests/test_mac_updates.py` (12, with real `ditto`/`sh` on synthetic apps). **442 passed, 19 skipped.**

**Builds and the proof** (the user's go: "Yes, quit it now")
- 2026.11.25.2, No UPSC: 1.8 GB app (the full one is 2.6 GB). Kept as `dist/NoteCraft-20261125-2-noupsc.app`.
  - Installed by hand. The user's own NoteCraft (opened at 12:17, nothing running) was quit with their OK.
  - Backups: `~/NoteStudio_backups/note_studio-before-install-20261125-171316.db` and
    `NoteCraft-installed-20261125-1-full.app`.
  - New notes no longer offers UPSC; Nursing is still there.
- 2026.11.25.3, No UPSC: `dist/NoteCraft.app`, `dist/NoteCraft.dmg` (946,780,596 bytes, SHA-256 `ae8fdc3a…`), and
  `dist/NoteCraft_Mac_NoUPSC_2026.11.25.3.zip`.
  - The zip is 691,389,297 bytes, SHA-256 `a6f99e68…31675`, published as Drive file `1EcoIJKlt2QExII2aMoGz5oBe9O4ftjXP`.
- The installed .2 found .3 by itself at 17:18:53 and downloaded it in 2 min ("ready"). Install update was pressed
  at 17:21:05.
  - The app closed at 17:21:35 after unpacking, the helper swapped it (`exit 0`) and it reopened at 17:23:12.
  - "Updated to 2026.11.25.3." The sign-in came back; .2 is kept in `update_backups`.
- **Bug found by the proof, fixed in code, NOT in the installed .3:** the helper matched processes with `pgrep -f`
  on the app path. Claude's own watch loop named that path, so the helper waited 90 s and then killed that loop.
  - The fix matches by program path, with a test in which a process that only names the app is left alone.
  - The first update from .3 still uses .3's helper. Do not run commands naming
    `/Applications/NoteCraft.app/Contents/` while it installs.
- Gate: nothing lost, no original touched. Changed: the database and token. New: the 29k files of the kept .2
  backup. Engines: no diff against HEAD.

**Another session was working in the tree at the same time** (an "Audio notes" feature, uncommitted, about 20
files, `note_studio/audio/`).
- Both builds above were made before those edits; checked: no `audio/` and `ai.py` equals HEAD.
- `settings.html` and `whats_new.py` hold both sessions' changes.
- **Do not build or commit the whole tree while that work is unfinished.** A Mac build copies the working tree.
  Commit only this section's files and hunks.

**Releasing the next Mac version:**
`.venv/bin/python packaging/build_macos.py --without upsc --dmg --publish --notes "fix one; fix two"`.
Move `dist/NoteCraft.app`, `.dmg` and the old zip aside first.

## Mac build gets its own version (2026.11.25.1); the 24 Nov fixes installed — 25 November 2026

The user sent a screenshot of the installed Mac app's account menu: "Version 2026.11.19.1 · Development copy". They
asked: "after new build also update the version name on frontend just like you are doing on qbg one and note craft".
- Cause: only the Windows builder (`build_installer.py`) gave each build a new `YYYY.M.D.N`.
  - `build_macos.py` copied the project's `release.json` as it was.
  - `version.CHANNEL` knew only the Windows install layout, so the Mac app called itself a development copy.
- `packaging/build_macos.py`:
  - `mac_release()` gives the next version after the project's `note_studio/static/release.json`: the same day is
    N + 1, a new day is .1. It keeps the release folder id.
  - The version goes into the app's `release.json` and `Info.plist` (`CFBundleShortVersionString`/`CFBundleVersion`).
  - It goes into the project's `release.json` only after the package check passes, so the next Mac or Windows build
    counts on from it.
- `note_studio/version.py`: `mac_app()` recognises the app's own runtime
  (`NoteCraft.app/Contents/Resources/runtime`), and `CHANNEL` becomes "Mac app".
  - `INSTALLED` stays False on the Mac. The updater's own check (`installed_root`, NoteCraft.exe) is unchanged.
- What's new tour `2026-11-25-gdoc-again`:
  - Try the unfinished rows again;
  - why a row did not finish;
  - long notes finish.
- The Runs page guide has a step for Try the unfinished rows again.
- Tests: +2 in `tests/test_installed.py`; `test_gdoc_app` updated for the new tour. **430 passed, 19 skipped.**
- Build (user's go: "after new build"):
  - The previous build was kept as `dist/NoteCraft-20261124b.{app,dmg}`.
  - New `dist/NoteCraft.dmg`: 1,357,573,476 bytes, SHA-256
    `225426a38403eaaf5dba2402ca148d2b9a9c0c4ce01129f52df79fcb5dd26fbc`.
  - PACKAGE_OK. Log: `_build/build_macos_20261125.log`.
- Install:
  - Backups: the database (`~/NoteStudio_backups/note_studio-before-install-20261125-105442.db`, integrity ok) and the
    categories.
  - Nothing was waiting or running. Claude quit the copy it had opened itself on 24 Nov at 22:07.
  - The old app is kept as `~/NoteStudio_backups/NoteCraft-installed-20261124b.app`.
  - `ditto` → `/Applications/NoteCraft.app`; `diff -rq` shows it identical to the build.
  - Reopened. The sign-in came back by itself, and the menu shows "Version 2026.11.25.1 · Mac app".
- Gate:
  - Compare: nothing lost, no original touched. Changed: the database and the sign-in token (app start).
  - Engines: no diff against HEAD. Drift still says STOP on this Mac only because the originals are not here.
- This build has every fix from the section below: parts, the complete-PDF check, resume, Try again, failure reasons.

## 100 more "Bsc Nursing Notes" rows (2–107 all done); long tabs, cut-short exports, Try again — 24 November 2026 (night)

The user asked: "make the next 100 rows from the sheet", then "and from the starting". So the run covered the first
100 rows without a Doc from row 2: rows 2–15 and 22–107. Paid PW AI, Gemini 3.7, no spend cap.

**Free size check first:** 15 rows are a whole unit in one tab of 900–3,743 paragraphs: 2–5, 7, 8, 11, 13, 73–76, 78–80.
- The formatting call caps its answer at 12,000 tokens (about 600 choices), so those rows needed a fix.

**Runs** (all show in the app's Runs page)

| Run | What | Made | Time | ₹ (recorded) |
|---|---|---|---|---|
| 5 | 85 normal rows, from the installed app (3 at a time) | 84 + 1 failed (row 86) | 43 min | 180.89 |
| 6 | 15 long rows, project code (`_build/bscn_long_rows_20261124.py`, 2 at a time) | 12 + 3 failed (rows 2, 3, 7) | 69 min | 249.22 |
| 7 | Try again for rows 2, 3, 7 (`_build/bscn_retry_20261124.py`) | 3; the Docs of run 6 reused, no new formatting | 3 min | 24.15 |
| 8 | Try again for row 86 | 1 | 1 min | 1.28 |

- Not recorded in run 6 (old code): rows 2/3/7 formatting, ₹30.16. Not recorded in run 5: row 86's first formatting
  (small).
- **Total ≈ ₹487** for 100 notes.
- Sheet check: rows 2–107 all have a distinct Google Doc link in P (105, with the 5 from earlier). Next: row 108.
- Sign-in: after the reinstall, the app's one-time silent restore failed and a sign-in press timed out. Claude restarted
  its own idle copy of the app and the restore worked.
  - Suggestion: retry the silent restore later instead of only once.

**Fixes in the project code** (NOT yet in the installed app, not committed)
- `word_source.style`: a reference over 500 paragraphs (`STYLE_PART`) is formatted in parts.
  - Each part is saved as `word_styles_part-NN.json`, so a retry pays only for missing parts.
  - Each part may only choose for its own paragraphs; a reference of 500 or fewer still makes the one call it always did.
- `gdoc_make.export_tab`: accepts only a complete PDF (`complete_pdf`: `%%EOF` and pypdf opens it).
  - Google's export of three ~100-page tabs came back cut short, and the quality step failed on "EOF marker not found".
- `gdoc_make.reusable`: a retry in a folder whose earlier attempt wrote and checked the Doc carries on with that Doc
  (same source revision, still in Drive); it is checked word for word again. No duplicate Docs.
- `gdoc_service`:
  - A sheet run's "Try the unfinished rows again" (`retry_sheet`; payload `again_from` copies each row's saved folder).
  - A failed row reports its paid formatting (`spent.json`) and a short reason, e.g. "Google answered 400: …".
  - Full errors go to `~/.note_studio/logs/gdoc.log`.
- Tests: 428 passed, 19 skipped (+3 in `test_typeset_word.py`, +4 in `test_gdoc_app.py`).

**Quality flags, checked by hand.** Content is fine everywhere; the word-for-word check passed on every Doc.
- Checker misreads (the source and the Doc have the spaces): rows 8, 54, 57, 60, 86, 103 and 104, plus row 2's
  "diamond-shaped" (a normal line-end hyphen).
- Source issues, kept: row 2 "opposites.directional" and "human bod"; row 3 heading joined into a bullet and a
  "460 × 300" string; row 11 a bullet ending in ","; row 23 "Microminererals".
- Layout points worth a look:
  - row 31: a small diagram;
  - row 38: a heading left at a page bottom, above its table;
  - row 39: ion signs breaking in narrow table cells, and one bullet alone on the last page;
  - row 57: a flowchart split across pages.
- Gates: compare `_build/before_bscn_100_20261124.json` → `after_…`: nothing lost. 1,709 new files (runs 5–8);
  changed: the database and the token.

## B.Sc.-style Google Docs from the app (New notes + Sheet automation); 5 "Bsc Nursing Notes" rows made — 24 November 2026

The user reported that B.Sc.-style notes "were not made directly from the app", and that Sheet automation had no
option for them either. Both were true: the 14 Nursing Docs of 16–17 Nov were made by `_build/` scripts.
They then gave the sheet ("Notes Testing") and asked for 5 notes first, then the app. Their words: "the doc file
content doesn't miss, that was already a final notes, I have to just design it like you did for B.Sc. Nursing".

**The 5 notes** (paid, Gemini 3.7, no spend cap; ₹13.73 in all)
- The sheet has a new tab, **"Bsc Nursing Notes"** (gid 689523849, rows 2–879).
  - Its links are plain hyperlinks; Sheet1 used smart chips.
  - Every source Doc there has **one tab**.
- Free preflight of rows 2–30 (`_build/nursing_bscn_batch_20261124.py preflight`):
  - rows 9, 12, 14 and 15 have exactly the content of Docs already made from Sheet1;
  - rows 2–8, 10, 11 and 13 are the Sheet1 units merged into one long tab (row 3: ~2,200 paragraphs, ~120 pages);
  - rows 16, 17, 18, 20 and 21 are the first topics never made, so those were made.
- Results:

  | Row | Topic | Pages | Quality | ₹ |
  |---|---|---|---|---|
  | 16 | Clinical Enzymology | 13 | passed | 3.57 |
  | 17 | Introduction to Nutrition | 24 | reviewer misread "ofthe" (the PDF text and source have "of the") | 4.60 |
  | 18 | Carbohydrates & Energy | 9 | passed | 1.97 |
  | 20 | Proteins | 8 | passed | 1.79 |
  | 21 | Fats | 8 | passed | 1.80 |

  - All rows: word-for-word check OK, watermark and logo on every page, link in column P, editable by anyone at pw.live.
  - Summary file: `output/gdoc/bscn_batch_20261124.json`.
- **Lesson:** the batch shared one Google client across threads. httplib2 is not thread-safe, and sharing rows 20–21
  failed with an SSL record-layer error; they were finished one at a time.
  - The app's maker now gives every thread its own clients (`gdoc_make.Google`).

**In the app now** (new note type `typeset_gdoc`, "Google Doc with tabs (B.Sc. style)", Gemini 3.7 only)
- `note_studio/typeset/gdoc_make.py`: the make script's steps as a library.
  - Steps: read the source, AI formatting per tab, copy the template, write, verify, last-page fixes, watermark/logo
    check, quality, optional domain sharing.
  - The template record is `~/.note_studio/gdoc/template.json`, seeded with the 34-tab template.
  - Plain-words `GdocError`; a Doc left half-written by an error is put in the bin.
- `note_studio/gdoc_sheet.py`: reads a tab's rows (hyperlink, chip, linked text or plain link) and writes a link.
  - It never writes over a filled cell or into a row whose link changed.
  - A missing "Google Doc (B.Sc. style)" column is added only if `sheets_bridge.columns.Layout` reads the tab the same.
- `note_studio/gdoc_service.py`:
  - New notes: paste Google Doc links (one Notes-lane run each, source `gdoc`; Try again works).
  - Sheet runs: queue kind `gdoc_sheet` in the Sheets lane; 3 rows at a time; one run with a row table;
    Stop after these rows.
- Pages:
  - New notes asks for "Google Doc links" for this type.
  - Runs shows "Open the Google Doc".
  - Sheet automation has a "Google Docs from a sheet (B.Sc. style)" card: Check rows (free), Make Google Docs.
  - Settings → Categories has "Offer Google Docs" for B.Sc.-style categories (`.bak` first).
  - Tour `2026-11-24-gdoc-bsc`; guides for New notes, Sheet automation and Settings.
- Free real check, read-only: the app code read the real tab (column P; rows 16–21 done) and read the Vitamins source.

**Tests and gates**
- Tests: 421 passed, 19 skipped (404 + `tests/test_gdoc_app.py` 17). `test_note_types` lists the new ready type.
- `data_guard` compare (`_build/before_nursing_5_20261124.json` → `after_…`): nothing lost, no original touched.
  The only change is the Google token refresh.
- `drift` says STOP on this Mac only because the originals (`~/Downloads/shortnotes-core` …) are not here.
  `git diff HEAD -- engines/` is empty.

**Open**
- Rows 2–8, 10, 11 and 13: remake them from the merged one-tab sources, and if so, split them into one tab per topic?
  It is the user's call. One ~120-page tab is a large single formatting/quality call.
- **No Settings step any more** (after the install, the user asked "why it was not directly on sheet automation page").
  - The card said "No category makes Google Docs yet": this Mac had no Nursing category, and a category had to switch
    Google Docs on in Settings first.
  - Nursing was added to this Mac's data the way the Settings form does (`category_admin.add`): 30 subjects from the
    "Bsc Nursing Notes" tab, English/Hindi/Hinglish, both B.Sc. types. The running app showed the card at once.
  - Code: `categories.gdoc_offered()` / `type_ids()`. A category whose B.Sc.-style notes carry the PW logo (Nursing,
    any category added from Settings) offers Google Docs by itself; Settings can switch it off (`"offer_gdoc": false`).
  - The built-in B.Sc. Wallah keeps its unbranded look until switched on, since the Doc template carries the PW watermark.
  - Sheet automation has a "Google Docs from a sheet (B.Sc. style)" button at the top. Tests: 421 passed, 19 skipped.
  - Pushed for the Windows build (`c6a9efb`).
  - Rebuilt and reinstalled on the Mac at the user's request ("yes rebuild and reinstall it"):
    - The earlier build was kept as `dist/NoteCraft-20261124a.{app,dmg}`.
    - New `dist/NoteCraft.dmg`: 1,350,575,867 bytes, SHA-256 `aabac36627138434b3c32ecf1a1ba3fdf3963d9a66e9a12d6cd59b75a4911340`.
      Log: `_build/build_macos_20261124b.log`.
    - Claude quit the idle NoteCraft it had opened itself (PID 75023).
    - Backups: `note_studio-before-install-20261124-214648.db` (ok, 4 runs), its categories, and the replaced app
      `NoteCraft-installed-20261124a.app` in `~/NoteStudio_backups/`.
    - The installed app is identical to the build; PACKAGE_OK; reopened. The live pages show the top button,
      Nursing in the card, and the Google Doc type on New notes.
    - `data_guard` compare: nothing lost. New: the Nursing pack and `gdoc/template.json`; changed: the database and token.
- Template Doc: shared with PW as viewer on 24 Nov, so other installs can copy it.
- **Installed on the Mac (same evening, the user said "yes install it and share the template with pw.live"):**
  - The user quit the old app; it was idle.
  - Backups in `~/NoteStudio_backups/`: `note_studio-before-install-20261124-210308.db` (integrity ok, 4 runs),
    `categories-before-install-…`, and the old app `NoteCraft-installed-before-20261124.app`.
  - `ditto` of `dist/NoteCraft.app` → `/Applications/NoteCraft.app`; `diff -rq` shows it identical; PACKAGE_OK.
  - Opened; port 3100 serves the new card, switch and guide; still 4 runs.
  - `data_guard` compare: nothing lost. Changed: `note_studio.db` (app start) and the token; new: `gdoc/template.json`.
- **Template shared:** the domain is now a viewer (link only, not discoverable). Google lists it under PW's primary
  domain `physicswallah.org`, which covers pw.live accounts.
  - So `share_with_domain`'s "already editable" check, which compares with "pw.live", never matches: it re-creates
    the permission, which is harmless.

**Mac build** (the user asked "build the app")
- The previous build was kept as `dist/NoteCraft-before-20261124.{app,dmg}`.
- `packaging/build_macos.py --dmg` gave `dist/NoteCraft.app` (PACKAGE_OK) and `dist/NoteCraft.dmg`:
  1,353,318,287 bytes, SHA-256 `0156c5ae6b857c289fa3fda9eb3123f9ff7419aed280910073cbdca93e4499e3`.
  Log: `_build/build_macos_20261124.log`.
- The bundled runtime, run on a scratch data folder, showed the new New notes page, Sheet automation card and
  Settings switch (PACKAGED_PAGES_OK).
- The version label is unchanged; only the Windows builder bumps it.
- Committed and pushed to `codex/macos-windows-compatibility` so the user can build the Windows installer.

## GitHub update on Windows; QBG One's Google sign-in; 2026.11.20.1 built and installed — 20 November 2026

**What the user asked (Windows PC):**
- Check the GitHub update, test it, fix the reported issues, then build and install.
- Mid-way: "leave UPSC part and keep everything same from the github".
- After seeing Google's "hasn't verified this app" page (developer pkeducation511@gmail.com): use QBG One's login credential and remove the old one.

**Merged:**
- Local `main` fast-forwarded to `origin/codex/macos-windows-compatibility` @ `19a087d` (PR #1, 26 commits).
- The fixes below are uncommitted. Nothing committed or pushed.
- GitHub CI never ran the last commits: the account's billing/spending limit blocked the jobs.

**Sign-in: QBG One's Google client, the old one removed**
- Old: `short-notes-automation` (`1036568197198-…`, Desktop), taken from `shortnotes-core/client_secret.json`. It is the unverified app.
- New: QBG One's Web client (`195954488363-…`, callback `http://127.0.0.1:8765/auth/google/callback`). It is the same project the Mac NoteCraft signs in with.
- On this PC it was built from QBG One's installed `deployment.json` and saved through `google_registration.save` to `~/.note_studio/google-client.json` (DPAPI). Script: scratch `use_qbg_registration.py`; no plaintext copy kept.
- `old_app.environment` and `signin.registration_ready` no longer fall back to the Short Notes original's registration. That file itself is untouched.
- The builder carries `paths.signin_registration()`. It decrypts the protected file, accepts Web registrations, and takes `--registration FILE`. The installed `deployment/client_secret.json` is now QBG's.
- The old saved login in the shared `~/.shortnotes_bridge/tokens/89bee3….json` is kept, because the old Short Notes exe uses it.
  - NoteCraft ignores it (`_load_cached` client mismatch).
  - A new sign-in is saved beside it as `89bee3….protected.json` (DPAPI).
  - Every user signs in once after this update; the tour says so.

**Other fixes:**
- **Google registration from the app.** `note_studio/google_registration.py` adds `POST /settings/signin/registration` and a file chooser on the sign-in card (Settings and `/signin`). It refuses tokens and non-Google endpoints and keeps a `.bak`. Sign-in uses the file without a restart. `scripts/configure_google.py` uses the same checks.
- **`Start NoteCraft.bat`:** uses `.venv` if present, else a Python that already imports fastapi/uvicorn/jinja2 (this PC), else runs setup. Checked with a stand-in app: no install on this PC.
- **Kit 2026-11-18 timeouts (kit file untouched):**
  - Short Notes' `pw_openai` keeps its 30 s–15 min GPT limits, through a context variable on a once-wrapped `pw_access._post`.
  - PW Books' `ai_client.kit_call` does the same for its default 120 s and the `model_router` 20 s probe.
- **PW Books stand-alone app:** `app.py` sign-out clears `_sessions`; diagnostics read `PROXY_BASE_URL`.
- **Engine tests moved to the new kit's contract:** PW Books `test_pw_kit_contract.py` and `test_auth_refresh.py`, Short Notes `test_sheets_bridge.py`. The new `ENGINE_COPIES` entries each give a reason.
- **Small fixes:**
  - `whats_new.js`: `"use strict"` is the first statement again.
  - `setup.py --dev` installs `requirements-browser.txt`.
  - `test_macos_credentials` no longer flakes on the conftest home folder.
  - Tour `2026-11-20-signin-first`; `/signin` and `/settings` guides; CROSS_PLATFORM note.

**Left exactly as on GitHub (user): `engines/upsc` and `engines/notes_qc`.**
- With the new kit, 4 UPSC engine tests fail:
  - 3 in `test_auth_session` read `pw_access._session`;
  - `test_robustness_fixes` timeout test.
- Their stand-alone apps' `proxy_session._seed` would raise AttributeError: Streamlit sign-in, and QC `run_cli --session`.
- NoteCraft's `engine_main` path does not use any of these.

**Tests** (logs `_build/github_update_20261120_*`):

| Suite | Result | vs `main` |
|---|---|---|
| NoteCraft | 434 passed, 5 skipped | — |
| Short Notes | 3 failed | same 3 as `main` |
| PW Books | 5 failed | same 5 as `main` |
| notes_qc | 219 passed | — |
| UPSC (its own `.venv`) | 4 failed | above |

The UPSC practice-builder and DPP-upload failures seen once are order/data dependent and identical on `main`.

**Gates:**
- Snapshots: `before_github_update_20261120` → `after_github_update_20261120` → `after_install_20261120`.
- Nothing lost, no original touched.
- Changed: `note_studio.db` and the shared token `89bee3…`, both refreshed by the installed app at start.
- New: `google-client.json`.
- Drift passes with the approved PW Books reference (`_build/github_update_20261120_drift_gate.py`; installed copy 81/81 against the record).

**Build** (`--without upsc --without pw_books --keep 1000 --keep-package`, no upload):
- `dist/team/2026.11.20.1-noupsc-nopwbooks/NoteCraft_Setup_NoUPSC_NoPWBooks_2026.11.20.1.exe`, 195,025,875 bytes.
- SHA-256 `3a9112eae2fd8657d296f93c81224dfab30dcf99cccd177fa448e84d814e3147`.
- Staged: `_build/2026.11.20.1-noupsc-nopwbooks-cb2c4h0j`.
- All builder checks passed: imports 50 + 48, clean package, `--check` with 13 pages, QC mock run.

**Install** (`_build/install_update_20261120.py`):
1. Backup of 36 runs and 251 files; idle confirmed.
2. Launcher 15148 closed through its own Quit (WM_CLOSE).
3. Silent installer 13:36:44–13:37:45, exit 0, no restart.
4. Restarted: launcher 21708, server 21312, :3100, version 2026.11.20.1.
5. Checks:
   - 323/323 app files identical to staging;
   - 12 pages 200;
   - `/signin` button enabled;
   - history tables identical; only `update_checked` changed.

**Not done (needs the user):**
- A real Google sign-in with the new client on Windows (works on the Mac).
- Commit/push to PR #1.
- Uploading the installer to the release folder.

## All 14 Nursing Google Docs made, shared with PW, last-page fixes — night of 16–17 November 2026

**Where things stand**
- All 14 rows of "Notes Testing" (rows 2–15) have their Doc in column P "Google Doc (B.Sc. style)". Totals: 115 tabs, 994 pages.
- Every tab's exported PDF shows the PW watermark and the header logo on every page.
- The quality check passed 103 of 115 tabs. The other 12 were checked by hand:
  - Source issues, kept exactly because content is locked:
    - UNIT-1 "produce", "human bod";
    - UNIT-2 "Respiratory bronchioles" has no bullet in the source, and the heading "Mechanism of Airflow…" is joined into a bullet in the source;
    - UNIT-3 "Sublingual papill";
    - UNIT-4 "Reply NEXT for .";
    - Unit 9: a missing ")";
    - Unit 10: a bullet ends with ",".
  - Reviewer misreads (the PDF text and the source have the space):
    - "ofthe";
    - "Attachmentfor";
    - "Wallthickness";
    - "Coat(".

**Sharing**
- The user asked that anyone at Physics Wallah can edit.
- `_build/nursing_share_20261116.py` adds a Drive domain permission: pw.live, writer, not discoverable.
- The batch's `finish` now does this after writing the sheet link.
- Report: `output/gdoc/sharing_20261116.json`.

**Edit guard**
- Uses Drive revisions (`make.edited_since`), not modifiedTime. Sharing bumps modifiedTime, which made the first fix run skip every note.

**Fixes after the batch** (formatting only; each was tested on throwaway Drive copies first)
- **Carbohydrates "CₙH₂ₙOₙ".** Lato has no ₙ or ₘ. `glyph_styles` sets characters missing from Lato in Noto Sans.
- **Blank last page** (UNIT-4 tab 10, UNIT-5 tab 1, Unit 9 tab 1).
  - Cause: the page was full to the footer, so Google's required last empty paragraph started a page of its own, even at 1 pt.
  - Text ending: `end_requests` now joins that paragraph to the last text paragraph. Google keeps the text paragraph's style, bullet and spacing.
  - Table ending: `full_page_requests` removes the first of a doubled spacer above the last table (Google refuses to delete the spacer touching the table), or shrinks a single spacer to 1 pt.
- **Last page holding only a table's last row or a box's last line** (UNIT-1 tab 9, UNIT-2 tab 13, UNIT-3 tab 10, Unit-6 tab 5).
  - `last_table_break_requests` sets pageBreakBefore on the heading above that table, or on the spacer above a box.
  - `make.fix_last_page` keeps the break only if no page is added, the last page is no longer a sliver (`last_page_nearly_empty`, under 5% of the page) and the page it left stays at least half full (`page_fill`). Otherwise it undoes the break.
- **Both last-page fixes now run automatically** in `make.quality_all` (`result["blank_last_page"]`).
  - `_build/nursing_pages_20261117.py` applies them to Docs already made.
  - Logs: `_build/nursing_fix_20261116.log`, `_build/nursing_pages_20261117*.log`.
- **Re-check script.**
  - It removes `tab_reviewed.pdf` once used. A stale one from before UNIT-1's logo rebuild made all 12 UNIT-1 tabs be reviewed again (₹11.83).
  - It now re-checks tabs whose earlier check did not finish (UNIT-1 tab 7 lost the network).

**Cost**
- Notes as made: ₹261.92.
- Tonight's fixes and re-checks: ₹21.38 (₹13.30 + ₹5.09 + ₹2.99).

**Gates, tests and what is not done**
- Gates: `data_guard` snapshot `_build/after_nursing_batch_20261117.json` against `before_nursing_gdoc_20261116.json`. Nothing lost; no original touched. Note Studio's own database and sheet token changed. Drift is clean.
- Tests: `test_typeset_gdoc.py` has 32; the full suite has 404 passed, 19 skipped.
- Not done, waiting for the user's go: the note type and Automation page in the app, a `whats_new` tour, and a commit.

## PW watermark on every Nursing Google Doc (template) — 16 November 2026 (evening)

The user asked for the NEET/JEE PW watermark in every note, as the default for all future runs.

- **Google limits.** The Docs API cannot add a watermark or copy a tab (live description, revision 20261109:
  only add, delete and rename tabs). A Word file with the faded PW logo in its header converts into a native
  Docs watermark, but only on that one tab. A tab added through the API has none, and re-importing a Word
  file replaces the whole Doc.
- **What survives (scratch Docs):** the watermark stays through B.Sc. page setup, our header bar written
  into that tab's header, the footer, content, renaming, copying the Doc and deleting other tabs.
- **Design: every note is a copy of a template whose tabs all carry the watermark.**
  - `gdoc_writer.make_template` uses the engine's own `notes_doc.faded_logo` at the
    `pdf_branding.watermark_opacity()` strength, 124 mm, centred.
  - The person duplicates the template's first tab once in Google Docs (tab menu > Duplicate).
  - `create_from_template` copies the template, deletes unused tabs and renames the rest. A note that needs
    more tabs than the template has stops before writing and says how many to add.
  - `header_footer` now empties and reuses an existing header and footer, never deleting them, because
    the watermark goes with the header.
  - `has_watermark` checks every exported page; the quality step records it per tab (`result["watermark"]`).
- **Template:** "NoteCraft – Nursing notes template (PW watermark)",
  https://docs.google.com/document/d/1VOEMzskaheh-nPBz7e7oRFIboLkdSb3q20zJQbvgVek/edit
  (`output/gdoc/template.json`). It has 1 tab, checked to carry the watermark.
- **Waiting for the user:** duplicate the template's tab up to 30 tabs. Then run
  `make.py --check-template` and `make.py --new-doc` (formatting is cached; the quality check about ₹15),
  run `sheet_link.py`, which replaces P2 with the new Doc's link, and bin the old UNIT-1 Doc, which has no
  watermark.
- Tests: `test_typeset_gdoc.py` has 25.
- **Update, same evening.** The user duplicated that template to 34 tabs, but rebuilding UNIT-1 from it lost
  the watermark twice. Scratch copies showed two Google behaviours:
  1. A footer created while the header is empty drops the tab's watermark; the header must be written first.
  2. Any picture inserted into the header through the API drops the watermark.

  The user wants both the corner logo and the watermark. A converted Word header keeps both, so
  **template v2** builds the header bar (labels, navy rule, PW logo), the footer (labels and a live PAGE
  number) and the watermark into the Word file (`watermark_word_file(branding)`). Notes from a branded
  template never touch the header or footer (`template.json` `"branded": true`).
  - Template v2: https://docs.google.com/document/d/1rzEPDvwy1hiDU77yvalRZ6K6nKPczesnmcTMk9bkTKk/edit
  - Checked on scratch copies: watermark, logo and page number survive page setup, content, copy and tab deletion.
  - v1 (34 tabs, no logo) is kept as `output/gdoc/template_v1_no_logo.json` until v2 is duplicated.
  - Writer guards for unbranded templates: header written before the footer; no header picture when watermarked.
  - The title clears the bottom border that Word's "Title" style brings.
  - `has_header_logo` checks the logo on every page.
- **Superseded later that night: no second duplication needed.** The user objected to duplicating again,
  saying NEET/JEE/Foundation get the logo and watermark automatically. More scratch tests found that the
  user's existing 34-tab template (v1) can carry both, written by the writer, if:
  1. the logo goes into the header bar's right cell in its own step, after the bar exists;
  2. the header is written before the footer is created;
  3. the template header's paragraphs are never deleted. Duplicated tabs' headers hold two empty
     paragraphs; deleting the first drops the watermark.

  `_segment` now removes only an earlier bar table. Template v2 (one tab) was binned; template.json is v1
  again (`branded: false`). Reads now retry on 429 too (`_get`), and `_execute` waits up to about 10 minutes.
- **Batch (user: "create all tonight"):** `_build/nursing_batch_20261116.py`.
  - `preflight` is free. All 14 sheet rows passed: up to 20 tabs; nothing that cannot be copied.
  - `run` makes notes 3 at a time with the make script (`--source-id/--out-name`) and writes column P only
    after the read-back, watermark and header-logo checks pass on every page.
  - Summary: `output/gdoc/batch_20261116.json`; logs: `_build/batch_20261116_*.log`.
  - The Lipids canary showed the paragraph-deletion problem; that Doc and the logo-less UNIT-1 Doc were binned.
- Tests: 27 in `test_typeset_gdoc.py`; full suite 399 passed, 19 skipped.

## Nursing Google Doc: closer to the B.Sc. reference, content strictly the source's — 16 November 2026 (later)

The user shared `Lec-14.pdf` (B.Sc. Wallah reference) and `UNIT - 2 Notes.pdf` and asked for more format
improvement, then for a rewrite of the UNIT-1 output. They added: "content must be similar to the reference
doc, only formatting should be implemented".

- **`gdoc_writer.plan()`** decides the presentation; words are never changed.
  - Title and kicker: the tab's first heading becomes the centred navy title; a short line before it
    (the course line) becomes a small grey kicker.
  - Labelled boxes: a source label ("Definition:"), or a short subheading leading straight into a box,
    moves into the box's title bar. This also fixes a heading left alone at the bottom of a page,
    because Google never keeps a paragraph with a table that follows it.
  - Key sections: "Important Points", "Key Points" and "Definition" sections become boxes with real
    bullets.
  - **No template labels.** A box without a source label has no bar. "Note" and "Key Concept" were
    briefly added and then removed at the user's request.
  - Key terms: bold inside a sentence is navy; a bold lead label stays black; headings lose the source
    underline.
  - Formulas: simple `$...$` notation shows with real superscripts and subscripts ($Ca^{2+}$ → Ca²⁺).
    Prices like `$5` are left alone.
  - Tables: booktabs; short columns centred; the header row repeats on each page.
  - Header and footer: split 1×2 bars, with the PW logo on the right of the header.
- **Box layout:** one cell. The bar is the first paragraph, shaded, with side borders in the bar colour
  (Google shades only between indents), and set to keep with the next paragraph.
  - Scratch Docs showed a two-row box leaving its title alone at the bottom of a page; the one-cell box never did.
  - Tables and boxes go into a fresh, unindented paragraph, because Google indents a new table like its
    host paragraph (a following list item pushed a box inwards).
  - The empty paragraph after a tab's last table is made 1 pt, because it caused a blank last page.
- **verify is strict:** besides the word-for-word source check, it rejects anything added except a list
  item's own number or bullet.
- **UNIT-1, same Doc and link** (rewritten in place; Drive modifiedTime checked first):
  - all 12 tabs pass the read-back check;
  - quality: 9 tabs passed. Tabs 4 and 7 have only "ofthe" misreads (the source and the PDF text have
    "of the"); tab 11 has the source typo "human bod".
  - `_build/nursing_unit1_20261116_recheck.py` re-reviews only tabs whose pages changed, compared pixel
    for pixel with the reviewed PDF (`tab_reviewed.pdf`).
- **Cost for UNIT-1 including all improvement passes: ₹66.11.**
  - Formatting: ₹14.43, once; it is cached.
  - Quality: ₹14.09 + ₹15.07 + ₹1.54 + ₹15.08 + ₹5.90.
  - A fresh unit should be about ₹29: one formatting pass and one quality pass.
- **Tests:** `test_typeset_gdoc.py` has 23 tests. Full suite: 395 passed, 19 skipped.
- **Gates:** compare with the session baseline: nothing lost, no original touched.
  - Changed: the Google token (refresh), and `note_studio.db`, through the running installed app's own
    `update_checked` at 16:27:08. No script of this session ran then; integrity OK.
  - Drift against HEAD: 0 changes. Nothing committed or built.

## Nursing notes as editable Google Docs with tabs (B.Sc. style): first unit made — 16 November 2026

The user asked for Nursing notes as editable Google Docs, one tab per topic, in the B.Sc. look, made from the
sheet. They approved one paid note (UNIT-1) using Gemini 3.7 only (3.6 does not work), with no AI spend limit.
Docs must belong to their own account (prashant.kumar15@pw.live, which is NoteCraft's sign-in on this Mac).

- **Why a new writer:** uploading a .docx with conversion (`engines/shortnotes/sheets_bridge/notes_doc.py`)
  makes a single-tab Doc, so tabs need the Google Docs API. The user enabled the Docs API in the sign-in's
  Cloud project 195954488363. The existing Drive scope covers it, so nobody signs in again.
- **`note_studio/typeset/gdoc_source.py`:** reads a tabbed Google Doc literally, one locked source per tab,
  in word_source's shape. It keeps every paragraph, list item (level, numbering), table (merges), 1×1 table
  (as a box) and picture (inline and wrapped). The source's bold/italic/underline/links are kept as spans.
  Layout tables holding pictures are laid out in reading order. An equation, a drawing, a footnote or a
  date chip fails before any AI call.
- **`note_studio/typeset/gdoc_writer.py`:** writes one tab per topic.
  - Each tab is built by inserting its blocks in reverse at index 1, so every range is exact.
  - B.Sc. look from `render.py`: A4, the B.Sc. margins and faint-blue page, Lato, TITLE/HEADING_1/HEADING_2,
    native lists, booktabs-like tables, boxes as one-cell tables (frame colour, tint, 3 pt left rule),
    centred pictures, and a per-tab header ("Nursing | Nursing Notes", navy rule, PW logo) and footer.
  - A numbered list split by other content gets its source numbers as text, because Google would restart
    the numbers of each part.
  - Local pictures (the PW logo) reach Google through a temporary converted Doc's own picture links, so
    nothing is shared publicly. The temporary Doc is binned afterwards.
  - `read_back` and `verify` prove every tab word for word against the source.
  - Retries on 429/5xx; `clear_tab` allows an in-place rewrite.
- **Google facts learnt:**
  - Setting a paragraph's named style resets its runs' text style, so paragraph style must come first.
  - `/document/d/<id>/export?tab=t.0` gives 400; `/document/export?id=<id>&tab=<tab>` exports exactly that tab.
  - A plain request to a picture's contentUri never connects from this Mac; the signed-in request takes 1–2 s.
  - Per-account limits apply to PDF exports (429).
- **AI:** `word_source.style` unchanged (appearance only, words locked), 4 tabs at a time;
  `source_quality.review` runs on each tab's PDF export, 4 at a time.
- **Made:** source "UNIT -1 A&P" (Doc 1U-3hlO2rnFC6HfB9MNAdOR5V5SAckV3yzkVfBQAR7CQ; 12 tabs, 144 pictures).
  - Output: "UNIT -1 A&P – Nursing Notes (B.Sc. style)",
    https://docs.google.com/document/d/16tlGMyIzKDxAIS_fLTHtz0JvNrTA9SbCChfKdhrdtkM/edit
  - Read-back: all 12 tabs OK.
  - Cost: ₹14.43 formatting (12 calls) + ₹14.09 final quality (12 calls, 138 pages) = **₹28.52**.
  - Quality: 6 tabs passed. The real findings are all in the source and were kept: raw `$HCl$`, `$T_3, T_4$`,
    `$Ca^{2+}$`, "human bod", "The pronator teres produce", an "Elbow bending" label in a source picture.
    The 9 "missing space" findings are reviewer misreads (spaces checked in the source, the Doc and the PDF text).
- **Sheet:** "Notes Testing" (1g8hTDHf868PNOWe8A3V3L85PDwla_38sOkg-Cub3GLU), Sheet1.
  - New column P "Google Doc (B.Sc. style)"; P2 holds the link. The row was found by its Docs smart chip
    (the sheet links each unit by chip, not hyperlink).
  - The copied automation's `Layout.from_header` reads the tab identically after the change.
- **Scripts (gitignored `_build/`):** `nursing_unit1_20261116_make.py`, with `--feature-test` (free scratch
  Doc, binned) and `--rewrite`, and saving each paid step per tab under `output/gdoc/nursing-unit1/`.
  Also `nursing_unit1_20261116_sheet_link.py`. Do not rerun the make script just to check: read `result.json`.
- **Tests:** `tests/test_typeset_gdoc.py` adds 13, including a Docs index simulator for the reverse insertion
  and spans. Full suite: 384 passed, 19 skipped, 1 failed. The failure,
  `test_practice::test_a_paid_step_without_sign_in_holds_the_queue`, passes alone (timing).
- **Gates:** compare `_build/{before,after}_nursing_gdoc_20261116.json`: nothing lost, no original touched;
  the only data change is the refreshed Google token in `~/.note_studio/sheets/tokens/`. Drift against HEAD:
  0 changes in all four engine copies.
- **Not done (waits for the user's go):**
  - a note type plus a sheet runner that reads chip links, makes rows 2–3 at a time and writes the link back;
  - Automation page wiring, `whats_new` tour and guide;
  - rendering the source's raw `$…$` formulas as sub/superscripts.

  Nothing committed or built.

## PW logo and watermark on Nursing (B.Sc.-style) notes; Mac app rebuilt and installed — 4 November 2026

User asked: Nursing notes (B.Sc. template) get the PW logo in the corner and the
watermark, as NEET/JEE PDFs; then build and install.

- `typeset/render.py`: `Branding.pw_logo`. When on, every page gets the PW logo
  11 mm in the top-right corner (5 mm in) and the 124 mm faded logo watermark in
  the centre, under the text. Both are made by the shortnotes engine's own
  `sheets_bridge/pdf_branding.py` helpers from `engines/shortnotes/assets/watermarks/center-logo.png`,
  with the same watermark strength (`SHEETS_BRIDGE_WATERMARK_OPACITY`, default 0.10).
  The header's right label and rule end 6 pt before the logo. Words are
  unchanged and renders stay byte-identical, so quality receipts can still be reused.
- Category data decides: `categories.pw_logo(pack)`. `branding.pw_logo` wins; otherwise a
  category added from Settings (Nursing) has it and a built-in pack (B.Sc. Wallah) does not.
  Settings → Categories shows "Add/Remove the PW logo" for packs that make
  `typeset_notes` (POST `/settings/categories/{id}/pw_logo`, `.bak` first).
- What's-new tour `2026-11-04-nursing-pw-logo`; New notes and Settings guides updated.
- Tests: new `tests/test_typeset_pw_logo.py` (12); full suite **372 passed, 19 skipped,
  0 failed** (61 s). Drift gate: engine copies match except the earlier allowed changes.
- Mac: previous build moved to `dist/NoteCraft-before-20261104.app`; new
  `dist/NoteCraft.app` built (PACKAGE_OK) and copied to `/Applications/NoteCraft.app`
  (PACKAGE_OK again from there). The bundled runtime rendered a Nursing PDF with both images.
  Version label is still the repo's `2026.10.26.1` (only the Windows builder bumps it).
  Not committed. No Windows installer built.

## Nursing UNIT-2 completed; NoteCraft 2026.10.30.4 installed — 30 October 2026

Latest explicit user instructions: use the B.Sc. template for Nursing, keep all
reference content, add Nursing as a separate category, make this first before
700+ notes, AI authorized, and apply all relevant NEET/JEE quality checks.
Input: `C:/Users/Laptop/Downloads/UNIT - 2.docx`, Respiratory System, SHA-256
`2aeff711c60b4d9fecc16dca944deed4d70cf9a705f399cea3c5833392463d77`.

**First Nursing PDF DONE and linked in commentary:**
`output/pdf/nursing-unit2/UNIT - 2 Notes.pdf`, 10 pages, all **149 nonempty
paragraphs, 2 complete tables, 7 original embedded images** retained. Source
audit verifies 158 ordered source IDs, rendered wording, table rows and image
hashes. Independent python-docx comparison also confirms all paragraphs and
table cells. All ten PNGs inspected twice after grouping adjacent callouts;
the final paid-reviewed PDF matches all ten inspected PNGs pixel for pixel.
No clinical/source rewriting, summarizing or deletion. Metadata in this sample
predates the subsequent deterministic-PDF metadata change; do not regenerate
it and pay for another visual check unnecessarily.

Actual paid calls (authorized by user): one formatting call ₹1.5034, one final
quality call ₹1.1178, total **₹2.6212**. AI selects source IDs and styles only.
`ai_initial_result.json` retains the first call's result; `result.json` currently
records the later quality call. `word_styles.json` and `final_quality_review.json`
retain both responses with provenance. The final quality report PASSED all
10 pages with zero blocking/advisory issues and no text edits. Checked PDF hash:
`c68868a0f1676c92786e3ce52678a549f39b300fc5b8c2828688a4318d8c6be5`.
Source file was not changed. Sample maker `_build/nursing_unit2_20261030_make.py`
refuses a repeat paid formatting request without a saved cache. Do not run it
again merely to verify output: read the saved artifacts.

**Nursing category added through the actual Settings POST route**, not manual
configuration edits. `~/.note_studio/categories/nursing`, 8 subject choices,
English/Hindi/Hinglish, typeset_notes. Branding derives Nursing/Nursing Notes
from the category label. Helper `_build/nursing_unit2_20261030_category.py`
checks for an existing pack before adding, so does not duplicate it.

**Implemented and installed:**
- `typeset/word_source.py`: ZIP/XML extraction including inline AND anchored
  images, native lists (including inherited styles), source heading roles,
  tables and all text in order. AI can return only IDs/roles/colours. Unsupported
  shapes/equations/text boxes/header/footer academic text fail before billing
  with a PDF-export instruction; nothing silently omitted.
- `typeset/source_quality.py`: same NEET/JEE QualityReview schema/version and
  deterministic notation/chemistry check helpers, plus source coverage/order,
  figures, terminology, language, scientific clarity and every-page visual
  review of the actual final PDF. Full-reference policy overrides concise
  content exclusion: retain questions, worked examples and repetition.
  Concerns/suggestions are reported without changing source words. Receipt
  binds source, notes, PDF and prompt hashes. An incomplete review cannot pass;
  exact cached reviews avoid repeat billing. No edits in copied engines.
- Typeset accepts `.docx` as well as PDF. Word AI chooses appearance only; PDF
  still uses literal page-by-page transcription by default. Full final quality
  check is default for both; no checkbox. New Settings.full_quality=False exists
  only for narrow unit tests/canonical internal controls, not UI.
- Renderer supports literal source tables across pages, audits each row, groups
  adjacent same-style source callouts while keeping each source ID, and omits
  creation-clock PDF metadata so identical renders reuse a paid quality receipt.
- Failed/Needs-attention Retry copies matching transcript/style/quality caches;
  exact source/prompt/PDF checks apply at consumption. Registry/form allow Word
  references and multiple files; each file becomes one Smart Queue run.
- Guides, tour, README and upload explanation include Word inputs and automatic
  NEET/JEE final quality review.

**Tests:** final focused suite **97 passed in 76.37s**: Word uploads, complete
source text/images/tables, table pagination, source order, literal markup, Hindi,
inline formulas, cached failed retries, exact-file quality receipts, incomplete
review rejection, no source rewriting, legacy B.Sc., pages and smaller edition.
Log/XML: `_build/nursing_unit2_20261030_finaltests.*`. Pyflakes clean. An earlier
metadata reproducibility attempt failed; corrected with a stable FPDF output
producer and verified identical rerenders in the final passing suite. An
unrelated queue timing test failed under packaging load, then passed isolated
in 23.24s (`bsc_ai_default_20261030_queue_recheck.*`). No engine copies edited.

**Built and installed .4 (smaller edition, overlay on .2):**
- `dist/team/2026.10.30.4-noupsc-nopwbooks/NoteCraft_Setup_NoUPSC_NoPWBooks_2026.10.30.4.exe`,
  **194,981,258 bytes**, SHA-256
  `221fb79cd8c0a7898221c1312eab02765095628ed8284c170e37446c4a2b7129`.
  Independently verified both aliases/checksum file, staged source hashes and
  all ten unchanged template fonts. All dependency/startup/mock/cleanliness
  build checks passed (48 imports for each included runtime).
- .3 was built but not installed before the Nursing expansion. Its original
  manifest is archived in `_build/bsc_ai_default_20261030_release3_verification.json`.
  .4 reused its staged libraries with `--resume-work`; the work folder remains
  `_build/2026.10.30.3-noupsc-nopwbooks-pvqr79po`, containing the .4 package and
  final verification.json. Use the .4 check helpers, not a glob for a .4 stage.
- Fresh SQLite backup + full local data archive in
  `_build/install_update_20261030_4/` before the idle launcher's normal WM_CLOSE:
  **27 runs, 161 items, 575 events, 27 queue entries and 155 other saved files**.
  Installer finished **17:55:14 IST**, exit 0, no Windows restart.
- Reopened installed NoteCraft: launcher **27100**, server Python **11396**,
  http://127.0.0.1:3100. API/update status report **2026.10.30.4**. All **315 shipped
  app files** match staging byte for byte; 12 live pages passed, including
  Nursing and B.Sc. Word uploads, hidden old mode/transcription choices and
  automatic quality explanation. Existing UPSC/PW Books folders retained.
- Both staged AND installed private Python/libraries processed the actual
  UNIT-2 bytes using the real saved paid style response: all 149 paragraphs,
  two tables and seven images verified, all ten pages pixel-identical to the
  inspected/paid-checked PDF. Its actual final-quality receipt was reused with
  **zero new model calls**. Evidence:
  `_build/install_update_20261030_4/{staged,installed}-nursing-check/packaged_check.json`.
- Immediately after installation all 27 old runs and every saved non-settings
  row matched the fresh backup exactly; all 155 saved files unchanged. Only
  `update_checked` and `whats_new_state` setting values changed. Integrity OK,
  no foreign-key errors. Detailed records in the installation work folder.

**Earlier approved original-lecture test also finished, without charging twice:**
Normal installed-app Retry of failed run27 created **run28**. Reused 20 checked
pages and page21's already-paid proposal; only its review and pages22–25 were
read, followed by one final quality call. All25 original pages accounted for,
79 ordered items, eight output pages, 25 reference boxes, zero source-audit
problems. All eight final PNGs inspected. Final quality reviewed 8/8 pages,
zero blocking/advisory issues. Its overall **Needs attention** is the required
handwriting/source-transcription review flag, not a layout failure or claimed
exact transcription guarantee. Output:
`output/pdf/BSc - Frames of Reference - AI default.pdf`.
Costs: earlier ₹14.1201 + remaining ₹3.0460 = **₹17.1661 total** for this one
approved lecture test (50 source reading/review calls + one final quality call).
Run27 and its raw responses remain unchanged. `_build/bsc_ai_default_20261030_resume.json`
records the one continuation: NEVER run the submit scripts again. Final QA
record: `_build/bsc_ai_default_20261030_final_qa.json`.

**Preservation gate passed:** 5,529 → 5,602 watched files; zero data files lost,
zero JSON entries lost, zero original-project changes. The two changed data
files are the live DB (new authorized run28/update settings) and the existing
Google token refresh (entries retained). All 73 new files belong to the new
Nursing category and run28. Every pre-existing row/file in the fresh backup
still matches after run28; integrity/foreign keys pass. Drift passes, including
all 81 approved PW Books engine hashes and all 19 protected prompts. Original
Nursing DOCX SHA-256 rechecked unchanged. Logs:
`_build/nursing_unit2_20261030_{guard,compare,drift}.log`; snapshot
`_build/after_nursing_unit2_20261030.json` compared with the B.Sc. baseline.

An optional cleanup of an empty test scratch folder was rejected by automatic
approval review (`blocked by policy`); that deletion was not retried. A later
read-only check found the folder absent. The successful packaged checks used
absolute paths and separate scratch folders, with no new paid calls.

All requested implementation, first-sample generation, quality checks, install
and preservation checks are complete. No 700-file production batch was run;
only the supplied Nursing unit and the separately approved earlier lecture
were made. Use Nursing → Typeset notes → add reference files; each becomes its
own Smart Queue run. The Nursing sample's consolidated proof/cost record is
`output/pdf/nursing-unit2/verification.json` (total ₹2.6212).

## B.Sc. AI default implementation — context before the Nursing extension

The user clarified that B.Sc. notes must use AI by default, preserve the lecture
wording/order, and use the B.Sc. template. The opt-in transcription checkbox was
unwanted. This supersedes the earlier default of free local text extraction.

- `reference_ai` is now the B.Sc. default, including digital pages. New notes
  hides content modes, transcription, figure generation and optional review.
  Every page is transcribed and checked separately; the fixed renderer uses the
  reference fonts, A4 dimensions, box colours and category header/footer.
- Source content is locked after the checked transcript. Equations, tables and
  diagrams retain original crops; formula crops receive the reference formula
  frame. Hindi and inline math are drawn correctly, with serialized ActualText
  auditing for shaped text and formula images. Bare arrow commands render as
  symbols while retaining their source logical text. AI content always requires
  human source review; the renderer audit is not proof of perfect transcription.
- Reversed bounding-box corners are normalized without changing the region;
  empty or out-of-range regions still fail. Truncated model answers fail.
- Failed-run Retry copies saved transcripts only for matching PDF and prompt
  hashes. Checked pages need no new calls; a saved unfinished proposal receives
  only its missing review. Raw responses and existing outputs remain intact.

**Already installed before this final clarification:** smaller release
2026.10.30.2, SHA-256
`7985bfcb041dcabc19b674de735f31b5dde2566819689f40aff37dac2cccf881`.
The 26 prior runs and 110 saved files were preserved byte for byte; all 313
shipped app files matched staging and 11 live routes passed. Evidence:
`_build/install_update_20261030_2/`. It still exposed the transcription checkbox.

**Explicitly approved paid test, original lecture once:** run 27, original
`~/.note_studio/runs/23/input/amit sir rec 29.pdf`, 25 source pages, SHA-256
`ed6a5fbc8857707aba29c0d8b8a5eff1a277c5a79903a2b3095e3a30ce3dfad4`.
The .2 test failed on page 21's reversed paragraph bbox after 41 calls, costing
₹14.1201. It saved 20 checked page responses and page 21's proposal. Do not
resubmit the whole lecture. `_build/bsc_ai_default_20261030_cache_proof.json`
binds these responses to the approved PDF and the unchanged .2 system prompt.
The one continuation must reuse those responses and finish only nine calls.
`_build/bsc_ai_default_20261030_resume.py` submits Retry once and refuses a second
submission if its record exists. Inspect the record/run instead of rerunning it.

Preliminary checks: 74 tests passed before the final cache/math regressions were
added. The real saved 20-page subset renders six pages and 23 reference boxes,
zero source-order/wording audit failures. All six PNGs inspected; arrow rendering
then corrected and page 3 inspected again. Diagnostic files are under
`tmp/pdfs/bsc-original-diagnostic/`. Original preview is now `output/pdf/BSc.pdf`;
the IDE tab's former long filename no longer exists. No original PDF was changed.

Release .3 is building, final focused tests running. Baseline:
`_build/before_bsc_ai_default_20261030.json`, 5,529 watched files. Drift already
passes, including all 81 approved PW Books hashes and 19 protected prompts.
Pending: install .3 with fresh backup, finish the approved retry, inspect final
PDF, compare history and run the final preservation gate.

## Installed B.Sc. update 2026.10.30.1 — 30 October 2026

The user explicitly requested installation of the newly built installer. Installed
the **noupsc-nopwbooks** 2026.10.30.1 release over 2026.10.26.1 in
`%LOCALAPPDATA%/Programs/NoteCraft`. Installer SHA-256 was rechecked against the
verified `cfaa7537133242d25b7eeb257e0debf6b25c03b0332db9c08b49acaf3702dbec`.

- The app was idle. Before closing, SQLite backup plus a full data archive were
  taken in `_build/install_update_20261030/`: `installed_before.db`,
  `note_studio_data_before.zip`, and `before_summary.json`. They preserve 24 runs,
  159 items, 450 events, 24 queue entries and 96 other data files.
- Rechecked idle state and unchanged history immediately before requesting the
  existing launcher's own Quit with WM_CLOSE. No unrelated process was stopped.
- Silent per-user installer: **15:35:05–15:37:10 IST**, exit **0**, no Windows
  restart. Log: `_build/install_update_20261030/installer.log`; result JSON beside it.
- Reopened NoteCraft (launcher PID 1296). It serves http://127.0.0.1:3100;
  `/api/instance` and update status report **2026.10.30.1**, installed/current.
- All **312 shipped app files** match the staged package byte for byte. Eleven
  live pages passed, including New notes → B.Sc.; Preserve wording and order is
  selected and the no-sign-in/no-credit explanation appears.
- The **installed runtime and installed libraries** passed the real reference-PDF
  engine check and `/new` → queue → run → download flow in a separate scratch
  home: 2 pages, all 27 source items and rendered wording verified, zero AI calls
  or cost. Evidence:
  `_build/install_update_20261030/installed-source-check/packaged_check.json`.
- Every saved non-settings database row is identical to the fresh backup,
  including all 24 runs. All 96 saved data files are unchanged. Settings changed
  only `update_checked` and `whats_new_state`; no keys removed or added. SQLite
  integrity OK, foreign-key check empty. Details: `history_verification.json`.
- Guard: **5,472 files before and after**, zero lost files/JSON entries or original
  changes. Expected changes: live database and the shared Google token refreshed
  on startup (entries retained). Drift passes. The retained PW Books engine was
  reverified against all 81 original build hashes including 19 protected prompts;
  the new `_build/install_update_20261030_drift.py` uses that same approved
  reference without requiring the outer app release to stay 2026.10.26.1.

The installer overlays files and intentionally deletes nothing: pre-existing
UPSC/PW Books engine folders and libraries remain from the old full installation.
The new release metadata is the smaller edition. No older engine files, original
PDFs or saved outputs were removed, and no live paid generation or upload ran.

Final records: `_build/install_update_20261030/{installed_verification,history_verification}.json`,
`_build/install_update_20261030/preservation.log`, and
`_build/{before,after}_install_update_20261030.json`.

## B.Sc. lecture uploads: preserve source wording and order — 30 October 2026

The user found that the actual B.Sc. outputs did not resemble the earlier preview.
That preview used a hand-transcribed document and proved only the renderer. The
real runs (23 and 24) lost blocks during tidying, and run 23 incorrectly passed.
The user explicitly requested research and implementation, selected **Preserve
wording and order**, and confirmed the existing NoteCraft lecture-upload flow.

**Implemented in source, B.Sc. typeset notes only:**
- New notes → B.Sc. → upload lecture PDFs → Make notes now defaults to source
  preservation. No manually prepared JSON, Google sign-in, model call or AI cost.
  Other note types keep their existing generation paths.
- `typeset/source.py` extracts positioned digital content with PyMuPDF. Prose is
  reflowed using the reference typography and box styles; heading numbers and
  list-item boundaries are retained. Only whitespace, typographic ligatures and
  physical line-wrap hyphenation are normalized. Original wording, errors,
  examples, numbers and source language stay as supplied.
- Formulas, tables and diagrams use lossless original excerpts. Source content
  never uses the renderer's floating-figure queue. A source map records ordered
  item IDs, text, page bounds, PDF/excerpt hashes and known running-furniture
  exclusions. Missing, changed, duplicated, reordered or undrawn items, altered
  excerpts and unverified rendered text block delivery.
- Scanned, annotated and ambiguous vector/multicolumn pages are retained whole
  and produce **Needs attention**, not a claim of newly typed notes. No OCR
  transcription is claimed to be exact. A PDF containing LaTeX source code is
  rejected with instructions to compile it first.
- Optional **Rewrite into study notes with AI** retains the previous workflow.
  Raw JSON is saved before tidying; discarded content and missing Key Takeaways
  now require attention. Figure/review/language/title/instruction controls explain
  which mode uses them. The page no longer says preservation needs sign-in/credit.
- Updated registry, guide, What's new tour, README and explicit PyMuPDF dependency.

**Research and actual inputs:** all six supplied reference PDFs were reprocessed
from their PDF bytes using the real engine. Four passed; `Lect 01.pdf` and
`Lecture 14.pdf` retained unclassified vector pages and need review. The scanned
25-page `amit sir rec 29.pdf` retains all 25 pages as excerpts in a 13-page output
and needs review. `Lec. code 40.pdf` actually contains LaTeX code printed into a
PDF; it is rejected instead of being summarized into an incomplete page.
Evidence: `_build/bsc_fidelity_20261030_samples.{py,json}` and
`output/pdf/bsc-source-fidelity/`. A convenient verified sample is
`output/pdf/BSc - source preserved - Electricity and Magnetism.pdf`.
Primary references: https://pymupdf.readthedocs.io/en/latest/app1.html and
https://ai.google.dev/gemini-api/docs/structured-output .

**Tests so far:** full suite 335 passed, 3 skipped, one existing UPSC DPP timeout
(600s; the large bank was being read while other checks/build ran). That unchanged
test passed alone in 55.30s. Final focused tests: **91 passed in 45.16s**, including
real-PDF preservation, omission/reordering/duplication/edit rejection, literal
markup, lost rendered text, scan retention, changed assets, LaTeX rejection,
source bullet lines and the actual no-sign-in upload/queue flow. Pyflakes clean.
Logs: `_build/bsc_fidelity_20261030_{fulltests,source_finaltests,dpp_recheck}.*`.

**Final upload/release checks:** another **2 passed in 10.39s** after adding an
explicit PDF-download/source-record assertion. The packaged Python and packaged
libraries also processed the actual reference PDF, then performed the real
`/new` → queue → run → download flow in an isolated scratch home. Both passed,
2 pages, 27 source items verified, zero AI calls or cost. The packaged code and
PyMuPDF imports were asserted to come from the staged package, not global Python.
Evidence: `_build/bsc_fidelity_20261030_upload_final.*` and
`_build/2026.10.30.1-noupsc-nopwbooks-8wcbr0l9/source-upload-check/packaged_check.json`.

**Built 2026.10.30.1, smaller edition (UPSC/PW Books omitted as before):**
`dist/team/2026.10.30.1-noupsc-nopwbooks/NoteCraft_Setup_NoUPSC_NoPWBooks.exe`
and `NoteCraft_Setup_NoUPSC_NoPWBooks_2026.10.30.1.exe`, hard links, both
**194,966,297 bytes (195.0 MB)**. SHA-256:
`cfaa7537133242d25b7eeb257e0debf6b25c03b0332db9c08b49acaf3702dbec`.
Independently checked against SHA256.txt; both aliases and MZ headers checked.
Eight changed packaged source files match the workspace byte for byte; all
seven successfully processed input PDFs still match their recorded source hash.
All builder checks passed: NoteCraft imports 47, Notes check imports 48; package
cleanliness; launcher `--check`; 13 pages/version/update button; Notes check mock.
Log: `_build/bsc_fidelity_20261030_build_final.log`; independent verification:
`_build/bsc_fidelity_20261030_artifact_verification.json`.
One preliminary build was stopped before packaging to include the visual-QA list
fix. The normal builder pruned the completed 28 October staged package and its
verification scratch folder, retaining its records and installer.
Optional cleanup of this task's interrupted
`_build/2026.10.30.1-noupsc-nopwbooks-uzxu2mn3/package` was rejected by automatic
approval review ("blocked by policy"). It was left in place; the final installer
comes from the separate `8wcbr0l9` build.

**Preservation:** 5,472 watched files before and after, zero files lost, zero JSON
entries lost, zero original-project changes, zero new data files. The only changed
watched file was the live `~/.note_studio/note_studio.db`; SQLite quick_check is OK,
foreign_key_check is empty, and the newest run remains 24. No run output changed.
The snapshots do not establish why the live database's physical hash changed;
no logical before/after row comparison is claimed. Drift passes with only the
existing allowed differences, using the previously approved, hash-verified
installed PW Books reference (81 files, all 19 protected prompts); the guard
itself and all engine copies were unchanged. Evidence:
`_build/{before,after}_bsc_fidelity_20261030.json` and
`_build/bsc_fidelity_20261030_preservation.log`.

**Not installed or uploaded.** No paid generation. The installed app still needs
this installer before its B.Sc. upload behavior changes. Original PDFs and
existing delivered run outputs were not rewritten.

## Built smaller installer without UPSC or PW Books — 28 October 2026

The user requested a second installer without UPSC, then added “leave pw book
also for now”. Built **2026.10.28.1**, edition **noupsc-nopwbooks**, alongside
the full installer. **Build only: nothing installed or uploaded, no paid
generation.** The installed app was not started, stopped or reinstalled.

**Installer:**
`dist/team/2026.10.28.1-noupsc-nopwbooks/NoteCraft_Setup_NoUPSC_NoPWBooks.exe`
and `NoteCraft_Setup_NoUPSC_NoPWBooks_2026.10.28.1.exe` (a hard link), both
**179,068,745 bytes (179.1 MB)**, **74.6% smaller** than the full 705,006,115-byte
installer. Matching release notes, QUICK_START.txt and SHA256.txt are beside them.
Independent checks of both files match SHA256.txt and the builder record; MZ
headers. SHA-256:
`806331f7bd2e0fbb2b3b962e7c110efae786de138bab575851c4d9c773067934`.

**Included:** hand-drawn notes, B.Sc. typeset notes (all ten fonts), Sheet
automation and Notes check. **Left out:** UPSC notes, Mains practice, DPP,
PW Books, their engine copies/libraries, ffmpeg and the DPP question bank.
The staged package is **651,787,996 bytes**, with only `shortnotes` and
`notes_qc` engine folders and `notecraft` and `notes_qc` library folders.
The UPSC category pack remains data and can be seeded, but is not offered.

**Build command:**
```
python packaging\build_installer.py --without upsc --without pw_books --keep 1000 --keep-package --notes "NoteCraft without UPSC and PW Books: smaller download; hand-drawn, B.Sc. typeset notes, Sheet automation and Notes check included"
```
Started hidden in the background at 14:35 IST; ready by 14:42. Logs:
`_build/noupsc_nopwbooks_20261028_build.{log,err.log}`. Retained work:
`_build/2026.10.28.1-noupsc-nopwbooks-h7ipmb14/` (including verification.json).

**Code and edition isolation:**
- Repeated `--without` selects engine copies, libraries, import probes, startup
  assertions and mock runs. Staged release.json records `edition` and `engines`;
  smaller builds never write the source release.json. Normal full builds keep
  all engines, their original names, installer identity and output folder.
- Each engine selection has distinct installer/release-note names, dist and
  staging folders. Omitting UPSC alone still uses `NoteCraft_Setup_NoUPSC` and
  `-noupsc`; omitting both uses `NoteCraft_Setup_NoUPSC_NoPWBooks` and
  `-noupsc-nopwbooks`. Pruning recognises the edition folders while retaining
  the 27 October cleanup rules and hard links.
- Updater names come from the edition. Drive listings, saved update references,
  cached downloads and install requests reject other editions. A nameless update
  reference is rejected too. The same release folder can contain all editions.
- Note types are offered only when their engine copy exists (typeset is built
  in). New notes and AI models omit unavailable types; direct submissions and
  practice steps are blocked before they create work. `/practice` stays 200 and
  explains that Mains practice and DPP are not in this installation. System
  settings marks absent engines/types accordingly and skips UPSC setup checks.
- Updated page guides, an edition-only What's new tour and the README note.

**Validation:** **325 passed, 3 skipped in 205.02s**, including 22 new edition
tests and the pyflakes guard. The three skips need the absent PW Books original
or its Python environment. All packaged checks passed: NoteCraft imports 46,
Notes check imports 48; package scan; launcher `--check`; 13 pages, version and
Update button; offline Notes check mock run complete. Independent artifact
verification confirms the selected engines/libraries, B.Sc. fonts, checksums
and headers. Tests: `_build/noupsc_nopwbooks_20261028_finaltests.{log,xml}`;
artifact evidence: `_build/noupsc_nopwbooks_20261028_artifact_verification.json`.

**Missing-original gate and the user's approval:** the PW Books original folder
is no longer present. The ordinary drift gate returned STOP because its 19
protected prompts could not be compared. Work paused; the user explicitly
approved the verified installed copy as the reference. All **81 packaged PW
Books files**, including all **19 protected prompts**, in both source and install
match the successful 2026.10.26.1 build record. The wrapper
`_build/noupsc_20261028_gate.py` proves those hashes before substituting that
read-only reference in memory; data_guard.py and its protected-file rules were
not edited. Drift then passes, with only the existing allowed differences for
the other engines. No original or engine copy was changed.

The builder also supports explicit `--engine-libs ENGINE=FOLDER` for libraries
from a preserved package, with the source recorded and all normal checks kept.
This was **not needed for this smaller build**. A future full build on this
machine can use `--engine-libs pw_books=C:\Users\Laptop\AppData\Local\Programs\NoteCraft\_internal\libs\pw_books`
while the original environment is absent. No full rebuild was run.

**Preservation:** guard snapshots contain **5,464 files before and after**:
zero lost files, JSON entries, original changes, data changes or new data.
Snapshots: `_build/before_noupsc_20261028.json` and
`_build/after_noupsc_nopwbooks_20261028.json`; final compare/drift logs:
`_build/noupsc_nopwbooks_20261028_{compare,drift}.log`.
Independent before/after hashes of **566 files** (installed app/code, both
full-installer aliases and source release metadata) all match, recorded in
`_build/noupsc_20261028_preserved_{before,after}.json`. The existing full
installer still has SHA-256
`7f92cf7e835f912f10ec1291ba1c523b5d01c378f73ebb6d2c06c2f8ea1bdaec`;
source release.json is still **2026.10.26.1**, without smaller-edition metadata.
Port 3100 was already unavailable and no installed NoteCraft process was found
when checked during this task; it was left as found.

**Not done:** installer execution, installation, paid generation or uploading.
Putting the versioned `.exe` and matching `.txt` into Drive still needs the
user's go.

## Builds clean up after themselves — 27 October 2026

The project folder was 10.4 GB, 7 GB of it in three staged `_build/<version>-*/package`
copies (2.25 GB each) that `--keep 1000 --keep-package` had kept, plus a second 700 MB copy
of each installer. Source only, nothing built:
- `packaging/build_installer.py` `prune_old_builds(keep, current=work)` now removes the
  `package` and `verification-*` folders of every **finished** build except the current
  one, whatever `--keep` says (records and verification.json stay; unfinished builds keep
  their package for `--resume-work`). It only touches `_build/<version>-xxxxxxxx` and
  `dist/team/<version>` folders, never `install_update_*` (database backups), sync
  backups or gate snapshots: the old prune would have deleted those by age.
- `NoteCraft_Setup_<version>.exe` is a hard link to `NoteCraft_Setup.exe` (`link_or_copy`).
- `tests/test_build_prune.py` (4 tests) + `tests/test_installed.py`: 17 passed.
- The existing leftovers were not deleted (auto mode blocks bulk deletes); the user has a
  preview + YES cleanup script.

## Built and installed 2026.10.26.1 (B.Sc. typeset notes) — 26 October 2026

The user explicitly asked to build and install the B.Sc. update. Built
**2026.10.26.1** with the normal builder, the existing Google registration and
team key, `--keep 1000` and `--keep-package`. Nothing was uploaded and no paid
generation was run.

**Installer:** `dist/team/2026.10.26.1/NoteCraft_Setup.exe` and the versioned
copy, both **705,006,115 bytes**. SHA-256
`7f92cf7e835f912f10ec1291ba1c523b5d01c378f73ebb6d2c06c2f8ea1bdaec`, checked
independently against SHA256.txt; MZ header. Every builder check passed:
- imports: NoteCraft 46, UPSC 152, PW Books 38, Notes QC 48;
- package clean;
- `--check`, 13 pages, version and Update button;
- mock runs of the three child engines.

Log: `_build/install_update_20261026_build.log`; staged package kept in
`_build/2026.10.26.1-hv0lxkzl/`.

**Install:**
- **A fresh backup was needed.** The installed app made run 22 (hand-drawn,
  "Business Law_L1", 16:54–16:56) after the first backup set
  (`_build/install_update_20261026/`, kept). A fresh guard snapshot and SQLite
  backups were taken (`_build/install_update_20261026_2/`, script
  `_build/install_update_20261026_2.py`), and idle state was rechecked just
  before closing.
- **Closing.** The idle launcher (PID 14148, server 8588) was closed through
  its window-close handler (its own Quit); no other process was touched.
- **Installer.** Silent, per-user, over 2026.10.23.1: exit 0, no restart, 19
  minutes (slow machine).
- **Restart.** The new launcher (PID 12324) and server (PID 19144) serve
  http://127.0.0.1:3100. `/api/instance` reports 2026.10.26.1, and update
  status shows it installed and current.

**Checks on the installed copy:**
- 14 pages return 200, including `/new?category=bsc`, which shows the type,
  its options and the B.Sc. rules. Settings → System shows Typeset notes
  ("Part of NoteCraft"), and AI models shows "Drawing the figures".
- All 129 source files are installed and identical, except `release.json`
  (same JSON); the 30 new B.Sc./typeset files are identical.
- The installed runtime and libraries alone made B.Sc. notes (offline stub,
  scratch data folder): complete, 3 pages, verdict passed, Lato and CMU
  embedded, every module from the install folder.
- The B.Sc. pack was seeded into `~/.note_studio/categories/bsc`; the other
  packs are untouched.

**Preservation:**
- Every saved row is identical: installed 22 runs, 157 items, 426 events, 22
  queue entries; local test 10/146/196/10. Integrity OK, no foreign-key
  findings.
- Changed settings are only `update_checked` and `whats_new_state`.
- Guard: 5,700 → 5,707 files, zero lost files or JSON entries, zero original
  changes. Expected changes: the live database, the shared Google token
  (refreshed at start-up, entries kept) and the 7 new B.Sc. pack files.
- Drift: only the allowed differences.
- Evidence: `_build/{before_install_update_20261026_2,after_install_update_20261026}.json`,
  `_build/install_update_20261026_{preservation,drift}.log`, and
  `_build/install_update_20261026_2/history_verification.json`.

**Not done:** the release folder still lists 2026.10.4.4 as its newest. The
team gets this version only when `NoteCraft_Setup_2026.10.26.1.exe` and its
`.txt` go into the release folder (an upload, not done).

**Size question asked during the build:** UPSC is 1,073 MB of the 2,146 MB
package (its libraries 823 MB, ffmpeg 193 MB, the DPP bank 53 MB). Without it
the installer would be about 335 MB, against 705 MB now. No change was made;
the user has to choose.

## B.Sc. category and typeset notes — 26 October 2026

The user supplied six B.Sc. Wallah sample notes (`Downloads\Lec 01 .pdf`,
`Lect 01/13/27/170.pdf`, `Lecture 14.pdf`; LaTeX/pdfTeX) and asked for the same
format in a new category, with a better strategy. No original or engine copy
was edited; no build, install, upload or paid generation was run.

**Format, measured from the samples (PyMuPDF), not guessed:**
- A4 on a faint blue page (250,252,255), with 32.4 pt side margins.
- Lato 2.015 text at 10.91 pt on a 14.35 pt line; Computer Modern formulas;
  CM Sans Bold box titles (`SFSX1095`).
- Six box styles with exact colours: definition, concept, formula, warning,
  note, summary. Corners 8.5 pt (3 mm), frame 0.6 pt, title bar 15.73 pt.
- Booktabs and grid tables; `Figure N:`/`Table N:` captions.
- Header "B.Sc. Wallah | B.Sc. Notes"; footer "B.Sc. Wallah | page | Concept •
  Understand • Apply".

A hand transcription of `Lec 01 .pdf` rendered by the new code tracks the
sample's baselines within about 1.7 pt on page 1 and 4 pt on page 2. The table
columns land on the sample's x positions.

**Engine (`note_studio/typeset/`, adapter `note_studio/engines/typeset.py`),
in process, PW AI through the shortnotes copy's `pw_access`:**
1. **Notes.** One Gemini call with the lecture PDF and a JSON schema
   (`document.schema()`). The engine's prompt is `prompts.py`
   (REVISION `typeset-notes-v1`); every rule layer is added after it.
2. **Tidy.** Local: numbers typed into headings are removed ("3.4 4.
   Pigmentation"; genus abbreviations such as "E. coli" are kept). Open
   brackets are closed, stray markup is dropped, and loops in trees are broken.
3. **Review.** Optional, on by default. A source-grounded call corrects facts,
   names and broken sentences by JSON pointer, applied only where the text is
   unchanged, and lists missing topics. The samples' own slips are the target:
   "Paramecium … prokaryote", "charateristics", "Systemic position".
4. **Figures** (up to 6, operator's choice 0/3/6). Each is drawn from the
   model's precise description through `/api/gemini/image`, the PW Books
   proven route. Its labels are then read back. A misspelt picture is redrawn
   once with the faults named, and the better one is kept. A picture that
   cannot be drawn is left out. A spent budget stops further pictures without
   failing the notes.
5. **PDF** (`render.py`, fpdf2 + HarfBuzz; mathtext for TeX-spaced formulas).
   Pagination is better than the samples':
   - headings stay with their text;
   - a box never leaves fewer than two lines on a page, and short boxes move
     whole (no lone "Unit vectors…" page);
   - a figure that does not fit waits while the text fills the page, and goes
     in at the first later place it fits (no half-empty pages);
   - table headers repeat on each page, and the caption stays with the last
     row.

   Hindi uses Hind for Devanagari (shaped); Hinglish and English use Lato.
6. **Quality report.** `quality_report.json` per run: verdict passed or
   needs_attention. Attention is raised by a review that could not be made,
   missing topics, figures with label faults, formulas printed as text, page
   overflow, or the wrong language.

**Category (data):** built-in pack `note_studio/packs/bsc/`. It is seeded into
`~/.note_studio/categories/bsc` on first start only if absent, then editable in
Settings → Categories.
- Subjects: Physics, Chemistry, Mathematics, Botany, Zoology (plus Auto,
  Other).
- Languages: English, Hindi, Hinglish.
- Rules: `all-subjects.txt` plus one per subject.
- The header, footer and brand come from `branding`, so another category can
  reuse the type with its own names.

**Other changes:**
- `note_types.json`: type `typeset_notes`, engine `typeset`, with stages
  notes/qc/figures.
- `models.py`: "Drawing the figures" stage; the engine is Gemini only.
- `make_service.execute_typeset` and `signin.proxy_token_provider`.
- `requirements.ENGINE_PROMPTS`, `categories.seed` and
  `engine_catalog.ENGINES` ("Part of NoteCraft").
- What's new tour `2026-10-26-bsc-typeset`; New notes guide.
- README, doc 07.
- Fonts (OFL, licences beside them) in `note_studio/static/fonts/typeset/`:
  Lato ×4, CMU Sans ×4 (TeX table removed), Hind ×2.

**Validation:** `tests/test_typeset_notes.py` adds 33 tests, offline with a
stubbed PW AI. They cover:
- the tidy rules, markup and TeX spacing;
- the layout text, fonts and branding;
- box and heading splits at every page position, and Hindi;
- New notes → Smart Queue → run → download;
- review corrections and missing topics, the figure redraw and Needs attention;
- sign-in hold, spent budget, a refused schema retried with the shape, and
  fallback to the second model.

`test_note_types` and `test_category_packs` were updated for the new type and
pack. Full suite: **302 passed in 353.50s** (the 269 of 23 October plus 33),
with pyflakes clean (`_build/bsc_typeset_20261026_tests.{log,xml}`). An
offline run of the whole pipeline and screenshots of New notes (B.Sc.) and
Settings → System were inspected.

**Gates:**
- compare: **5,696 files before and after**; zero lost files or JSON entries,
  zero original-project changes, zero data changed.
- drift: only the existing allowed differences.

Snapshots: `_build/{before,after}_bsc_typeset_20261026.json`; logs:
`_build/bsc_typeset_20261026_{compare,drift}.log`. The installed app (3100)
and the source app were not touched; a temporary preview on port 3197 with a
scratch data folder was started and stopped.

**Not yet verified (needs the user's go):**
- No paid run: the prompt and schema are tested only against the stub, so the
  first B.Sc. lecture run is the real check of content quality and cost.
- Whether the image route and `gemini-3.1-flash-image` are allowed for this
  account is unproven. If refused, figures are left out and the run says so.
- Not yet in an installer: the build copies `note_studio/` (code and fonts)
  as usual.

## Built and installed 2026.10.23.1 — 23 October 2026

The user explicitly requested building and installing the Gujarati correction
update. Built **2026.10.23.1** with the normal builder, existing Google app
registration/team update configuration, `--keep 1000` and `--keep-package`.
Added the Gujarati correction tour and updated the New notes/Automation guides.
No release was uploaded and no paid generation was run.

**Installed:** the normal silent installer updated the existing per-user
installation from **2026.10.15.1**, exit code **0**, with no Windows restart.
The idle old launcher was closed through its normal window-close handler;
no unrelated processes were stopped. The new launcher PID **14332** and bundled
Python PID **5980** serve **http://127.0.0.1:3100**. Release and instance APIs
confirm the installed channel/version. Home, New notes, Automation and System
settings return 200; the new Gujarati guide text is present. All **98 source
application files** match installed bytes; release JSON matches semantically.
The existing OneDrive Desktop shortcut points to the installed executable.

**Installer:** `dist/team/2026.10.23.1/NoteCraft_Setup.exe`, with the versioned
copy, quick start, release notes and SHA256.txt alongside it. Both installers
are **703,105,220 bytes**. Independent SHA-256 checks match both copies and
the builder record:
`48aaca162c131291f011c7e8d31342319675519a6f233125ac1f60c26f051b9c`.

**Validation:** **269 app tests passed in 553.76s**. Packaged third-party/import
checks passed: NoteCraft 43, UPSC 152, PW Books 38, Notes QC 48. Launcher check,
all 13 packaged pages, version/update metadata and all three offline child
engine workflows passed. A separate Gujarati sample used only the packaged
runtime/app and rendered with readable Gujarati and **zero local quality
issues**; the new editorial schema is available in the package. Engine drift
passes with only the existing allowed differences. Staging and packaging
verification: `_build/2026.10.23.1-eij0_77i/verification.json`; Gujarati check:
its `gujarati-offline-qa/verification.json`. Logs/XML are
`_build/install_update_20261023_{build.log,tests.log,tests.xml,drift.log}`.

**Preservation:** SQLite backups and exact row comparisons for the installed
and local-test databases are in `_build/install_update_20261023/`. All saved
run/item/event/queue/sequence rows are identical. Installed history remains
16 runs, 123 items, 314 events and 16 queue entries; local-test history remains
10 runs, 146 items, 196 events and 10 queue entries. Both integrity checks pass
with no foreign-key findings. No setting keys were removed; the only changed
setting at verification was installed `update_checked`. The source/local-test
app was left running with its data unchanged.

Guard snapshots watch **5,684 files before and after**, with zero lost files,
zero JSON entries lost and zero original-project changes. Changed files are
the installed live database and the shared Google token refreshed on startup;
the token's JSON keys/entry counts are preserved. Raw snapshots are
`_build/{before,after}_install_update_20261023.json`, with the comparison in
`_build/install_update_20261023_preservation.log`. Installed verification,
history comparison, checksum and installer-exit reports are retained in the
installation work folder. Earlier builds and this build's staged package
were retained.

## Gujarati reviewer correction patterns — 23 October 2026

The user provided reviewer screenshots across Accountancy, Business Studies,
Economics and Statistics and authorized code changes to prevent recurrence.
Implemented general Gujarati rules, without chapter-specific heading counts or
deletion lists. The copied engines and original projects remain untouched.

**Content:** `note_studio/gujarati_editorial.py` extends the existing Gujarati
prompt and replaces automation's whole-lecture duplicate review with one
source-PDF-backed review. It can group/reorder source topics, merge later
introductions into their proper section, remove covered repetitions or
source-unsupported strings, and correct existing strings using source evidence.
Corrections use validated JSON pointers and reach table cells and schematic
labels. Section plans must account for every input section exactly once;
distinct table/visual slots, signed formulas and unique details survive merging.
Retained repetition references are protected against exclusion. Emptying the
entire lecture is rejected. Missing/incomplete/invalid reviews retain content
and become local findings in the automation quality receipt. Run instructions
are forwarded to the review. Legacy uploads run the same review once; page
groups defer it until automation has merged the whole lecture.

**PDF:** `note_studio/gujarati_layout.py` keeps ordinary inline numbers, years,
ratios, percentages and US abbreviations in the surrounding Gujarati face;
source numerical values and genuine equations remain intact. Normal table rows
stay together and table headers repeat after page turns. Exceptionally tall rows
retain the engine's line-slicing fallback. Glossary continuation panels omit the
duplicate caption and keep ordinary terms whole. Process flows use connected
vertical steps and move together when they fit a fresh page. The formula
composer in `gujarati_math.py` now aligns standalone operators to the math axis,
fixing low subtraction signs. Existing responsive-card handling is regression
tested against title-only opening pages.

**Validation:** full app suite **265 passed in 301.62s**. The final focused suite
is **40 passed in 48.19s**, including all 20 new reviewer regression cases and
20 existing Gujarati generation/math tests; the full run was collected before
the last four focused cases were added. Pyflakes passed. Engine drift passed
with zero unapproved differences. Offline visual QA inspected all five pages of
`output/pdf/gujarati-review-20261023/`, including matching numeral sizes,
centred minus signs, glossary continuation, intact rows and connected steps.
No paid model generation, build, install or upload was performed. Source app
restart is needed; existing PDFs/executables were not rewritten.

**Preservation:** guard snapshots watched **5,684 files before and after**:
zero lost files/JSON entries and zero original-project changes. The only
changed watched file was the live `~/.note_studio/note_studio.db`. Read-only,
immutable SQLite inspection passed integrity/foreign-key checks; counts are
16 runs, 123 items, 314 events, 16 queue entries and 10 settings. The latest
run event is 11:05 IST, before this task; the normal update-check timestamp
14:38:18 IST matches the database modification time. Reports and reproduction
scripts: `_build/gujarati_review_20261023_{tests.xml,focused.xml,preservation.json}`,
`_build/gujarati_review_{smoke,preservation}.py`, and the before/after snapshots.

## Installer 2026.10.17.1 — 17 October 2026

The user requested building an installer of the locally running source.
Built **2026.10.17.1** with the normal installer builder, existing Google
registration/team update configuration, and `--keep 1000` to preserve build
history. No installer was installed or uploaded.

**Installer:** `dist/team/2026.10.17.1/NoteCraft_Setup.exe`, with the versioned
copy, release notes, quick start and SHA256.txt alongside it. Both executable
names are **703,097,875 bytes**. Independent SHA-256 verification of the
versioned installer matches the builder record and checksum file:
`19d6f67fea363a39e1078d082b590a048992a8aea04ff1838c0bcf80bf29e179`.

**Validation:** **249 tests passed** in 477.66 seconds. Packaged imports passed
for NoteCraft (43), UPSC (152), PW Books (38) and Notes QC (48). The desktop
launcher check, all 13 pages, update metadata and all three offline engine
samples passed. Engine drift contains only the existing allowed integration
differences. Reports: `_build/installer_20261017_{tests.xml,tests.log,build.log,drift.log}`;
packaging verification: `_build/2026.10.17.1-j78muhnw/verification.json`.

**Preservation:** the live app finished run **13** during this build. The raw
guard reported STOP when normal `job_queue._finish` cleanup removed its
temporary queue PDF. Read-only investigation confirmed the original upload
is retained byte-for-byte at `~/.note_studio/runs/13/input/`, matching both
raw snapshots. The run is complete, its queue entry is done, SQLite integrity
is **ok**, and there are no foreign-key findings. The database now contains
13 runs, 95 items, 258 events and 13 queue entries. No user data was changed
to clear the alert, and the guard was not modified.

Raw snapshots and the STOP report remain in `_build/`. Documented durable
snapshots exclude only that exact verified queue duplicate: **5,677 files
before, 5,680 after; zero lost files/JSON entries and zero original-project
edits**. Expected changes are the live database and run 13's three new output
files. Evidence: `_build/installer_20261017_preservation_review.json`,
`_build/verify_installer_preservation_20261017.py` and
`_build/installer_20261017_preservation_durable.log`.

## Installed update 2026.10.15.1 — 15 October 2026

The user requested installing and updating after the source app was started
locally. Built the current source with the normal installer builder and
installed **2026.10.15.1** over **2026.10.9.2** in the existing per-user
installation. The installer completed with exit code **0**, without a Windows
restart, and the desktop shortcut is present. No release was uploaded.

**Running:** installed NoteCraft launcher PID **9876**, bundled Python PID
**744**, at `http://127.0.0.1:3100`. Instance and update-status APIs confirm
the new version and installed channel. Home, Automation and System settings
return 200. The source app on 3101 and its separate local-test data were left
running. No paid generation was started.

**Validation:** **249 tests passed** in 542.76 seconds. Packaging verified
43 NoteCraft imports, all child-engine imports (UPSC 152, PW Books 38,
Notes QC 48), the desktop launcher's check, all 13 pages, update metadata,
and the three offline child-engine sample runs. Engine drift passed with
only existing allowed integration differences. All **96 installed app files**
match the source byte-for-byte; release metadata is semantically identical
(source LF versus packaged CRLF).

**Preservation:** SQLite backups and verification are in
`_build/install_update_20261015/`. Every saved row is identical: installed
history has **9 runs, 91 items, 180 events and 9 queue entries**; the local
test history has **10 runs, 146 items, 196 events and 10 queue entries**.
Both integrity checks pass, foreign-key checks are empty, and sequence rows
are unchanged. Changed settings are only `update_checked` in both databases
and installed `whats_new_state`; no setting keys were removed. The shared
Google token refreshed during normal startup/polling, with JSON keys kept.

The raw data guard reported STOP because the installed database's **empty
WAL (0 bytes)** and temporary SHM file disappeared during normal SQLite
cleanup. Raw snapshots are retained. After the read-only history/integrity
investigation, explicitly documented durable snapshots exclude only those
two exact paths: **5,664 files before and after, zero lost files or JSON
entries, zero original-project edits**. The guard itself was not changed.
Snapshots: `_build/{before,after}_install_update_20261015{,_durable}.json`.

**Installer:** `dist/team/2026.10.15.1/NoteCraft_Setup.exe` (703,097,071
bytes), with the versioned copy, notes and SHA256.txt alongside it. SHA-256:
`397700a072271bfc62ea7d9f71862538a542b1715d81b55706bd0b2a47a41394`.
Build verification: `_build/2026.10.15.1-7sj3h17p/verification.json`.
Install log: `_build/install_update_20261015/install.log`. Existing build
history was kept (`--keep 1000`).

## Gujarati words inside formulas — 14 October 2026

The user supplied `ભાગીદારી _ વિષય-પ્રવેશ Concise Notes.pdf` and screenshots
of Gujarati words appearing as circles inside fractions/equations. Short Notes
sync (dry run and actual run) reports **0 files refreshed**, with the three
integration files preserved: no formatting code was missing. Engine drift
passes with only the existing permitted integration differences.

The cause is Matplotlib mathtext's missing Gujarati glyph/shaping support,
which the existing prose-font hook did not cover. New app-level
`note_studio/gujarati_math.py` wraps `notesbot.math_render.render_latex` through
`shortnotes_extensions.install()`. Gujarati text labels use BalooBhai2 and
HarfBuzz in FPDF, composed with fraction bars and the existing symbol renderer,
then rendered to transparent PNG under the shared PDFium lock. Nested
fractions work. Expressions without Gujarati delegate to the original renderer
unchanged; unsupported label syntax fails instead of producing dummy glyphs.
Original and copied engine formatting files, prompts and cache keys remain
unchanged. The page guides and What's new describe the fix.

**Validation:** focused suite **41 passed**; full NoteCraft suite **249 passed**
(241 previously, eight added cases). Tests cover Gujarati labels, fractions,
nested fractions, exact English/numeric PNG and metric parity, rejection of a
malformed formula, and the real notes-PDF/local-quality pipeline. Reports:
`_build/gujarati_formula_focused_20261014.xml` and
`_build/gujarati_formula_full_20261014.xml`.

**Corrected document:** `output/pdf/ભાગીદારી _ વિષય-પ્રવેશ Concise Notes - corrected.pdf`
repairs **11 formula images** in the supplied **six-page** PDF. The source
lecture was read to verify the labels; the capital-interest image also now
includes the multiplication sign between rate and time. All original
non-image text and page dimensions are preserved. Poppler renders of all six
finished pages were inspected for readability, spacing and overlaps. The
original supplied PDF is untouched. No saved notes JSON exists for this run
(caching was off), so this is a direct image repair, with no paid AI generation
or fabricated review receipt. The Drive/Sheet outputs were not replaced.
Reproducible repair and visual evidence live in `_build/gujarati_formula_review/`.

**Preservation:** before/after snapshots each contain **5,666 files**, with
zero lost data files/JSON entries and zero original-project edits. Only the
test database and the shared Google token file changed. The database includes
normal local-app startup/update metadata; every saved row in all **7 runs,
96 run items and 7 queue entries** is identical across the restarts.
`integrity_check` is **ok**, with zero foreign-key findings. The token's write
time is 17:02:19 IST, consistent with the normal Google refresh during startup;
its JSON keys were preserved. Gate snapshots:
`_build/{before,after}_gujarati_formula_fix_20261014.json`; history verification:
`_build/gujarati_formula_review/history-verification.json`.

**Running locally:** detached source app, Python PID **13132**, at
`http://127.0.0.1:3101/automation`, using the existing isolated test home.
Its instance identity, HTTP 200, formula guide and What's new API were verified.
All runs are idle and the user's queue hold remains **stop**. Run 7 was stopped
by the user after two completed lectures; no paid run was started by the agent.
The installed app on 3100 was not changed or stopped. No installer was built.
Metadata: `_build/pdf_chip_local_server_20261014.json`; logs:
`_build/gujarati_formula_local_{stdout,stderr}_20261014.log`.

## Automatic Gujarati in Sheet automation — 14 October 2026

The user requested connecting Gujarati to Sheet automation, running it
locally, and detecting the language automatically like English/Hindi.
`note_studio/automation_languages.py` supplies additive startup hooks:

- Classic and catalog rows recognize **Gujarat**, **Gujarati** and Gujarati
  script batch names and select `gujarati` before generation/cache planning.
- Auto-language sources also detect predominantly Gujarati readable text in
  the first six PDF pages. The original Hindi/Sanskrit detection takes
  precedence; other existing language mappings remain unchanged. Image-only
  or unextractable PDFs need the batch-name signal for reliable selection.
- Source detection promotes Gujarati before the original generation, font,
  rendering and final-review pipeline, including translated sheet headers.
  Gujarati chapter cells are preserved; known subjects and the lecture label
  are localized. Untranslated fields use the generator's Gujarati metadata
  rather than overwrite it with English.
- There is **no language dropdown**: the final implementation is automatic,
  following the user's clarification. The page guide and What's new explain it.
- Original and copied engine files, their prompts, cache-key functions,
  columns, output naming and Drive properties remain unchanged.

**Validation:** final full NoteCraft suite **241 passed** (225 before this
change, 16 new cases), including real Gujarati PDF text detection and the
complete generation/render/final-quality pipeline with the model replaced by
the offline fixture. English/Hindi and original-app parity checks pass.
`_build/gujarati_automatic_full_20261014.xml` records the final result. An
initial PDF extraction assertion needed to ignore shaping-only zero-width
characters, as the existing Gujarati extraction test already does.
Engine drift passes with only the existing allowed differences.

**Data gate:** the raw comparison initially reported STOP because the test
database's transient `-wal` and `-shm` sidecars disappeared during SQLite
checkpointing/restart. Feature work paused for investigation. Read-only
`integrity_check` is **ok**, `foreign_key_check` has zero findings, and every
pre-existing run, row item and queue entry is identical to the saved original
database. The raw snapshots are retained. Explicit durable-file snapshots
exclude only those two named sidecars and compare **5,664 files before and
after**, zero lost files/JSON entries and zero original-project edits.
The test database is the sole changed durable file. The user started new
run/queue item **7** in the local app; all six earlier runs and all 50 earlier
row items remain. Reports are `_build/*gujarati_automation*20261014.json`.
The guard itself and the database were not rewritten to clear the alert.

**Running locally:** the updated source app is detached on
`http://127.0.0.1:3101/automation`, Python PID **5152**. It keeps the existing
test home `~/.note_studio/local_tests/pdf_chips_20261014_153610`, shared sheet
list and Google sign-in. The automation page returns 200, shows the automatic
Gujarati guide and `gujarat note`, and has no sign-in block. It was opened in
the usual browser. Metadata: `_build/pdf_chip_local_server_20261014.json`;
launcher: `_build/restart_gujarati_automation.py`; stdout/stderr:
`_build/gujarati_automation_local_*_20261014.log`. The previous foreground
test process was already absent; the installed app on 3100 was not stopped.
The user's new Gujarat run is active and its live log confirms
`lang=gujarati`. No installer was built or installed, and the agent did not
start a paid sheet run.

## Review and fix for catalog PDF attachments — 14 October 2026

The user's installed Sheet automation run **6**, `gujarat note`, completed
with **0 lectures made, 46 invalid_link failures, INR 0.00**. Connector reads
confirmed `Gujarat Short Notes || Commerce`, tab **Notes** (gid 0), stores
all 46 sources in **J2:J47** as Drive PDF smart chips. The formatted cell
values are PDF filenames; their chip metadata contains valid Drive URLs.
The first attachment's Drive metadata confirms `application/pdf`.

The copied engine's classic sheet path already uses `SheetClient.cell_hyperlink`,
but `CatalogFlow.plan` only parses the displayed value. This reproduces the
reported error without downloads or AI calls. `note_studio/automation_links.py`
now installs the existing hyperlink/chip fallback around catalog planning at
app preparation. It replaces the source value only in an immutable row copy;
plain URL rows retain the original planning behavior. Guide and What's new
text describe PDF chips. Original and copied engine files are unchanged.

**Validation:** NoteCraft suite **225 passed**, including eight attachment
regressions (Drive chips, hyperlinks, linked text, web PDFs, invalid values,
metadata errors and repeated initialization). Copied catalog/sheet engine
tests **299 passed** with a dummy offline spreadsheet ID. The first engine
test run had one missing-profile assertion because the original `.env` is
intentionally absent; rerunning with the documented offline test setting
passes. No real sheet profile was changed. A planning replay of the actual
46 chip URLs verifies identical plans/cache identities to plain URL inputs
using mocked Drive access; it does not verify download access to every PDF.
Reports: `_build/pdf_chip_*_20261014.*`.

**Preservation:** before/after guard snapshots contain **5,650 files** each,
zero lost data/JSON entries and zero original-project edits. Engine drift
passes. The only data hash change is the running installed app's
`~/.note_studio/note_studio.db`; its background update check occurred at
15:06:36 IST between the 15:03:40 and 15:08:32 snapshots. Run 6 and its
46 failed items remain unchanged; tests use isolated data folders.

**Delivery:** this fixes the source project. The installed app is still
**2026.10.9.2**; no build, installation or paid retry was requested or run.
`output/gujarat-note-pdf-links.txt` contains the 46 observed Drive URLs in
row order, ready to paste into Notes!J2:J47 as an immediate workaround.
The sheet itself was inspected read-only.

**Local test server requested by the user:** source NoteCraft is now running
at `http://127.0.0.1:3101/automation` (server PID 25332). The installed app
remains on 3100. The test server uses a SQLite backup and copied category
packs at `~/.note_studio/local_tests/pdf_chips_20261014_153610`, with the
existing shared sheet list and Google sign-in. The saved queue had no active
tasks when copied. Server identity and the automation page's HTTP 200 were
verified; the new PDF-chip guide and `gujarat note` profile are present and
there is no sign-in block. The page was opened in the usual browser. The
in-app Browser backend was unavailable, so there was no browser UI test.
No sheet run or paid generation was started by this launch.
Launch metadata is `_build/pdf_chip_local_server_20261014.json` and the
launcher is `_build/run_pdf_chip_test.py` (exec session 32536).

## Latest Short Notes and UPSC source sync — 12 October 2026

The user requested copying their recent Short Notes / UPSC Notes changes into
Note Studio. Both documented original projects were read only and refreshed
using `NoteStudio_Kit/tools/sync_engines.py` and `shutil.copy2`.

- Short Notes: **13 files refreshed**, including chemistry bonds/states,
  escaped percentages, degree/comparison notation, PDF rendering, quality
  checks, shared prompts and their regression tests.
- UPSC: **11 files refreshed**, including Drive transcript access/error
  handling and use of supplied transcripts before fetching/transcribing video.
- Previous copies are preserved in
  `_build/engine_sync_backups/20261012-105126/{shortnotes,upsc}/`.
  Each engine's `COPIED_FROM.md` lists its refreshed files.
- NoteCraft's permitted category/account/model/extra-instruction hooks remain.
  Their differences were reviewed against the current originals. Gujarati
  support, user category rules, saved runs, sign-ins and queue state are kept.
- The registry now reports the original Short Notes generation revision
  `concise-theory-v13-chemistry-bonds-states` and quality revision
  `concise-theory-quality-v4-chemistry`. Existing cached files were not removed.
  `tests/snapshots/categories_20261012.json` records the current original's
  prompt hashes for 56 category/subject pairs; rule blocks, switches and
  category fingerprints remain identical to the 8 October snapshot, which is
  preserved alongside the Phase 0 snapshot.
- All four UPSC note styles offer **More options → Existing Drive transcript**.
  The full text passes through the form, queue, adapter and `engine_main.py`
  into the original's `transcript_text_override`. Text shorter than the
  original's 25-word minimum is rejected before queueing. The recording link
  stays required. Supplied text bypasses recording retrieval/audio extraction
  and has its own progress message. The guide and What's new tour describe it.

**Validation:** final NoteCraft full suite **217 passed** (the previous 214
plus three supplied-transcript cases); affected Short Notes suite **560
passed**; affected UPSC suite **289 passed, 11 skipped**. UPSC skips are ten
missing sample-lecture fixtures and one standalone sign-in template that the
copy intentionally does not carry. Short Notes tests use a dummy offline sheet
profile because the original `.env` is not copied. No paid generation was run.
The original-app parity helper was updated for its newly added transcript
argument. Empty and supplied transcript paths produce identical prompts,
outputs and relevant metadata in the original and the NoteCraft child; the
supplied path records zero transcript-retrieval time. The form-to-queue test
also verifies the supplied text reaches the generated run unchanged apart
from outer whitespace. Gujarati, automation parity and budget checks pass.
Initial test logs and final XML/log reports remain under `_build/`.

**Gates:** `before_engine_sync_20261012.json` →
`after_engine_sync_20261012.json`: **23,248 files before and after**, zero data
changes/additions/loss, zero JSON entries lost, zero originals touched. Drift
passes with only the previously listed integration differences and NoteCraft
entry files. A subsequent dry run finds no pending source files to refresh.
The machine-readable report is `_build/engine_sync_20261012.json`.

This task updates the source project. The installed desktop bundle receives
these changes after its next build/update; no installer was built or installed.

## Gujarati and manual automation quality — 9 October 2026

The user asked for Gujarati Short Notes and to run NoteCraft locally so they
can compare its output with Short Notes sheet automation. This extends the
authorized engine synchronization and local installation work below.

**Current: NoteCraft 2026.10.9.2 installed and running at
`http://127.0.0.1:3100`.** Open
`/new?category=foundation&type=concise_handdrawn`, select Gujarati (ગુજરાતી),
and leave “Use sheet automation style and quality checks” enabled. NEET-JEE
offers the same language and option. Existing PW sign-in is ready, automatic
updates are enabled, both saved runs remain, and `queue_hold=stop` is preserved.
The 8 October gateway budget limitation below is historical: actual Gujarati
generation succeeded today using the existing authorized sign-in and model.

**Implementation and preservation**

- No original or copied engine source was changed during this extension.
  `note_studio/shortnotes_extensions.py` supplies additive Gujarati prompt,
  renderer, Unicode extraction, and quality-review hooks at app startup.
  Existing-language prompts remain unchanged. Gujarati body, headings,
  subject/audience, page labels, and callouts are supported; formulas, units,
  proper names and useful first-mention English terms retain their meaning.
- Bundled Baloo Bhai 2 regular/bold fonts are shaped with HarfBuzz. Gujarati
  word measurement uses the same shaped face as drawing, so long lines wrap
  within their cards. The original Sanskrit Unicode-map repair is reused for
  Gujarati PDFs. Fonts are registered only for documents that need Gujarati.
  Source: [Google Fonts Baloo Bhai 2](https://github.com/google/fonts/tree/main/ofl/baloobhai2),
  with the accompanying OFL license bundled. `_build/prepare_gujarati_fonts.py`
  records the download and static-font conversion.
- Built-in category migration adds Gujarati only when the existing language
  list is still the stock list. Custom language lists and all other metadata
  are preserved. Each changed category has a `.before-gujarati.bak` copy.
- New manual hand-drawn runs use the unchanged original
  `sheets_bridge.generator.generate_notes_pdf` by default: lean generation,
  grouping, whole-lecture duplicate audit, rendering and final-PDF quality
  review. Per-run instructions and branding controls pass through app hooks.
  The legacy Upload path remains available when the option is disabled.
- Quality receipts are downloadable as `quality_report.json`. Unresolved
  findings produce `needs_attention` while retaining the generated PDF.
  Gujarati local checks also flag English-only metadata/callout labels.
- The original automation defaults per-group source review off; NoteCraft
  mirrors that setting. Turning the original setting on enables those extra
  coverage reviews. Do not claim that each source page was separately reviewed
  in the current default path.
- QBG One background-download/ready-install-popup behavior from 8 October
  remains enabled. No remote release was uploaded or published in this task.

**Quality evidence**

- Final complete NoteCraft suite: **214 passed**, in 352.97 seconds.
  A focused final run also passed all 20 checks. New tests cover Gujarati
  menu/migration, prompt/context isolation, shaped PDF text and layout,
  metadata checks, queue output/receipts, and unresolved-review status.
- `tests/parity/automation_driver.py` compares the actual original automation
  with the NoteCraft adapter using identical controlled model responses for
  NEET physics and Foundation maths. Requests, notes, pages/text, normalized
  PDF hashes, quality receipts and costs match. Existing Upload parity and
  protected prompt checks still pass. Independent live AI calls can vary;
  this proves identical engine behavior with identical model responses.
- Final actual-model Gujarati check: three-page controlled QA lecture about
  reflection and plane mirrors, clearly labelled as a test source; one-page
  Gujarati notes PDF. Existing `gemini-3.7-flash` sign-in made three paid calls
  (generation, duplicate audit, final review), total **₹2.05**. The receipt
  passed, reviewed PDF page 1, with no open/advisory issues and no corrections.
  PDFium rendering was visually inspected: Gujarati glyphs, headings, formula
  `i = r`, and line wrapping are readable and within the page/card bounds.
  Files: `output/pdf/live-gujarati-check/`, including `verification.json`,
  the source, final PDF, notes and `live-gujarati-page-1.png`.
- The first actual-model attempt cost ₹2.51. Its retained artifact exposed
  English metadata and a long-line wrapping issue; both were fixed before the
  final tests/build. It remains under `live-gujarati-check-before-layout-fix/`.
  The separate `Gujarati Short Notes - style sample.pdf` is an offline fixture,
  not the live result. These checks did not add artificial runs to the user's DB.
- Browser skill was loaded, but no in-app browser backend exists in this
  session. Actual browser visual verification is not claimed. Installed HTTP
  checks passed all 13 pages, both Gujarati forms/default quality controls,
  sign-in, database integrity, update settings, and **513** package manifest
  hashes. `_build/installed_verification_20261009.json` records them.
  The app was launched normally. Automatic approval review blocked the extra
  browser-tab command, with only “blocked by policy” provided as its reason.
  The local URL is available to the user for interactive verification.

**Final gates and installer**

- `before_gujarati_20261009.json` → `after_gujarati_20261009.json`:
  **22,702 → 22,704 files**, no data or JSON entries lost, no originals touched.
  Expected changes: the two built-in category JSON files gained Gujarati,
  their two backup files were added, SQLite saved its update state, and the
  existing Google token renewed. Final engine drift passed with only the
  previously listed permitted integration hooks.
- Final installer: `dist/team/2026.10.9.2/NoteCraft_Setup.exe`,
  **768,556,528 bytes**, SHA-256
  `29e94f4172659c0bf62fa0d2fd208f03889fb318f1b666a4f5fcdab31e0ce075`.
  The versioned installer, release notes, quick start and checksums are beside it.
- Package imports, scanner, launcher, packaged HTTP/startup and mocked child
  engine checks all passed. ZIP compression was used; libraries remain bundled.
  Final package report: `_build/2026.10.8.1-3pfmrofv/verification.json`.
  Earlier 8.2 report is preserved as `verification_2026.10.8.2.json`.
- Idle app closed normally; installer returned **0**, no Windows restart.
  Log: `_build/install-local-2026.10.9.2.log`. Installed bundle hashes match
  the final source manifest and the server reports installed version 9.2.
- The unfinished 9.1 installer is explicitly named
  `dist/team/2026.10.9.1/NoteCraft_Setup.exe.incomplete`. Never install or
  distribute it. Only the owned unfinished build/compiler were stopped;
  the completed 8.2 app remained intact until the normal 9.2 upgrade.

## Current engine sync and automatic downloads — 8 October 2026

The user's request authorizes analysis of the current Short Notes and UPSC
projects, refreshing their engines in NoteCraft, reusing available credentials,
and enabling QBG One's background-download / install-prompt workflow.

**Installed: NoteCraft 2026.10.8.2**, running at `http://127.0.0.1:3100`.
Automatic updates are enabled. Existing PW sign-in is ready. Both saved runs
remain, and SQLite integrity is `ok`. Real AI generation is still blocked by
the exhausted PW gateway allowance described below.

**Analysis and engine parity**

- Originals: `Downloads/shortnotes-core` and
  `Downloads/Upsc_Notes_2/upsc_Notes`, the sources already documented by this
  project. They are read only. Initially 22 Short Notes files and 41 UPSC files
  differed; additional new original files were missing from the copies.
- Refreshed 26 Short Notes and 47 UPSC code/assets/test files using
  `shutil.copy2`. Before-image copies are in
  `_build/engine_sync_backups/`; `COPIED_FROM.md` records the refresh.
- Short Notes follows the original's PDF extraction → visual inventory →
  generation → source-coverage and final-quality checks → hand-drawn PDF path.
  Current science-format prompts, diagram/equation/render repairs, Sanskrit
  handling, automation runner and cache revision are now carried together.
- UPSC follows its original `run_pipeline`: class recording and slides →
  transcript/source access → DCN/simple/Mains/Prelims prompts → Word layout,
  quality/error reports and PDF export. Its current DMP/DPP selection/export
  code is also copied. NoteCraft's adapter still supplies the original app's
  defaults; the configured notes/speech/image models match the original `.env`.
- Only the permitted category-pack, per-run account/model, and append-only
  instruction hooks differ. The instructions-empty UPSC prompts match all 18
  original prompt cases. Short Notes parity covers model request hashes,
  normalized PDF bytes, extracted text, page count, filenames and costs.
  Independent live AI calls can vary; this verifies the same engine and
  identical output when given the same model responses.
- The Short Notes original has advanced its own generation cache revision to
  `concise-theory-v11-science-format-diagrams`; the registry now reports that
  same value. Existing caches/outputs were preserved. The 4 October category
  baseline is retained; `categories_20261008.json` records current-original
  prompt hashes and is also checked against the live original in tests.
- The refreshed Drive transcript code separates caches by account and checks
  access on cache reuse. NoteCraft now supplies the signed-in account identity
  alongside the fresh token in the child environment. Token renewal handles
  both naive and timezone-aware credential expiry timestamps.

**Credentials and live limitation**

- Existing authorized PW Google sign-in: `prashant.kumar15@pw.live`.
- Existing team key: `qbg-studio-bot@sage-tribute-501712-e9.iam.gserviceaccount.com`.
  It successfully reads the existing NoteCraft release folder. Credentials
  remain in their established stores; tokens/private keys were never printed.
- Tiny live calls on the configured Short Notes `gemini-3.7-flash` and UPSC
  `gemini-3.5-flash` both returned the
  original's `ModelBudgetError`: the PW gateway allowance is exhausted.
  Real generation remains dependent on the administrator renewing it.
  NoteCraft now shows that actionable message rather than a generic PDF error.
- The previous NoteCraft-only budget-driven provider switch was removed so
  the current original's permanent budget-stop semantics are preserved.
  Legacy alternate-model settings are kept, with accurate UI labels.

**Automatic updates**

- Ported the current QBG One `update_delivery.py` (read only, 8 October):
  startup/five-minute background checks, downloads that allow work to continue,
  `.part` files promoted only after hash/size/Windows-header verification,
  and persistent verified installers in `~/.note_studio/update_downloads/`.
- No installation during an automatic download. The pop-up appears only when
  ready; Install update is explicit, with a ten-minute reminder on dismissal.
  Installation rechecks the cached file and avoids downloading it a second time.
- Active runs and running queue items block installation. Queue claiming and
  the install hold share a lock, preventing new paid work from starting during
  the restart. An install failure releases the update hold. Downloads never
  hold the queue. After restart, an empty queue releases its update hold;
  waiting jobs require Continue. Existing user stop/pause holds are preserved.
  The poller also stops during server shutdown.
- Settings/guide/tour explain automatic downloads and the ready-only prompt.

**Validation**

- 482 Short Notes regression tests passed (a dummy offline sheet id supplies
  the standalone-screen test's expected profile; original `.env` not copied).
- UPSC full copy suite: 1,619 passed, 48 skipped, one inherited assertion
  failure in the old Streamlit screen. It expects an “Open the practice
  builder” button after the original UI moved practice into root tabs. The
  same single test was run read-only against the original and fails identically.
- New tests verify automatic downloads without a browser, duplicate-download
  refusal, cache reuse/tamper checks, invalid/incomplete executable refusal,
  active-work protection, queue holds, and poller shutdown. A JavaScript DOM
  test verifies progress, no early pop-up, reminders and explicit install.
- Browser skill loaded, but this session exposes no browser backend. HTTP,
  JavaScript behavior and packaged-start checks provide verification; no
  visual browser verification is claimed.
- NoteCraft's final complete suite passed: **202 tests**, including the
  packaging scanner and queue-recovery regression checks.
- Gate snapshots: `before_engine_update_20261008.json` and
  `after_install_engine_update_20261008.json`: all 22,702 files remain, no
  data lost, no JSON entries lost, no original touched. Expected changes are
  the saved update check in `note_studio.db` and the existing Google token's
  renewal. The intermediate `after_engine_update_20261008.json` also passed.
  Final engine drift reports only the listed permitted integration hooks.
- The full UPSC test suite generated fixture runs under the engine copy;
  these were preserved in `_build/upsc_engine_suite_artifacts_20261008/`.
  They are excluded from the installer and removed from the engine code tree.
- The current UPSC source contains a public Drive playback identifier used
  by [yt-dlp's official extractor](https://github.com/yt-dlp/yt-dlp/blob/master/yt_dlp/extractor/googledrive.py).
  The package secret scanner initially treated it as a private Google API
  key. It now exempts only that exact public literal's SHA-256 in that exact
  source file. Tests prove other key values and paths are still refused;
  no engine source or actual credential was exempted or altered.
- The build supports `--resume-work` under this project's `_build/`, reuses
  staged libraries, re-copies current source and reruns every verification.
  This avoids copying the large dependency folders again after a rejected
  package. Runtime/library imports all passed (NoteCraft 43, UPSC 152,
  PW Books 38, QC 48). Clean packaged startup, all 13 HTTP pages, update
  status, launcher checks and mocked child-engine runs passed. The PDF
  exporter is intentionally stubbed in the mocked generation checks;
  actual machine prerequisites (LibreOffice, fonts, FFmpeg and workbooks)
  were checked separately and are ready.

**Installer and installed verification**

- Final installer: `dist/team/2026.10.8.2/NoteCraft_Setup.exe`,
  767,923,091 bytes. SHA-256:
  `3b8748ddd2063bb57fb3b7c702c686a1df591c5684a019eb0d8d33c3e1e25e1d`.
  The versioned installer, release notes, quick start and checksum file are
  beside it. ZIP compression was used for this release; the default build
  still uses LZMA2. All libraries remain bundled.
- Installation succeeded with exit 0, without restarting Windows. Started
  the installed launcher and verified version, automatic updates, 13 pages,
  release-folder configuration, database integrity and preserved sign-in.
  All 509 installed code/engine-asset manifest hashes match the package.
  Both saved runs and the existing `queue_hold=stop` remain intact.
- `_build/installed_verification_20261008.json` records the installed checks.
  `_build/2026.10.8.1-3pfmrofv/verification.json` records the final .2 package
  checks; its `verification_2026.10.8.1.json` preserves the earlier result.
  `_build/install-local-2026.10.8.2.log` records successful installation.
- The .1 installer is superseded. Its first local installation attempt
  rolled back because Windows Restart Manager could not close all apps.
  The old app then closed normally; no unowned process was force-killed.
  The .2 build also includes the subsequently verified queue-recovery fix.
- This release was installed locally and **has not been uploaded** to the
  team Drive folder. To roll it out, publish the versioned .2 installer and
  matching notes file using the documented release workflow. This PC's
  background updater is enabled for subsequent releases in that folder.


## Phase 10 — Hand-over — 4 October 2026

- **`README.md`** was rewritten for whoever looks after NoteCraft. It covers:
  - what it is and its four engines;
  - running it, installed and from the project folder, and its ports;
  - the folders, and where data lives;
  - adding a category (no code) and adding a note type (code, with the real
    file names);
  - releasing an update (QBG One's workflow);
  - tests and gates.
- **Retiring the old apps.** The old apps stay on disk, untouched; Claude never
  deletes them. Each can stop being used day to day once its paid check in
  NoteCraft has been compared with the old app:

  | Old app | NoteCraft replaces it with | Retire after |
  |---|---|---|
  | Short Notes Studio (`shortnotes-core`, the old exe) | New notes → hand-drawn notes; Automation (the sheet) | one real lecture (the user made one in the installed copy on 4 Oct) **and** one real sheet row. Never run the old exe's sheet automation and NoteCraft's on the same sheet at once |
  | UPSC Notes (`Upsc_Notes_2\upsc_Notes`) | New notes → UPSC; Practice (Mains practice, DPP) | one real class and one real Mains practice set |
  | PW Books handwritten notes (`handwritten_notes_automation_complete`) | New notes → NEET-JEE → PW Books handwritten | one real deck |
  | UPSC file QC (`upsc_file_QC`) | Check notes (on any run, or an upload) | one full UPSC check. The account must be in the PW whitelist's "upsc_file_QC" column |

- **Keep the original folders on this PC even after retiring them:**
  - the project-folder NoteCraft runs the child engines on their `.venv`;
  - Runs → From older apps reads their old runs;
  - the build copies each engine's libraries from there.
- **QBG One is a separate app,** not part of NoteCraft. NoteCraft only copied
  its update workflow and uses its service account to read the release folder.
- **Open items, each needing the user's word:**
  - the paid checks above;
  - the next release, which carries the launcher port fix;
  - optionally a smaller installer (about 550 MB, by dropping the old Streamlit
    screens' packages and PW Books' unused Playwright);
  - optionally teaching `data_guard` to skip SQLite's `-wal`/`-shm` files.

## Phase 9 — Team installer, updates, tours — 4 October 2026

Status: **done.** The user's go covered all of these:
- installed on this PC;
- updated through the button, 2026.10.4.3 → 2026.10.4.4;
- release folder <https://drive.google.com/drive/folders/1vQXzi3kWd-k_LnVcvF-Izeq2tKEND0zO>,
  built into release.json from 2026.10.4.4.

**Install-then-update check** (doc 06's Phase 9 check), 4 Oct 2026, 23:24-23:52:
- `.3` installed silently to `%LOCALAPPDATA%\Programs\NoteCraft`, with desktop
  (OneDrive desktop) and Start-menu shortcuts.
- Its Settings → Updates was pointed at the folder.
- Check for updates found "2026.10.4.4 is ready to install", with its notes.
- The top bar showed "Update to 2026.10.4.4"; pressing it (POST
  `/update/install`, as the button does) started the download.
  - Download through Drive: 702 MB in about 23 min, SHA-256 checked.
  - The helper started the installer silently: `exit 0`, about 3½ min.
  - NoteCraft restarted itself and answers 2026.10.4.4, with the state
    "Updated to 2026.10.4.4."; the button is hidden again.
- `data_guard compare after_phase_9 → after_phase_9_update`: **nothing lost, no
  original touched.** Expected changes:
  - the user's own run (`runs\1`) survived the update;
  - the user's Google sign-in refreshed the shared token;
  - the installed copy's first start upgraded the UPSC and NEET-JEE packs, with
    `.bak` copies kept.

**Publishing:** `--publish` could not upload into this My Drive folder.
- The service account owns no storage.
- prashant.kumar15@pw.live, the NoteCraft sign-in here, has no access to the
  folder.
- The user dropped `NoteCraft_Setup_2026.10.4.4.exe` and `.txt` in by hand
  (QBG's documented way).
- The service account reads the folder, so teammates find updates.

**Launcher fix after `.4` was staged** (the user saw "port clash, opens the
already running app"):
- `launch.pick_port` looks for this NoteCraft first, on any port in 3100-3110.
- Any other app or NoteCraft copy on a port is skipped for the next free port,
  and is never opened.
- The old refusal "Another NoteCraft copy is running" (exit 1, so the desktop
  launcher's "could not start") is gone.
- NoteCraft's 3100-3110 never overlaps 3000 (old Short Notes), 8000-8009 (QBG
  One) or 8501-8510 (Streamlit tools).
- In the next release.

**Size** (the user asked): 702 MB installer, 2.19 GB installed.
- Libraries: UPSC 823 MB, PW Books 450, QC 311, NoteCraft 296.
- ffmpeg 193 MB, DPP bank 53 MB, Python 37 MB, code about 13 MB.
- Each engine carries its original's whole environment, so shared packages
  repeat (numpy ×4; PyMuPDF, pandas, pyarrow ×3), as do the old Streamlit
  screens' packages (streamlit, pyarrow, pandas, pydeck: about 130-160 MB per
  engine).
- PW Books also carries Playwright (103 MB), which its code never imports.
- Dropping those would bring it to about 550 MB, and needs the user's OK (it
  departs from "exact copy of each environment").

- **User decisions:**
  - Inno Setup installer.
  - The DPP bank travels in the package.
  - **QBG One's update workflow, copied** (4 Oct): "show update button beside
    the smart queue in blue, constantly highlighted, with the current version",
    then "copy the same update workflow just like qbg", then "you can copy
    service account too".
- **Copied from QBG One** (`QBG_Complete_Toolkit/QBG_Studio_Vibecraft/backend/studio`,
  read in place, nothing there changed):
  - `updater.py` → `note_studio/updater.py`, with QBG's logic line for line:
    - the Drive folder list and Drive's SHA-256;
    - download with size and hash refusal;
    - the detached PowerShell helper and exit 0;
    - `.result` exit-code read back after the restart;
    - the 15-minute lock;
    - `publish`.
  - `release.js`: a pop-up once per new version, with "Later" remembered in the
    browser. The button starts the update and shows the download %. The page
    reloads when the new version answers.
  - QBG's `.update-dialog` styles and its Settings → Updates card.
  - The build pieces, in `packaging/`:
    - `build_version.py`, `start_installed.py`, `desktop_launcher.cs` (tray,
      "Starting…", single instance), `launcher.manifest`;
    - `notecraft_setup.iss`: per user, a fixed AppId, no deletes;
    - `build_installer.py`, from `build_team_installer.py`.
  - The team's service-account key. The user's go; the copy prints only the
    email, `qbg-studio-bot@sage-tribute-501712-e9.iam.gserviceaccount.com`.
    - It now sits in `~/.note_studio/team_key.json`. Settings → System →
      Updates can add or remove it; only the email is ever shown.
    - The build carries it to `_internal/app/deployment/service_account.json`
      (QBG's `--team-key`; default = the key added in Settings, `--no-team-key`
      leaves it out).
- **Different from QBG, on purpose:**
  - Reading falls back to the person's own Google sign-in, which has the Drive
    scope already.
  - Publishing tries the service account (Shared drive only) and then the
    signed-in person (a person's Drive has storage).
  - An update refuses to start while notes are being made.
  - Errors are redacted (no tokens on a page).
  - `NOTE_STUDIO_OFFLINE` never reads Drive.
- **The top bar:** `v<version>` chip and the blue **Update to X** button beside
  Smart Queue, pulsing all the time it is there. It uses `nav.newer`, not
  `nav.update`: Jinja finds a dict's own `update()` method first, so the button
  never hid.
- **Installed layout:** `%LOCALAPPDATA%\Programs\NoteCraft\NoteCraft.exe`, with
  `_internal\python` (a copy of this PC's Python 3.13.5), `_internal\app` (the
  project, without tests, runs or secrets) and `_internal\libs\<engine>`.
  - NoteCraft's own libraries plus Short Notes are copied from this PC's Python:
    84 packages.
  - Each child engine gets its original's `.venv\Lib\site-packages`, exactly as
    that app runs it.
  - `engine_boot.py` puts an engine's folder first, then runs its unchanged
    `engine_main.py`.
  - `engine_host.command()/probe()` choose that route only when installed. A
    project-folder copy runs exactly as before.
- **The installer carries the Google sign-in registration**
  (`deployment/client_secret.json`), as the old Short Notes exe and QBG do. It
  is checked to be only `installed` client fields; tokens are refused.
- **Build checks:**
  - **QBG's `verify_runtime_imports`, per library folder:** NoteCraft 43; UPSC
    143 and PW Books 38 (third-party modules plus every `src` module); QC 48.
  - **Missing requirement filled in:** the build found the QC tool's
    `pyspellchecker`. Its `requirements.txt` and its released exe have it; its
    development `.venv` does not, which is why its 10 baseline spelling tests
    fail. The build adds a declared requirement from this PC's Python when the
    version fits (0.9.0), and says so.
  - **`verify_clean` + QBG's secret patterns:** only the registration and the
    team key may be secret-shaped, and both are checked.
  - **Clean start, with no sign-in, keys or originals:** `NoteCraft.exe
    --check`, 13 pages, the version, the Update button, `/update/status`, and
    Check setup's UPSC probe on its own libraries.
  - **One mock run per engine on the packaged copy** (`smoke_engines.py`): UPSC
    and PW Books end `needs_attention` (only the PDF step is stubbed); the QC
    basic check ends `complete`.
  - **Compiled with the ISCC from QBG's build cache,** used in place.
- **Tours/guides:** "Welcome to NoteCraft" has 7 steps, including Smart Queue
  and updates. The `/settings` guide covers Updates.
- **Builds** (`dist\team\`, 702.5 MB each):
  - `2026.10.4.2` has no team key: keep it as "A" for the install-then-update
    check.
  - `2026.10.4.3` has the team key and is the one to release.
  - Each has `NoteCraft_Setup_<v>.exe`, `.txt` notes, `SHA256.txt` and
    `QUICK_START.txt`.
- **Also fixed:** `db.recover()` now stops running work and sets the restart
  hold in one transaction. A test's leftover queue pump could start the next
  item in between; in the app the pump starts after `recover()`. Build `.3`
  was staged before this fix; the next build carries it.
- **Tests:** NoteCraft 184 passed (154 at Phase 8). The engine copies are
  unchanged (drift), so their own suites stand as at Phases 5-8.
- **Gates** (`after_phase_9.json` vs `after_phase_8.json`): drift is clean, but
  compare said **STOP**: `note_studio.db-wal` and `-shm` are "gone", and
  `note_studio.db` and the new `team_key.json` are listed.
  - Checked: the WAL was **0 bytes** at Phase 8, the `-shm` file holds no
    data, `note_studio.db` keeps its size (49,152 bytes), and
    `PRAGMA integrity_check` reads `ok` (read-only, `immutable=1`).
  - SQLite deletes both files when the last connection closes, and nothing
    else had the database open: NoteCraft on 3100 was not running, and was not
    stopped by Claude.
  - The one database change is the key copy clearing the stored update-check
    result.
  - Reported to the user, who went on ("yes install it"). `data_guard` is
    unchanged; teaching it to skip SQLite's `-wal`/`-shm` files was offered,
    not done.

## Phase 8 — Check notes (the UPSC file QC tool) — 4 October 2026

Status: **built and tested offline.**
- The basic checks were run for real, with no AI.
- A full, paid UPSC check still needs the user's go. It needs the account in the
  **"upsc_file_QC"** column of the PW whitelist; this tool's `pw_access` APP_NAME
  differs from the notes engines' "Handwritten Notes Automation".

- **User decisions:** every AI call goes through the PW proxy only, and web search
  (Claude through the proxy) is allowed.
- **Copy:** `engines/notes_qc/` (90 files). No engine file changed; drift shows only
  `engine_main.py` and `COPIED_FROM.md`. The copy's own suite matches the original's
  baseline exactly: 209 passed, the same 10 `test_spelling_check` failures.
- **`engines/notes_qc/engine_main.py`:**
  - checks the files with app.py's own `run_pdf_qc_batch` call (app.py:224-230);
  - reports each file in app.py's words (app.py:270-301: PARTIAL SCAN, unreadable AI
    report, check not run, filtered out, all refuted, N errors);
  - outputs the workbook plus the per-file reports;
  - PW-only: `GEMINI_API_KEY` and `GOOGLE_API_KEY` are removed from the child's
    environment, and `src.grounded_lookup._api_key` is replaced at run time to return
    "" (no file edited);
  - if PW refuses the account, the engine quietly skips its AI stages; NoteCraft says
    so in plain words, naming the whitelist column, and holds the queue;
  - `"full": false` runs only the checks that need no AI.
- **Who gets which check:** the tool's AI prompts are written for UPSC class notes.
  UPSC runs and uploads marked "UPSC notes" get the full check. Other notes get the
  basic checks (spelling, names, leftover markers, repeats), with no sign-in and no
  cost, as doc 08 suggests ("basic checks only" until a category has QC rules).
- **NoteCraft:**
  - `check_service.py` / `check_routes.py`: `/check` (upload a PDF, Word, PowerPoint,
    text or image file and choose UPSC or other) and **Check these notes** on every
    finished New notes run (its Word file, else its PDF, copied in).
  - Checks are runs (`source='check'`) in the Smart Queue's Notes lane, with the
    report downloads, Try again / Check again, and Stop.
  - Settings → AI models has a Check notes row (Gemini; the tool's own Claude fallback
    when the Gemini budget is spent).
  - All "coming soon" pages are now built.
- **Tests:** NoteCraft 154 passed (146 at Phase 7). `test_notes_qc_engine.py`:
  - **App-path parity:** the original's own `app.py` call (from its source) against
    NoteCraft's `engine_main`, basic mode, on the tool's test PDF. The same error-report
    workbook row for row, and the same `qc_result.json`.
  - The direct key is never used, even when set.
  - An upload checked end to end; "Check these notes" on a PW Books run.
  - A full check without sign-in holds the queue; upload problems; the AI models row.
- **Gates** (`after_phase_8.json`): nothing lost, no original touched. Drift: notes_qc
  adds only `engine_main.py`.

## Phase 7 — PW Books handwritten notes — 4 October 2026

Status: **built and tested offline (mock mode).** One real deck (paid) still needs the
user's go.

- **Copy:** `engines/pw_books/` from the working tree, including the files git does not
  track yet (`src/image_filter.py`, `src/style_config.py`, `equation_kit/`, two tests),
  plus `pw-app-kit/` for the kit-contract tests. 95 files, no secrets.
- **Copy's own suite:** 176 passed, 5 failed (the original: 181 passed). The 5 are
  `test_auth_refresh.py` refresh cases. They need the Google client settings in the
  original's `.streamlit/secrets.toml`, which is not copied on purpose, so they can
  only pass there. Noted in `copy_engine.py`.
- **`engines/pw_books/engine_main.py`** (new). It runs a deck exactly as the app does:
  - the fixed settings (app.py:1052-1062);
  - the backend processing mode (PROCESSING_MODE, default high_quality; app.py:1248-1261);
  - the model routing (`load_routing_config` / `check_models`, no probes by default /
    `resolve` / `available_chain`; app.py:1321-1341);
  - the `run_pipeline` call (app.py:1383-1406).

  Environment and models:
  - The models come from Settings → AI models as `NOTES_/VISION_/QC_MODEL_PRIMARY/
    FALLBACK_1/FALLBACK_2` and `IMAGE_MODEL_NAME`. The defaults equal the app's.
  - The token is passed as a plain argument, so `src/pw_auth.py` is unchanged and not
    used.

  What it reports:
  - Steps come from the pipeline's own stages, called by name; costs come from
    `gemini_generate` / `mathpix_ocr` / `gemini_image`.
  - Errors use the app's words ("Gemini API failed: …", "Processing failed: …").
  - A missing PDF or a page placeholder means needs attention.
- **Allowed change:** the extra-instructions hook in `src/prompt_builder.py`
  (`_with_extra` on `build_generation_prompt` and `build_merge_prompt`).
- **NoteCraft:**
  - The type `pw_books_handwritten` is ready. NEET-JEE offers it. A built-in NEET-JEE
    pack still seeded with only the hand-drawn type gets it added on start, with a
    `.bak`; an operator's own list is kept.
  - The form:
    - the app's four subjects only, with "Select subject…" required;
    - English or Hindi;
    - Concise/Complete and the exam;
    - under More options: maths rendering, strict equations, extra instructions;
    - PDF or PowerPoint uploads, one run per file.
  - Child engines share `note_studio/engines/child.py`; `make_service.CHILD_ENGINES`
    lists them.
  - PW Books receives only the type, category × type, profile and run layers
    (`requirements.APPLIED`). NEET-JEE's general rule files are the hand-drawn engine's
    own format rules. The New notes card and the run page show only what applies.
  - Settings → AI models has the PW Books rows: notes, slide pictures, checking and
    images; Gemini only.
- **Tests:** NoteCraft 146 passed (135 at Phase 6). `test_pw_books_engine.py`:
  - Prompt parity: the copy is byte-identical to the original for every subject × note
    type × language × exam × maths setting. With extra text: the original prompt, then
    the block.
  - **App-path parity:** the original's own `app.py` settings, mode, routing and call
    (taken from its source by `tests/parity/pw_books_app_driver.py`) against NoteCraft's
    adapter + `engine_main`, in mock mode. Same notes, slides data, filter report, run
    metadata (routing and models included) and output files.
  - One deck end to end through New notes; form problems; a PowerPoint accepted; the
    pack upgrade; only its own rule layers.
- **Gates** (`after_phase_7.json`): nothing lost, no original touched. Drift: pw_books
  `src/prompt_builder.py` (allowed) plus `engine_main.py`.

## Phase 6 — Practice: UPSC Mains practice (DMP) + DPP — 4 October 2026

Status: **built and tested offline.**
- Mains practice is tested with a canned-reply client (no cost).
- DPP is tested with the real question bank (DPP uses no AI).
- A real paid Mains practice set still needs the user's go.

- **Decision taken by default (the user said "start" without answering).** The DPP
  workbooks are read where they are.
  - Default: the UPSC engine copy's `data\` folder (copied in Phase 0), which is the same
    place the old app looks.
  - Settings → System → DPP question bank can point to another folder, for example a
    shared copy for teammates.
  - The installer question (carry the 55 MB bank or not) stays for Phase 9.
- **`engines/upsc/engine_practice.py`** (new Note Studio file; `engine_main.py`
  dispatches every action other than "notes" to it). One step = one child process, as
  one button press is one step on the old app's page:
  - **DMP steps** (app.py:1302-1560):
    - `dmp_questions` → `service.generate_questions`;
    - `dmp_answers` → `service.generate_answers` (only the ticked questions with no
      answer yet);
    - `dmp_export` → `export.export`, into `<copy>/dmp/sheets`, as app.py:1409. The
      question paper gets the ticked questions; the answer sheet gets every answered
      one, as in the app.
    - The client is app.py's `_dmp_client` (`DEFAULT_MODEL`, a new `upsc-dmp` task id
      per step).
  - **DPP steps** (app.py:1678-2325):
    - `dpp_topics`, `dpp_counts`, `dpp_build`, `dpp_eligible`, `dpp_pick`,
      `dpp_replace`, `dpp_remove`, `dpp_export`;
    - the file names, the zip, the DPP No. and the subject follow app.py:1978-2113
      (that logic lives in the page, so it is reproduced there, line-referenced).
- **The old run is never written.** The old app writes DMP and DPP into
  `runs/<lecture>/dmp|dpp/`. Here, starting a practice set copies the lecture's notes
  files and `run_metadata.json` (copy2) into `runs/<id>/source_runs/<lecture>/` in
  NoteCraft. The engine works on that copy with `runs_dir`, the way app.py treats an
  uploaded note.
- **The question bank cache.** Reading the bank takes about 35-50 s. The parsed
  `load_masters()` result is pickled in `~/.note_studio/engines/upsc/dpp_cache/`, keyed
  on both workbooks' path, date and size plus the reader's own code. Later steps take
  about 1.5 s.
- **NoteCraft:**
  - `practice_service.py` and `practice_routes.py` (`/practice`,
    `/practice/<id>`).
  - Each practice set is a run with `source='practice'`. Its page state (topics, set,
    seen, exports) is in `runs/<id>/practice.json`.
  - Paid steps (questions, answers) wait in the Smart Queue (kind `practice`, Notes
    lane; a missing sign-in holds the queue). Free steps run at once, one at a time
    per set.
  - Practice lists NoteCraft's finished UPSC classes and the old app's runs.
  - The DMP page:
    - questions by level, with ticks;
    - answers shown in place;
    - "Make model answers for the ticked", "Question paper (ticked)" and "Model
      answers sheet";
    - several sets per lecture, with a picker.
  - The DPP page:
    - subject, chapter and weaker-match filters, as the app has them;
    - the Marathi notice (English or Hindi only);
    - verified-only;
    - by difficulty (available counts, default min(5, available)) or pick myself (25 per
      page, ticks kept in order);
    - the set with Replace and Remove;
    - "Start a new set" (what was shown stays shown);
    - DPP No. and subject, then six files.
  - New notes shows the two practice types as links to Practice. `/runs/<id>` of a
    practice set opens Practice. Check setup now lists the DPP question bank.
  - `app.js`: the confirm question can come from the pressed button (one form, several
    actions).
- **Fixes found while testing:**
  - A restart test raced the queue pump; the "paused" hold now stays until `recover()`.
    Same in `test_queue.py`.
  - `db.connect()`: two connections turning a brand-new database to WAL at the same
    moment got "database is locked" at once. It now retries briefly. Only tests switch
    data folders under a running pump.
  - Practice question text is Markdown in the engine; its escapes ("1\.") are removed
    for display.
- **Tests:** NoteCraft 135 passed (129 at Phase 5). `test_practice.py`:
  - **Mains practice** on a mock class:
    - questions through the queue, 10 in three levels;
    - 2 answers;
    - both sheets, named `..._DMP_07_...` from the lecture's DCN No.;
    - download;
    - the class's folder byte-for-byte unchanged;
    - path guard.
  - **DPP from an "old app" run**, with the real bank:
    - topics, counts, set, Replace, Remove, six files `..._DPP_07_...`;
    - "Start a new set", then Pick myself: no question already shown is offered again;
    - the old run byte-for-byte unchanged.
  - Guards, New notes → Practice, the Settings folder (refused unless both workbooks
    are there; reset), sign-in holding the queue.
  - The UPSC copy's `src/` is unchanged since Phase 5 (drift), so its own suite stands at
    1392 passed / 8 skipped.
- **Seen in the preview:** a real DPP set built from one of the old app's runs. The
  gates show that run unchanged.
- **Gates** (`after_phase_6.json` against Phase 5):
  - Nothing lost, no original touched, no data changed.
  - Drift as before, plus the new `engine_practice.py`.
- **Not done:**
  - the optional "Edit notes text + Rebuild";
  - the old app's DMP/DPP "Upload notes" route (PDF/TXT/MD from anywhere): Practice
    works from finished runs only.

## Phase 5 — Engine host + UPSC notes — 4 October 2026

Status: **built and tested offline (mock mode: no sign-in, no network, no cost).**
Still waiting on the user:
- the paid check, one real class compared with the old app;
- the paid checks from Phases 2 and 3.

- **The "ask first" question settled itself.** Both copies' `pw_access.py` already use
  APP_NAME "Handwritten Notes Automation", so one whitelist column and one cost line
  cover both. Nothing changed.
- **`note_studio/engine_host.py`** (QBG `stream_command` + `stop_process`):
  - one child process per run: `<python> engines/<id>/engine_main.py --request
    <run>/request.json --out <run>`, cwd = the engine folder;
  - output is JSON lines (step / cost / warning / output / done); any other line goes to
    `<run>/engine.log`;
  - the environment is UTF-8 and unbuffered, with no bytecode written;
    `NOTE_STUDIO_*` / `SHEETS_BRIDGE_*` settings are not passed on;
  - the Google token goes only into the child's environment (`NOTE_STUDIO_PW_TOKEN`),
    never into `request.json`;
  - each child gets its own TEMP (`<run>/tmp`);
  - Stop is `taskkill /T /F` (the whole tree);
  - every child is in a Windows job object with KILL_ON_JOB_CLOSE, so a class cannot
    keep running and spending after NoteCraft is closed or crashes.
- **Runtime.** The UPSC child runs on the original app's own `.venv` Python, read only
  (`PYTHONDONTWRITEBYTECODE`), until Phase 9 bundles a runtime. NoteCraft's Python
  lacks `yt_dlp` and `youtube_transcript_api`. `NOTE_STUDIO_UPSC_PYTHON` overrides it.
- **`engines/upsc/engine_main.py`** (new file; no edit to any engine file except the
  hook below):
  - sets `HANDWRITTEN_NOTES_ROOT` (the copy), `HANDWRITTEN_NOTES_ENV` (a path that
    never exists), `RUNS_DIR` / `OUTPUT_DIR` (inside the run folder) and the model
    names from `request.json` **before** importing `src`;
  - calls `run_pipeline` exactly like app.py: the backend defaults at app.py:2729-2759
    and the call at app.py:3059 (`workflow="upsc"`, `note_type="complete"`,
    `area="auto"`, strict quality, all QC / DCN / source options on, the error report,
    the app's own logo);
  - maps the stage labels to the app's own "Step n/5" words (`STEPS` +
    prefix rules);
  - puts the copy's ffmpeg on PATH only when none is there, as the packaged launcher
    does;
  - points the engine's writable cache (`src/qc/paths.app_data_dir`) at
    `~/.note_studio/engines/upsc`, not the old app's `%LOCALAPPDATA%\UPSC_Notes`;
  - reports each call's proxy-reported `cost_inr` as a cost event, by wrapping
    `pw_access.gemini_generate` / `gpt_generate` at run time;
  - maps errors to the app's plain words (`user_message`, `_FRIENDLY_ERRORS`);
    `PermissionError` is a sign-in problem and holds the queue;
  - status: no PDF or no error report → needs_attention.
- **Allowed change: `engines/upsc/src/prompt_builder.py`.**
  - `EXTRA_INSTRUCTIONS` + `_with_extra()` wrap the returns of `build_upsc_prompt`,
    `build_upsc_dcn_prompt`, `build_dcn_chunk_prompt` and `build_dcn_merge_prompt`.
  - With empty text each prompt is returned unchanged.
  - Requirement layers 2-7 go in as one block at the very end.
- **NoteCraft:**
  - 4 UPSC types ready (DCN, simple, Mains-ready, Prelims-ready).
  - The `upsc` pack is switched on.
    - A seeded pack still byte-identical to Phase 2's is upgraded on start, with a
      `.bak`; an edited one is left alone. The user's own copy is unedited, so it is
      upgraded.
    - First subject: "Not set (as in the old app)" (`upsc`, what the app sends for an
      empty subject box).
    - The language must be chosen (the app's rule).
  - New notes for a class:
    - a recording link (required, as in the app) and optional slides (.pdf / .pptx /
      .ppt);
    - lecture title and DCN No.;
    - under More options: DMP No., DPP No. and extra instructions;
    - one queue item per class, in the Notes lane.
  - Run page:
    - Stop for a running class;
    - Word / PDF / Excel / text downloads;
    - the engine's warnings;
    - the recording link;
    - a needs-attention note.
  - Settings → AI models follows each engine's rules: UPSC has notes, speech and
    pictures stages, two models where the engine has a fallback, and no GPT for speech.
  - Settings → System → Check setup: the engine's Python and packages, ffmpeg/ffprobe,
    LibreOffice or Word, and the fonts (Coming Soon, Kalam). New notes warns when no PDF
    maker is found.
  - Runs → From older apps: the original's `runs\`, read in place, offering only what
    the app's page offered; "Test run" marks mock/fake-only runs.
    - All 88 runs there now are test runs written by the original's own suite during the
      Phase 0 baseline (today 02:58-03:01). They are left as they are; deleting them is
      the user's decision.
- **Tests:**
  - NoteCraft: 129 passed (106 at Phase 4). New:
    - `test_engine_host.py`: events, token only in the environment, own TEMP, crash,
      Stop ends the grandchild.
    - `test_upsc_engine.py`:
      - prompt parity: the copy's 18 builder prompts are byte-identical to the
        original's; with extra text, the original prompt + the block;
      - **app-path parity**: the original's own `app.py` defaults block and
        `run_pipeline(...)` call, taken from its source by `tests/parity/upsc_app_driver.py`,
        against NoteCraft's adapter + `engine_main`, in mock mode with slides and a
        link. Result: identical `prompt_upsc.txt`, the same output files, the same
        run_metadata keys and settings;
      - one class end to end through New notes → Smart Queue → child → run page →
        download;
      - no sign-in, form problems, de-duplication, older runs (read only, path
        guards), Check setup, AI model stages, the pack upgrade, and Stop.
  - UPSC copy, its own suite, run alone: 1392 passed, 8 skipped (reference files and
    the PyInstaller build are not on this computer), 0 failed. Original baseline: 1394
    passed, 6 skipped; Phase 1 copy: 1390 / 9 / 1 failed.
    - A first run that overlapped with another engine test gave 47 skips and 1 failure;
      run alone, it was clean.
    - The suite writes test output into the copy's `runs\`; it was removed afterwards.
  - Shortnotes copy: unchanged this phase (drift).
- **Gates** (`after_phase_5.json` against Phase 4):
  - Nothing lost, no original touched, no data changed or new.
  - Drift: shortnotes `categories.py` and `pw_transport.py`; upsc `src/prompt_builder.py`
    (all allowed) plus the new `engine_main.py`.
- **Not done / open:**
  - The chunked DCN path (long classes) is checked at the prompt-builder level (byte
    identical), not by a full mock run: mock mode turns chunking off.
  - The app's developer-only options (depth, quality level, fact mode, templates) are not
    offered; the app's normal page does not offer them either.
  - UPSC classes share the Notes lane with hand-drawn notes (one at a time).
  - The What's new tour comes in Phase 9. Page guides were updated (Overview, New notes,
    Runs, Settings).

## Phase 4 — Smart Queue, Settings, Add category — 4 October 2026

Status: **built and tested offline (stubbed model and Google, no cost).** Not yet tried
live: a real budget-spent switch (it needs a provider whose budget is actually spent).
The paid checks from Phases 2 and 3 (one real lecture, one real sheet row) still need the
user's go.

- **Per-run model (allowed change, told to the user):**
  - Where: the copy's `sheets_bridge/pw_transport.py`.
  - What: `install(token_provider, model=, fallbacks=)` keeps the model, the account and
    the fallback order in a context variable (`_RUN`). Two runs at once each keep their
    own. A thread that never installed uses the last install, as before.
  - A PW "budget exceeded" answer moves the run to the next model of the *other*
    provider for the rest of that run, and the spent provider rests 30 minutes
    (`_SPENT`). With no fallbacks the error stands, as in the original.
  - The data_guard reason was updated. The engine copy's suite is the same as the
    Phase 1 copy: 1602 passed, 2 known failures.
- **Smart Queue (`job_queue.py`, `/queue`, strip on New notes and Sheet automation):**
  - Two lanes: Notes (one queue item per PDF) and Sheets (sheet runs). Each lane runs one
    item at a time, in order; the two lanes run side by side.
  - The queue holds after a Stop, a lost sign-in, a restart, or Pause, until Continue. A
    failed item does not hold it.
  - On restart, the item that was running is marked stopped and never started again (no
    double payment).
  - Remove works on items that have not started; their files are deleted. The same
    request twice is added once.
  - "Try again" and "Make again" add a new queue item. "Start another" is on every run
    page (New notes, or Sheet automation for sheet runs).
  - The one-at-a-time rule of Phase 3 is gone; lanes replace it.
- **Settings is now five tabs:**
  - Sign-in;
  - AI models: model order per note type and stage. The first model makes the notes;
    the next ones are used only on a spent budget. `models.apply()` gives the sheet run
    the same fallbacks, and the Sheet automation model menu now preselects the first
    model from this tab;
  - Categories:
    - edit rule files, with a `.bak` first;
    - add rules for a subject or a note type;
    - Preview, showing every layer a run follows;
    - Check category, which includes "the engine sees it";
    - switch a category on or off (`category.json.bak`);
    - Add category, a form that copies `_template` (`category_admin.py`);
  - Values: the whitelisted knobs, with labels and checks. They are used the next time
    NoteCraft opens;
  - System: engines (their "For" column now lists the switched-on categories that use
    them), note types, storage, about.
- **Fixes found while testing:**
  - `go()` put the toast after a `#section`, so the browser dropped it. This affected
    Settings → Categories and Sheet automation (#live, #sheets, #checks). The toast now
    goes before the `#`.
  - A New notes run that failed before its first AI call (for example at sign-in) could
    show the cost left over from an earlier task. The cause: the engine's cost counter
    falls back to one shared list before `set_task`. The adapter now reports ₹0 when the
    task never started.
  - On narrow screens the gap between the two lanes was doubled.
- **Checks (Phase 4 plan):**
  - `test_queue.py`: 3 PDFs + 1 sheet run. The lanes run side by side, A, B and C in
    order. Stop holds the queue and the next PDF waits; Continue finishes it; a restart
    stops the running item and holds the rest.
  - `test_category_admin.py`: "Test CLAT" with one rules line, added from the Settings
    form only.
    - Check category says the engine sees it.
    - Preview shows the rule.
    - New notes offers it.
    - The prompt the (stubbed) model received contains "CATEGORY: Test CLAT notes." and
      the rule.
    - Rule edits keep a `.bak`, a path outside the pack is refused, and switching off
      takes it off New notes.
  - `test_per_run_model.py`:
    - two threads with different models and accounts;
    - the budget-spent switch to GPT, skipping the other Gemini model;
    - the 30-minute rest;
    - no fallbacks → the original error;
    - Settings → AI models updates the fallbacks and the sheet model menu.
- **Tests:** NoteCraft 106 passed (89 at Phase 3). The `fake_model` / `lecture_pdf`
  fixtures moved to `tests/conftest.py`.
- **Gates** (`after_phase_4.json` against Phase 3):
  - Nothing lost, no original touched, no data changed or new.
  - Drift: `notesbot/categories.py` and `sheets_bridge/pw_transport.py` (both allowed).
- **Not done:**
  - The What's new tour (`whats_new.TOURS`) is built in Phase 9 per the kit's plan.
    Phase 4 updated the page guides (Settings, Sheet automation, Smart Queue).
  - The user's own NoteCraft on port 3100 still runs Phase 3 code. Close and reopen it
    to get Phase 4. The database adds its new column by itself.

## Phase 3 — Sheet automation — 4 October 2026

Status: **built, tested offline, and the dry-run check matches the old CLI exactly.** A
real (paid) row still needs the user's go.

- **User decisions (this phase):**
  - Sign-in reuses the old project's whitelisted Google sign-in.
  - AI calls go through the old project's PW kit (`pw_access`, app "Handwritten Notes
    Automation").
  - `~/.shortnotes_bridge` is shared (the Phase 0 question). `old_app.adopt_default()`
    sets "Use them" where that folder exists and nothing was chosen; Settings can still
    switch to "Keep separate".
- **Run code: the old app's, unchanged.** NoteCraft drives
  `sheets_bridge.webui.RunController` through its own `api_response()` (run, stop,
  preview, tabs, and its option checks `_clean_options`). There is no second copy of the
  run logic. The remote run-log tab is still written by `batch.run_targets` itself.
- **`note_studio/automation_service.py` + `automation_routes.py` + `/automation`.**
  - Run options:
    - sheet, or "All sheets" (the switched-on ones);
    - category (follows the chosen sheet's saved category);
    - subject (from column D / auto / fixed);
    - AI model (`SELECTABLE_MODELS`);
    - page numbers;
    - under More options: rows limit, one row, redo, spend limit, Sanskrit style.
  - Try it first is a dry run. Run now shows the old app's preview (ready rows per tab),
    then "Yes, make the notes".
  - Live card: made / failed / would be made / not reached / spent, the row position,
    Stop after this row, the outcome table with Drive links, and the full log.
  - History: every sheet run is a `runs` row (`source='sheet'`) with one `run_items` row
    per sheet row (outcome, code, Drive link, cost) and the full log saved. It survives a
    restart, and a run left running is Stopped.
  - Problems are in plain words (`CODE_WORDS`).
  - One notes maker at a time: a sheet run refuses to start while a New notes run is
    being made, and the notes worker waits during a sheet run, because the engine's model
    setting is process-wide until Phase 4.
- **Sheet list: `note_studio/sheet_list.py`.**
  - The engine's own `save_profiles` drops unknown keys and keeps no backup, so NoteCraft
    writes the shared `sheets.json` itself:
    - a fresh read before each change, so a sheet the old app just added is kept;
    - every unknown key kept;
    - checked with the old app's reader before writing;
    - `sheets.json.bak` plus dated copies in `~/.note_studio/backups/sheets/` (last 30).
  - Category and note type per sheet live in NoteCraft's DB (`sheet_extras`), never in
    the shared file, which the old app's save would strip.
  - Add a sheet: name + link + "Load its tabs" (the old tab classifier) or every tab,
    plus a notes folder. It is checked with Google as the signed-in person (the old
    `verify_target` / `verify_workbook` / `verify_output_folder`).
  - Edit: name, signature, spend limit, also-PDF, on/off, notes folder, skipped batches,
    category, note type.
  - Remove: list entry only, with a backup.
  - With no sharing choice, the list is refused rather than written into the engine
    copy's folder.
- **Checks** (background, with output captured per thread by `capture.py`):
  - Check setup (`setup_check.run_check`);
  - Test the AI model (`model_check.test_model`, one tiny call);
  - Try one PDF (`model_check.probe_pdf_file`, paid; asks first).
- **The old app being open** is detected by its `Server: shortnotes-local` header on
  port 3000, and the page warns.
- **Check run (read-only, free):** the test sheet "Short Notes Automation TEST
  2026-08-25", dry run, old CLI (`python -m sheets_bridge --dry-run --no-browser
  --profile …`, run from the original unchanged) against NoteCraft (signed in from the
  shared folder; allowlist passed).
  - Both planned rows 70 and 86, with identical plan lines (file, name, output name,
    folder, language, subject, signature, header) and identical skip counts (77 already
    done, 8 not ready).
  - The logs are identical except NoteCraft's two lines from `RunController`
    ("signed in as…", "profile(s): …").
- **Tests:** NoteCraft 89 passed. The new ones cover the sheet list (unknown keys,
  `.bak`, fresh read, the old app's reader and the original's reader in a subprocess,
  extras, rename) and automation through the real `RunController` with fake Google and
  AI (options mapping, history, dry run, all sheets, Stop, errors, sign-in, one at a
  time, restart, add/edit, checks with thread capture, old-app detection).
- **Gates** (`after_phase_3.json` against Phase 2):
  - Nothing lost, no original touched.
  - Data changed or new: `~/.note_studio/*`, from the user starting the Phase 2 build
    (the packs seeded, settings imported; their copy was running on 3100 and was not
    touched).
  - One Google token in `~/.shortnotes_bridge/tokens/` refreshed by the dry-run
    sign-in.
  - The shared `sheets.json` was not changed.
  - Drift: only `notesbot/categories.py` (allowed).
- **Not in the app yet:**
  - a per-run signature override (`--signature`; the sheet's signature field and the
    imported `SHEETS_BRIDGE_SIGNATURE` cover it);
  - the probe's group, language and verify options;
  - a one-off sheet that is not saved (`--spreadsheet-id/--gid`);
  - changing a saved sheet's link or tab (remove and add it again);
  - sheet-level extra instructions (requirement layer 6: the automation path has no hook
    for them).

## Phase 2 — categories, note types, requirements, New notes, Runs — 4 October 2026

Status: **built and tested offline.** The paid check (one real lecture through NoteCraft
compared with the old exe) is still to do; it needs the user's go.

- **Category packs.** They live in `~/.note_studio/categories/<id>/` and are seeded on
  first start, only if absent:
  - `neet_jee` and `foundation`: rules are copied byte for byte (`shutil.copy2`) from
    `engines/shortnotes/notesbot/format_rules/`, and `switches.json` holds that
    category's `rules.json` formats;
  - `upsc` is switched off until Phase 5;
  - `_template` is copied from the kit.

  Built-in definitions live in `note_studio/categories.py` and `note_studio/packs/`. The
  category × note-type rules go in `rules/types/<type>.txt`, so the engine never reads
  them as a subject.
- **The one allowed change in the copy:** `engines/shortnotes/notesbot/categories.py`.
  - When `NOTE_STUDIO_CATEGORY_PACKS` is set, the category list, labels, legacy ids,
    rule texts and switches come from the packs (enabled packs that offer
    `concise_handdrawn`). `#` lines are dropped.
  - When it is unset, behaviour is exactly as before.
  - The snapshot test (`tests/test_category_packs.py` against
    `tests/snapshots/categories_before.json`, made from the original and the copy before
    the change, which were identical) shows `prompt_block`, `commands`, `switches`,
    `fingerprint`, `normalize` and the full prompt hash are byte-identical for every
    category × subject (aliases included), with and without packs.
- **Registry:** `note_studio/note_types.json` + `note_types.py`.
  - `concise_handdrawn` is ready, with the old Upload page's fields and defaults
    (teacher name, PW logo watermark on, teacher-name watermark off, extra instructions
    of at most 1000 characters).
  - The other 7 types and the `notes_qc` tool are "coming".
  - The cache keys are checked against the engine's constants.
- **`requirements.resolve()`.** Layers 1-7, comments dropped, switches merged and a
  fingerprint, all tested. The hand-drawn engine applies layers 3-4 itself (packs); its
  adapter sends layers 2, 5, 6 and 7 as the engine's own "instructions". With only the
  run box filled, that is exactly the user's text.
- **Adapter:** `note_studio/engines/shortnotes.py` re-composes the old desktop Upload job
  (`web_service.run_job` + `studio_server._local_generate/_local_render`) from the same
  engine functions, in the same order. It does not build `JobRecord`, which only accepts
  the old fixed categories and subjects.
- **Parity proof:** `tests/test_parity_upload.py` + `tests/parity/`.
  - A stub replaces only `pw_access.gemini_generate`, so everything else runs for real,
    with no network and no cost.
  - The original's real `run_job` and the NoteCraft adapter each run in their own
    process, for 4 cases: NEET-JEE auto, Foundation Maths with the teacher watermark,
    Foundation Sanskrit with no logo, and NEET-JEE Physics Hindi with extra instructions.
  - In every case the model requests are byte-identical (SHA-256), and the notes, the
    file name, the page count, the page text and the PDF bytes (minus fpdf's time stamp
    and id) are identical.
  - A guard hashes the original's three upload closures, so a change there is flagged.
- **Sign-in:** `note_studio/signin.py` and the Settings card.
  - It uses the copied `sheets_bridge.auth_session.AutomationAuth` on the folder chosen
    in Settings.
  - A saved sign-in is restored in the background at start, never during a page render.
  - "Sign in with Google" opens the browser once.
  - Model calls go through the signed-in account's PW proxy transport, as in the old app.
- **New notes (`/new`).** Category cards → type cards ("Soon" for types that aren't
  ready) → subject and language (the old page's exact lists) → PDF drop area (more than
  one allowed) → teacher name (remembered in the browser) → options → Make notes.
  - Each PDF becomes one run.
  - Form problems are explained in plain words.
  - "Rules that apply" refreshes when the subject changes.
- **Runs (`/runs`, `/runs/<id>`).**
  - Filters: All / Waiting or running / Done / Did not finish, plus category and search.
  - The run page polls every 2 s while active and shows the steps (engine call lines in
    plain words), the cost the proxy reported, Download, Make again / Try again, Remove
    while waiting, and the rules the run followed.
  - One worker makes runs one at a time.
  - After a restart, a run left running is Stopped and waiting runs hold until Continue.
  - Notes made inside the app process cannot be stopped mid-lecture (the old app could
    not either); the page says so.
- **First-run import** (`settings_store.py`):
  - Copies non-secret knobs once from `shortnotes-core/.env` into NoteCraft's settings;
    there are 32 names on the allow-list (the `KNOBS` tuple in `settings_store.py`), and
    secrets are never read.
  - Precedence: the environment, then imported values, then the old exe's launcher
    defaults, applied before the engine is imported.
  - Today the `.env` knobs and the exe defaults are identical.
- **Pages and guides.** New notes and Runs left the coming-soon list (the tiles and menu
  read it). Page guides were added for `/new` and `/runs`. No release is built, so there
  is no what's-new tour yet.
- **Tests.**
  - NoteCraft: 68 passed (the new ones: packs and the snapshot, requirements, registry,
    parity ×4 + guard, New notes end to end with the stub, settings import, plain words).
  - Engine copy, own suite: 1602 passed, 2 failed, the same two known failures as the
    Phase 0 copy.
- **Gates** (`after_phase_2.json`):
  - `compare` against Phase 1: nothing lost, no original touched. One new data file,
    `~/.note_studio/note_studio.db`, created 03:53 by the Phase 1 build being started
    once (empty; no runs, no settings).
  - `drift`: shortnotes has 1 change, `notesbot/categories.py` (allowed).
- **Docs out of date:** the saved name is now `<lecture> Concise Notes.pdf`
  (`output_naming.OUTPUT_SUFFIX`); " - Concise Notes.pdf" is the legacy form, still
  recognised.
- **Not reachable from the app yet:**
  - the sheet automation (Phase 3);
  - Smart Queue, model choice per run, editing categories and rules, Add category, and
    changing values (Phase 4);
  - UPSC and "From older apps" (Phase 5);
  - practice and check (Phases 6-8).

## Phase 1 (skeleton and the look) — "NoteCraft" — 4 October 2026

Status: **the Studio skeleton is built and tested.** The user asked for QBG One's premium
look and a name; "Notes One" was declined, so the name is **NoteCraft** (in
`note_studio/brand.py`, one edit to change; the package and `~/.note_studio` keep the
project name). The four Phase 0 questions are still open; nothing below depends on them.

- **Look.** QBG One's family: an Apple-like glass top bar with full-width menus (Overview ·
  Make notes ▾ · Results ▾ · Smart Queue; Help on WhatsApp, Settings, account), a slim bar,
  and white cards on a light grey page. The accent is **violet `#6a3cc8`** (white on it
  6.8 : 1), so it is never confused with QBG's blue. The mark is a silver note-page with
  an "N" and a violet nib. Phone width: the menu becomes one sheet. Styles are in
  `note_studio/static/style.css` (tokens in `:root`); HTMX 2.0.10 was copied from QBG
  (`static/vendor`).
- **Pages.**
  - **Overview:** hero, Start tiles, Running now, Needs you, Note engines, Recent.
  - **Settings:**
    - the old app's sheets and sign-in, as a one-click choice that only records the
      choice (it reads counts, never token contents, and never writes the shared folder);
    - Note engines, read from each `COPIED_FROM.md`;
    - Where your work is kept;
    - About.
  - **Coming-soon pages** for New notes, Sheet automation, Runs, Practice, Check notes
    and Smart Queue (`coming_routes.py`). Each says in plain words what it will do; remove
    its entry when the real page lands.
  - The 404 and crash pages are friendly. A crash shows a reference and writes the
    traceback to `~/.note_studio/logs/studio.log`.
- **Plumbing.**
  - `app.py` is wiring only: `render`, `go` with toasts, `asset` with mtime, the
    `_same_site_only` guard and the error pages.
  - `db.py`: SQLite WAL with `settings`, `runs`, `run_items`, `run_events` and `job_queue`.
    `recover()` stops runs left running and holds the queue.
  - `launch.py`: ports 3100 to 3110. It reopens a running copy (`/api/instance` = a hash
    of the DB path) and never opens another copy's database.
  - `engine_catalog.py` appends `engines/shortnotes` to `sys.path`.
  - `old_app.py` sets the `SHEETS_BRIDGE_*` paths and the engine's own launcher defaults
    (read from the copy's `packaging/studio_launcher.py`) only once a choice is made.
- **Start:** `Start NoteCraft.bat` / `run_studio.py`, using the global Python 3.13 (no
  install). `requirements.txt` lists what a Note Studio venv would need.
- **Tests (`python -m pytest` from the project root): 26 passed.**
  - Every page and menu link returns 200 with no traceback.
  - Static files are local; 404 and crash pages work; the same-site guard works.
  - The share choice works (yes / no / invalid), and the shared folder is never written.
  - DB: WAL, settings, `recover()`.
  - Launcher port logic.
  - pyflakes; no bare `src`/`config` while `notesbot` + `sheets_bridge` load from the copy.
  - The name appears in no template.
- **Checked in a real browser** (headless Edge, 1440 px and 520 px, scratch data folder).
  Headless Edge cannot go below 504 px, so 390 px shots are cut off by the tool.
- **Gates:**
  - `compare` against the baseline: nothing lost, no original touched, 0 changed; the
    1226 new files are still only the Phase 0 UPSC test runs.
  - `drift`: 0 changes in both copies.
  - The real `~/.note_studio` was not created (the preview used a scratch folder).
- **Not reachable from the app yet:** everything behind the coming-soon pages (Phases
  2-8), sign-in, and model and category settings.

## Phase 0 — safety net, baselines, engine copies — 4 October 2026

Status: **Phase 0 done, plus the two core engine copies (shortnotes, UPSC).**
The four Phase 0 questions are still open (see the end). Nothing in `note_studio/`
exists yet; Phase 1 has not started.

### Backup and baseline

- Backup: `~/NoteStudio_backups/notes-data-20261004-025153.zip`. It holds 7286 files
  (1295 MB before compression, 1.15 GB zip) and contains secrets. Keep it on this
  computer.
- Baseline snapshot: `NoteStudio_Kit/baseline.json` (7825 files, taken before any
  test or copy).
- Gate after Phase 0 (`NoteStudio_Kit/after_phase_0.json`): `compare` shows no data
  lost and no original touched. It shows 0 changed and 1226 new data files, all made
  by the UPSC original's own test suite (see below). `drift` shows 0 changes in both
  copies.

### Test baselines (each original, inside the original, changing nothing)

Command: `python -m pytest tests -q -rfE -p no:cacheprovider` with
`PYTHONDONTWRITEBYTECODE=1`, run with the original's own `.venv`. shortnotes-core has
no `.venv`, so it used the global Python 3.13.5, which has every package except
`vercel_oidc`. QC also set `MAX_PARALLEL_PDFS=1`.

| Original | Result | Known failures (not regressions) |
|---|---|---|
| shortnotes-core | 1603 passed, 1 failed (2m47s) | `test_visual_pipeline.py::test_exact_source_label_layers_survive_generation_and_pdf_render` (glyph hashes, machine-dependent) |
| Upsc_Notes_2/upsc_Notes | 1394 passed, 6 skipped, 0 failed (4m27s) | none |
| handwritten (pw_books) | 181 passed, 0 failed (18s) | none |
| upsc_file_QC | 209 passed, 10 failed (41s) | all in `test_spelling_check.py`: `test_dropped_letter_typos_are_reported_with_the_right_word`, `test_transposed_letters_are_reported`, `test_a_capitalised_typo_of_a_word_the_notes_use_correctly_is_reported`, `test_a_capitalised_typo_with_a_word_suffix_is_reported_even_if_unique`, `test_the_row_quotes_the_page_and_the_sentence`, `test_a_document_with_a_typo_gets_a_language_row_without_any_ai`, `test_a_typo_is_not_accepted_as_a_british_spelling`, `test_a_typo_is_not_accepted_as_a_plural_of_a_dictionary_fragment`, `test_a_word_beside_an_unknown_word_is_domain_vocabulary`, `test_a_correction_nobody_writes_is_not_offered` |

**Warning: the UPSC suite writes into its project's `runs/`.** Each full run makes
about 31 run folders + zips (`run_<date>_<time>_<id>`). `test_practice_flow_runtime.py`
also writes `dmp/index.json` and `dpp/*` into the **newest real run**. The Phase 0
baseline run added 31 test runs (`runs/run_20261004_0258*`–`0301*`) and 13 files in
`runs/run_20260919_003759_c3ab3721/{dmp,dpp}`, 137 MB in total. Nothing was
overwritten, and `compare` lists them as DATA NEW. The `runs/run_20260917_1736*`
folders look like an earlier test run's leftovers too. **Run the UPSC copy's tests
with `RUNS_DIR` pointed at a temporary folder** so they never write into the copy or
anywhere else.

### Engine copies

Made with `NoteStudio_Kit/tools/copy_engine.py <engine>`. It copies byte for byte from
an allow-list, never overwrites, and writes `COPIED_FROM.md`. All 412 copied files
were verified by SHA-256 against their originals.

| Copy | Files | Notes |
|---|---|---|
| `engines/shortnotes/` | 167 (5.8 MB) | notesbot, sheets_bridge, api, equation_kit, fonts, assets, tests, scripts, docs, packaging + `web/state.js` (read by tests). The original is not a git repo |
| `engines/upsc/` | 249 (263.2 MB) | src (incl. `qbg_bridge`, which tests import), prompts, config, assets, reference_documents, third_party/ffmpeg, tests, scripts + root launchers/spec (read by tests). git `61863cd`, clean. **`data/`** (the DPP workbooks: `DPP and Infinite Practice Questions.xlsx` 55 MB, `UPSC QBG Tags.xlsx`, README) was added later the same day at the user's request with `copy_engine.py upsc --add-missing`. `src/dpp_builder.py:177` finds them in `<engine>/data/`, so DPP works from the copy with no path setting. If the bank is updated in the original later, the copy does not follow; re-copy it on purpose |

Copied tests, run from the copy with the same interpreter as the baseline (no Note
Studio venv yet):

- **shortnotes copy:** 1602 passed, 2 failed. One is the known glyph-hash test. The
  other is `test_sheets_bridge.py::test_without_the_gate_the_standalone_page_behaves_as_before`,
  which expects the sheet from the original's `.env` (`SHEETS_BRIDGE_SPREADSHEET_ID`).
  `.env` is deliberately not copied, so this is an expected environment difference.
- **upsc copy:** 1400 tests, the same count as the baseline. Without the workbooks:
  1350 passed, 49 skipped, 1 failed. With `QUESTION_BANK_PATH` / `QBG_TAGS_PATH`
  pointing at the original's `data/*.xlsx` (read in place): 1390 passed, 9 skipped,
  1 failed.
  - The remaining extra skips and the failure come from things that stay in the
    original by design: `runs/` sample lectures, the `build/` / `dist/` PyInstaller
    output, and the gitignored workbooks for `package_release`.
  - The one failure, `test_dpp_builder.py::test_a_frozen_build_finds_workbooks_beside_the_exe_at_lookup_time`,
    checks the lookup *beside the exe*, which the path override deliberately bypasses.

UPSC per-user reference state was checked and not copied. `%LOCALAPPDATA%\UPSC_Notes\reference_index`
is empty on this PC, `qc_cache` is a 10 KB cache, and `proxy_session.json` is the old
app's sign-in pass (a credential). The copy uses its own state folder from Phase 5.

### Docs found out of date (the code wins)

- The shortnotes cache key is `GENERATION_REVISION = "concise-theory-only-v10-sanskrit-hindi"`
  (`sheets_bridge/output_cache.py:18`), not `concise-theory-only-v6`.
  `QUALITY_VERSION = "concise-theory-quality-v2"` is correct. The rule is unchanged:
  never change either.
- `notesbot/format_rules/` has only `rules.json`, `README.md`,
  `foundation/mathematics.txt` and `foundation/sanskrit.txt`. There is no `neet_jee/`
  folder and no `all-subjects.txt`, so the seeded NEET-JEE pack has no rule files.
- The test counts in doc 06/08 are old. The baselines above replace them.
- The UPSC `.venv` was cloned from the handwritten project's venv
  (`pyvenv.cfg` `command=`). It works and is harmless.
- Every doc 08 UPSC entry point checked out: `pipeline.py:142/494/2228`, `config.py:217/295`,
  `languages.py:23`, `dmp/service.py:349/407`, `dmp/export.py:251`, `app.py:3059`.

### Shown to the user

- **Sheet lists.** `~/.shortnotes_bridge/sheets.json` has 6 profiles and the repo
  `sheets.json` has 5. They share only "Short Notes Automation TEST 2026-08-25" and
  "Class Notes Catalog (Concise Notes)", so there are 9 distinct sheets. Never drop one.
- **Handwritten project.** Commit `eee632a` (2026-08-11). It has 15 modified files,
  including the 3 exam prompts, and untracked `src/image_filter.py`,
  `src/style_config.py`, `equation_kit/`, `tests/test_image_filter.py` and
  `tests/test_notes_formatting.py`.

### Open (Phase 0 questions, waiting for the user)

1. Share `~/.shortnotes_bridge` with the old exe? Recommended: yes.
2. Port 3100? Recommended: yes.
3. One queue lane at a time until the model choice is per run? Recommended: yes.
4. Make `Note_Studio` a local git repo (commits only on request)? Recommended: yes.
5. A Note Studio `.venv` (Python 3.13) for Phase 1? This is an install, so it needs the
   user's go.
6. Should the 31 test-made runs and the 13 test files in the 19 Sep run be removed from
   the UPSC original? Claude does not delete in an original; the user decides.
