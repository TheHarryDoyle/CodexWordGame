# Local Reading Workspace Plan

This document is the handoff for the local file-based Reading Workspace that replaces the old Kindle-oriented routine. It is meant to be read by a future Codex thread on the computer that actually has the user's local book files.

## Goal

Build a local reading workflow that gives the useful parts of Kindle tracking without depending on Kindle automation:

- keep an inventory of local PDF, EPUB, MOBI, AZW, and AZW3 files
- remember the current file, page, chapter, section, or percent
- reopen the selected book inside Codex Study Hub at the last saved position when possible
- record reading sessions in Daily Operations
- attach typed notes, voice-note chunks, transcripts, and final recall summaries
- export polished notes to Obsidian through the existing local Gemma/LM Studio flow

The files remain on the machine that runs `web_app.py`. The repository must never commit source books, converted books, extracted full text, audio uploads, or personal absolute file indexes.

## Current Starting Point

The current `/daily` Reading card already supports:

- one section/chapter as the daily completion rule
- a typeable book dropdown populated from prior sessions and Obsidian book folders
- reading timer and monthly routine tracking
- quick notes
- browser audio upload/recording
- local transcription through `reading_notes.py` when `faster-whisper` is installed
- optional silence trimming with `ffmpeg`
- local Gemma/LM Studio recall summaries
- Markdown export to Obsidian when `CODEX_OBSIDIAN_VAULT` is configured

The current `/reading` workspace now adds a local metadata index, saved per-file positions, shelf thumbnails, a page-aware PDF reader, and inline notes around that working path. The next step should preserve both paths and add first-class EPUB reading.

## Non-Goals

- Do not automate Kindle login, scrape Kindle, or depend on the Kindle app.
- Do not build a general video player in the first pass.
- Do not send entire books to Gemma by default.
- Do not store credentials, account cookies, or personal library paths in committed files.
- Do not alter `data/progress.json`, vocabulary mastery, vocabulary accuracy, missed words, or spaced-repetition scheduling.
- Do not add another visible server or port.

## File Inventory

The first implementation should enumerate one or more configured local library roots on the Hub computer. The likely first root on the other computer is `Downloads`, but that path should be configured locally rather than committed.

Recommended configuration:

```powershell
$env:CODEX_READING_LIBRARY_DIRS = "C:\Users\Example\Downloads"
python web_app.py
```

If more roots are needed, use semicolon-separated paths on Windows:

```powershell
$env:CODEX_READING_LIBRARY_DIRS = "C:\Users\Example\Downloads;D:\Books"
python web_app.py
```

The scanner should record metadata only:

- stable local ID
- root label
- absolute path on the server machine
- display title
- file name
- extension
- MIME-ish type bucket
- file size
- modified time
- optional author/title metadata when cheaply available
- optional fingerprint based on path, size, and modified time

Avoid full-file hashing by default for large files. Add explicit duplicate detection later if it becomes useful.

## Supported Types

### First-Class Reading Types

- PDF: supported first through a Hub page-aware reader when PyMuPDF is installed. The Hub serves indexed PDFs by item ID, renders first-page shelf thumbnails, and renders one width-fit page at a time for in-app reading.
- EPUB: supported first or second. Use `ebooklib` plus HTML parsing, or a small ZIP/spine reader if that is simpler. Store the saved position as spine item plus chapter offset/percent rather than pretending EPUB has stable page numbers.
- TXT/Markdown: not scanned by default. Keep the library focused on actual book containers unless a future workflow explicitly needs local notes.

### Metadata/Conversion Types

- MOBI/AZW/AZW3: enumerate as library items. Direct Python support is weaker. Since Calibre is installed on the other computer, the best path is optional Calibre integration:
  - read metadata with Calibre tools when available
  - convert a copy to EPUB/PDF in an ignored local cache when the user chooses to read it
  - keep converted files under a Git-ignored directory such as `data/reading_cache/`
- Video/audio files: do not enumerate in the reading library. Later, metadata extraction with `ffprobe` and audio transcription can be considered as a separate module if media becomes a separate workflow.

## Reader Behavior

The Daily card's **Open site** behavior should evolve into a local **Open reader** action for this routine:

- open the Study Hub reading workspace at `/reading`
- show the shelf library, detailed metadata list, and the current/last-read item
- open indexed PDFs in the Hub reader
- default PDFs to a near-full-height width-fit page reader with a compact page/jump/save overlay and left/right page taps
- use **Notes** to start or stop voice capture without leaving the rendered page
- track the rendered current page and use **Save & close** to stop/save capture, store the page, finish the session, organize notes, and export without separate processing buttons
- show saved page state on PDF cards instead of asking for a manual locator
- update the matching active Daily Reading session's current position when the saved PDF page changes
- start or switch the existing Daily Reading timer/notes workflow to the selected item, then keep those note/audio/export controls inline below the reader
- keep opening PDFs as a reader preview when another Reading session is already active, without silently moving notes to a different book
- let the user update current page/chapter/section manually
- save progress without requiring a completed Daily session
- update the item with the last completed range when a linked Daily Reading session is finished
- keep the completion action as one completed section/chapter/range

For PDFs, the saved locator can be:

- page number
- optional page text selection or short section label
- optional percent through file

For EPUBs, the saved locator can be:

- spine index
- chapter title
- optional anchor
- percent through chapter or file

For MOBI/AZW files, the first reader implementation should either:

- show metadata and ask for conversion through Calibre, or
- open the item externally and track position manually.

Exact cross-device syncing works best inside the Hub reader. External apps may not support reliable deep links into a proprietary position.

## Notes, Transcription, And Gemma

Reuse the existing reading-note pipeline rather than building a second one.

Recommended session flow:

1. User opens a book from the library.
2. Hub starts or resumes a reading timer.
3. User taps **Notes** and reads or dictates naturally; typed notes remain an optional collapsed control.
4. Audio is saved under the existing ignored `data/reading_audio/` path. Direct browser capture uses a compact speech bitrate, and the JSON request cap includes base64 overhead for the full advertised 32 MB audio limit.
5. Voice notes are transcribed locally on the Hub computer if Whisper is installed.
6. **Save & close** records the file locator/range, stops and saves active capture, retries pending transcription, and builds an organized reading summary.
7. Obsidian export runs in the same sequence and writes to the configured vault or offers Markdown download.

The Obsidian book folder is created when the first note is actually exported, not merely when a cover is opened, so abandoned previews do not leave empty folders. Reading notes live under `2 - Source Material/Books/<Book Title>/`. PyMuPDF bookmark order and the nearest shallow bookmark title are used for sortable filenames when available; PDFs without usable bookmarks fall back to a zero-padded page prefix. Re-exporting the same session may remove that session's older stored export only when the recorded path is inside the configured vault and the filename contains the same session suffix. Unrelated legacy `CodexReading` files are never moved automatically. Export reads `5 - Templates/Main Note.md` when it is present and never modifies that template; a matching internal structure is used when it is unavailable. The template receives local date/time, a useful book-plus-range title, `Status:`, `Tags:[[Concept]]`, and references for the book, author, range, section, tracked time, and voice-note timestamps. New specific tag files are created only when missing under `3 - tags`; each new tag links upward to a suitable broad file under `4 - Indexes`. Existing names are reused case-insensitively, source notes do not link directly to broad indexes, and existing tag/index files are never modified.

The summary prompt should include:

- title/author/type metadata
- reading range
- typed notes
- transcribed voice chunks
- optional short excerpts from pages/chapters actually read

The organized output should preserve the full meaning of dictated notes while doing the learning work in the reader's preferred importance-based style:

- a short backbone explaining the central structure, importance, and larger topic
- the reader's current working understanding without pretending it is final mastery
- a relationship-first concept map rather than an unordered vocabulary list
- important details, equations, assumptions, contrasts, and warnings
- reader reactions that reveal confusion, recognition, expectation, or overload
- direct answers for questions resolved by the source or reliable labeled background
- only genuinely open questions, ordered by foundation, relationship, then technical detail
- source-confirmed correction logs that retain both the heard and corrected wording
- specific real-world/project connections, including Money Man only when genuinely relevant
- three to six higher-order recall prompts with short answers

Do not invent book facts, silently repair uncertain terminology, or mislabel ordinary curiosity as misunderstanding. The model may use reliable general background to teach a standard concept that the book excerpt only names, but it must not misattribute that explanation to the book. A question that can be answered should not be copied into the open list; a question that requires later pages should not receive a fabricated answer. Long transcripts should be chunked into compact signal-preserving extracts before final synthesis so a small local model never receives the whole recording transcript at once.

Do not send whole books to Gemma by default. If page text is included, cap it aggressively and label it as context. The user's notes and transcript should remain the main source of the recall summary.

Chunked transcription should be refined incrementally:

- first pass: manual chunks or fixed-length chunks that save reliably
- second pass: server-side silence trimming with `ffmpeg`, restarting after long interior pauses so later speech is retained, plus local-model transcript chunking
- later pass: browser-side voice activity detection if it proves reliable on the target device

Plain HTTP microphone limits still apply on phones. Localhost desktop capture and file upload are more reliable unless trusted HTTPS is added later.

## Persistence Boundaries

Use `data/study_hub.db` for reading-library records, saved positions, reading sessions, and note metadata. Continue using `data/reading_audio/` for uploaded audio. Add any generated previews, extracted snippets, or converted files only under ignored local paths.

Recommended local-only storage:

- `data/study_hub.db`: library metadata, positions, session records
- `data/reading_audio/`: original voice-note uploads
- `data/reading_cache/`: rendered previews, converted EPUB/PDF copies, extracted short snippets
- `data/reading_library_status.json`: optional scan status file

All of these should remain ignored when they contain user-specific paths or generated personal content.

`data/progress.json` must remain untouched except for normal Word Game study activity. Local reading sessions must not change vocabulary mastery, accuracy, scheduling, or missed-word state.

## Suggested Implementation Slices

Current status: slices 1-4 are implemented as a metadata scanner, `/reading` shelf/detail library surface, saved-position layer, page-aware PDF reader, PDF thumbnails, and inline reading notes. Later slices remain deferred.

1. Add a local reading-library scanner.
   - Configure roots with `CODEX_READING_LIBRARY_DIRS`.
   - Enumerate PDF, EPUB, MOBI, AZW, and AZW3 extensions only.
   - Store metadata in `study_hub.db`.
   - Show scan status and unsupported-file counts.

2. Add a `/reading` route and library UI.
   - Reuse the dark Study Hub visual language.
   - Show filters for type, title, recently opened, and unsupported/conversion-needed items.
   - Let the Daily Reading card open this route.

3. Add saved positions. **Implemented.**
   - Save current locator per file.
   - Show last opened, last completed range, and next place to resume.
   - Keep manual position editing easy because converted or external books may not have stable page numbers.

4. Add PDF reader MVP. **Implemented.**
   - Open indexed PDFs in the Hub through a local item-id-gated file endpoint.
   - Render page-aware PDF pages and shelf thumbnails when PyMuPDF is installed.
   - Default to a near-full-height width-fit page reader with a compact page/jump/save overlay plus left/right page taps.
   - Use **Notes** for voice capture while reading and **Save & close** for the complete stop/save/page/finish/transcribe/organize/export sequence.
   - Keep the PDF library card and matching active Daily Reading session aligned with the saved page.
   - Attach existing reading notes/audio/transcripts to the selected file and range and show those controls inline below the reader.

5. Add EPUB reader MVP. **Next recommended slice.**
   - Show chapter list/spine.
   - Render cleaned chapter HTML/text.
   - Save chapter and offset/percent.

6. Add optional Calibre bridge.
   - Detect Calibre commands locally.
   - Read MOBI/AZW metadata.
   - Convert a selected file into ignored `data/reading_cache/` only after explicit user action.

7. Refine summaries. **Implemented for PDFs.**
   - Completed: file/range metadata, hard-capped excerpts from only the PDF pages linked to the session, grounded question resolution, uncertainty-preserving transcript correction, long-transcript chunking, and automatic Obsidian export on finish.
   - Completed: importance-based backbone/concept-map/reaction/project/recall structure derived from the reader's I Can Study preferences.
   - Completed: actual Main Note template loading with fallback, `Tags:[[Concept]]` output, case-insensitive reuse, and create-only tag/index placeholders that preserve existing vault files.
   - Remaining: equivalent excerpt grounding after the EPUB reader exists.

## Verification Checklist

For a code implementation, verify:

- `git status` is inspected before editing.
- `data/progress.json` hash is unchanged unless the user performed normal Word Game study.
- `data/progress.json`, `data/study_hub.db`, `data/reading_audio/`, and `data/reading_cache/` remain ignored and unstaged.
- Changed Python files compile with `python -m py_compile ...`.
- Client JavaScript passes `node --check web/app.js`.
- `/daily`, `/reading`, and the existing route list render on desktop and about 390px mobile width.
- The server remains `python web_app.py` on port `8000`.
- Scanning a library records metadata only, ignores TXT/Markdown/audio/video files, and does not copy source books into Git.
- A PDF position can be saved, closed, reopened, and resumed; EPUB position saving remains part of the later EPUB reader slice.
- Finishing a reading session still creates the expected note/summary/export behavior.

## Prompt For The Other Computer

When working on the computer that has the files, start a new Codex thread in this repository and say:

> Read `README.md`, `docs/PROJECT_STATE.md`, and `docs/LOCAL_READING_WORKSPACE.md`. Inspect Git status and confirm the ignored progress files are safe. Implement only the first Local Reading Workspace slice: configurable library scanning and metadata display. Do not read, copy, convert, or commit book contents yet.

After the scanner is stable, continue one implementation slice at a time.
