# Codex Study Hub: Word Game

Codex Study Hub combines a Pygame vocabulary game with a local web application for vocabulary, math, reading, AFOQT-style practice, daily planning, and optional personal integrations.

> **Public review snapshot.** Codex Study Hub is a personally deployed study system I design and operate with AI-assisted coding tools. AI assistance was also used to audit and sanitize this copy. The source, tests, custom learning workflow, and functional intent are retained; personal runtime state and deployment-specific material remain private. See the [sanitized rendering of all 166 commits preserved behind the real private branch heads](DEVELOPMENT_HISTORY.md) and the [publication boundary](PUBLIC_REVIEW_SNAPSHOT.md).

## Understand This Project

If you want a quick picture of the system, start with the project boundary, then follow one complete learning workflow into its implementation and tests:

| Review question | Best starting point | What it lets you verify |
| --- | --- | --- |
| What is included, private, or intentionally optional? | [Public project state](docs/PROJECT_STATE.md) and [publication boundary](PUBLIC_REVIEW_SNAPSHOT.md) | The runnable public scope, persistence boundary, local-only integrations, and current validation baseline. |
| How does the browser application fit together? | [`web_app.py`](web_app.py), [`web/`](web/), and the [project map](#project-map) | The local HTTP/JSON boundary, shared browser shell, route handlers, and client-side study interfaces. |
| How are daily, Spanish, and reading workflows modeled? | [`daily_operations.py`](daily_operations.py), [Rosetta tracking](docs/ROSETTA_STONE_TRACKING.md), and [local reading workspace](docs/LOCAL_READING_WORKSPACE.md) | Timers, completion evidence, transcript review, local processing, persistence, and recovery behavior. |
| How is included practice content checked? | [Verbal Analogies audit](docs/AFOQT_VERBAL_ANALOGIES_AUDIT.md), [Word Knowledge audit](docs/AFOQT_WORD_KNOWLEDGE_AUDIT.md), and [Reading Comprehension audit](docs/AFOQT_READING_COMPREHENSION_AUDIT.md) | Original-content boundaries, balance rules, answer-key handling, timed modes, and loader rejection cases. |
| How is progress kept separate across modules? | [`hub_stats.py`](hub_stats.py), [`stats.py`](stats.py), and [`tests/`](tests/) | SQLite activity events, conservative vocabulary credit, temporary test persistence, and cross-module isolation. |
| How did the project evolve? | [Development history](DEVELOPMENT_HISTORY.md) | The complete sanitized 166-commit graph, feature branches, actual merges, and retained unmerged work. |

## Install

Use Python 3.11 or newer:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Optional voice, OCR, and connector dependencies are documented in the matching requirements and setup files.

## Run

Desktop vocabulary game:

```powershell
python main.py
```

Local Study Hub:

```powershell
python web_app.py
```

The server prints its local URL. Runtime data is local by default and is not committed.

## Included Public Features

- Vocabulary game and web study modes
- 2,195 vocabulary entries from the base and Vocabulary Builder decks
- AFOQT-style Verbal Analogies: 250 original questions
- AFOQT-style Word Knowledge generated from the included vocabulary
- AFOQT-style Reading Comprehension: original audited passages and questions
- Vocabulary Builder root practice
- Logarithm, factorization, and function-transformation practice
- Daily planning, shared activity summaries, reading workspace, and optional health integrations
- Tests for persistence, scoring, content structure, APIs, and the browser-side Rosetta session controller

## Public Snapshot Scope

The public snapshot retains the original and synthesized questions listed above and the custom learning workflow around them. Optional local-content routes remain compatible with user-supplied material and do not prevent the application from starting when that material is not configured.

No operational progress database, personal progress file, OAuth token, browser profile, reading audio cache, recovery directory, or environment file belongs in Git. The committed `data/progress.example.json` is a synthetic empty example.

## Persistence Boundary

- `data/progress.json` stores vocabulary progress when the default path is used.
- `data/study_hub.db` stores shared Study Hub activity when the default path is used.
- Environment variables can redirect both paths for tests or separate installations.
- Browser-local review cards and drafts stay in the browser.
- Tests use temporary persistence paths and do not require a real user profile.

The ignore rules cover these files and their common SQLite sidecars. Do not force-add runtime data.

## Key Routes

- `/` — Study Hub
- `/vocab` — vocabulary dashboard
- `/afoqt` — AFOQT-style practice hub
- `/afoqt/verbal-analogies` — original analogy practice
- `/afoqt/word-knowledge` — deck-generated meaning practice
- `/afoqt/reading-comprehension` — original reading practice
- `/gre` and `/certifications` — optional local-bank compatibility views
- `/math`, `/logs`, `/factorization`, `/transformations` — math practice
- `/roots` — Vocabulary Builder roots
- `/daily`, `/reading`, `/health` — planning and personal-study workspaces

## Validation

```powershell
python -m unittest discover -s tests
node --check web/app.js
node --test tests/rosetta_session_controller.test.cjs
```

## Project Map

- `web_app.py` — local HTTP server and JSON API
- `web/` — browser client
- `game.py`, `question.py`, `vocab.py`, `stats.py` — desktop vocabulary game
- `afoqt_practice.py`, `afoqt_word_knowledge.py`, `afoqt_reading.py` — included AFOQT-style practice
- `imported_practice.py` — optional local-bank loader with public-snapshot fallback
- `hub_stats.py` — SQLite activity store and diagnostics
- `daily_operations.py`, `reading_library.py`, `reading_notes.py` — daily and reading workflows
- `health_integrations.py`, `avalon_dashboard.py` — optional personal integrations
- `data/` — committed original/synthetic study content only
- `scripts/` — reproducible content builders and local setup utilities
- `tests/` — Python and JavaScript tests

The private working installation can contain additional local-only content and state. This public snapshot is intentionally narrower.

## Profiling and Performance Notes

These are local verification measurements from 2026-07-29 on Windows with CPython 3.12.13 and Node.js 24.14.0. They used the sanitized checkout and the test suites' temporary persistence paths. They are not browser-load, network, model-inference, or multi-user benchmarks.

| Operation | Local sample | Framework time | Process wall time | Result |
| --- | ---: | ---: | ---: | --- |
| Complete Python `unittest` suite | 1 | 13.037 s | 13.715 s | 280 tests passed |
| Rosetta browser-controller Node suite | 1 | 50.744 ms | 0.091 s | 5 tests passed |

The Python suite exercises persistence, scoring, content validation, HTTP routes, reading workflows, health adapters, and failure recovery. The Node suite checks that browser-tab completion is recorded exactly once and that blocked, uncertain, or failed handoffs keep a manual fallback. These timings include broad correctness work and process startup, so they should not be interpreted as endpoint latency.

The checked-in content also provides useful scale evidence, but not throughput measurements:

| Validated content | Public scale | Enforced property |
| --- | ---: | --- |
| Vocabulary | 2,195 unique entries | Word Knowledge produces one original five-choice question per loaded word |
| Verbal Analogies | 250 questions across 13 relationship families | Unique prompts and pairs, five distinct choices, balanced answer positions, and server-side answer keys |
| Reading Comprehension | 10 original passages and 50 questions | Two complete timed pools, five balanced skill families, and ten correct answers in each A-E position |

### Compute Cost and Bottlenecks

Let `V` be loaded vocabulary entries, `Q` validated practice questions, `E` stored activity events, `F` indexed reading files, and `N` the size of an uploaded or generated artifact.

| Path | Cost shape | Primary constraint |
| --- | --- | --- |
| Startup content loading | `O(V + Q)` time and retained content memory | JSON parsing plus full-bank validation and Word Knowledge generation |
| Normal study request | Usually bounded application work plus `O(response size)` serialization | SQLite reads or writes, question selection, and JSON encoding |
| Activity summaries | Grows with the matching event history, with indexes on date and module | Aggregation work and SQLite write serialization |
| Reading-library scan | `O(F)` metadata work | Filesystem access, cover rendering, and optional document conversion |
| Audio, OCR, local-model, health, and other optional connectors | Dominated by `O(N)` input handling and external or model I/O | File size, provider latency, model speed, and configured timeouts |

The server uses Python's `ThreadingHTTPServer`, which is appropriate for this personal local deployment but is not a production concurrency claim. SQLite keeps setup and recovery simple; if simultaneous writers or a much larger history become important, write contention, query plans, and restore testing matter more than the current content-bank size.

The next useful profiling step is a temporary-database benchmark that records cold startup, warm endpoint p50/p95 latency, peak memory, and database-growth effects without touching a real progress file. Optional transcription and model routes should be measured separately because they have a different cost shape from ordinary local study requests.

## Complete Sanitized Git Graph

This public-safe graph includes every commit reachable from the preserved real branch heads. Hashes and author metadata are intentionally omitted.

```text
* 2026-11-30 | Recipes: section 6f, Muse -AllowWeb (provider web search/fetch for writer jobs) (main)
* 2026-11-29 | Recipes: section 7, usage lines on every delegation call (Muse, Antigravity, second Claude account)
* 2026-11-24 | [sanitized: personal fitness-tracking feature]
* 2026-11-24 | [sanitized: personal fitness-tracking feature]
* 2026-11-24 | [sanitized: personal fitness-tracking feature]
* 2026-11-23 | [sanitized: personal fitness-tracking feature]
* 2026-11-23 | [sanitized: personal fitness-tracking feature]
* 2026-11-23 | [sanitized: personal fitness-tracking feature]
* 2026-11-23 | [sanitized: personal fitness-tracking feature]
* 2026-11-23 | [sanitized: personal fitness-tracking feature]
* 2026-11-23 | AGENTS: Root sends each acceptance to both the writer and the course integrator; integrators batch
* 2026-11-22 | AGENTS: twice-failed findings are ruled by deputy A under the standing one-bounded-repair rule
* 2026-11-22 | AGENTS: content reviewers run the reviewed acceptance sheet after a PASS; Root records READY rows (item 29)
* 2026-11-22 | AGENTS: message pointers use T3 mode auto (MESSAGE-FLOW-RULES rev 2)
* 2026-11-22 | AGENTS: rulings and verdicts are files; one pointer message, no interim messages, one voice (owner)
* 2026-11-22 | Plan: order Iron Litany Math by the proposed cross-course prerequisite map, once reviewed
* 2026-11-22 | AGENT_CLI_RECIPES: Muse wrapper warns on an untested version instead of refusing (wrapper owner, Nov 22)
* 2026-11-22 | Phone app 1.7.9 and watch app 0.2.1 sources, as installed
* 2026-11-22 | Phone app 1.7.9 installed
* 2026-11-22 | Phone app: recorder and Hear the word move from the plan to the state (1.7.9)
* 2026-11-22 | Word Game: speak words with the phone app's Android voice (window.HubSpeech, app 1.7.9) when the WebView has no speechSynthesis
* 2026-11-22 | Math lesson intro: show the Back-to-course link once (a Trigonometry bridge entry already carries its own, so the intro showed "Back to Trigonometry" twice)
* 2026-11-22 | Iron Litany: freeze diary (last 200 events + 1 s heartbeat on the device; an unclean stop shows on the next start with Copy details; last 40 events in the run report) and a calculator keypad for Math number boxes on touch screens (digits, / * + - ( ) ^ sqrt pi, ABC, Next)
* 2026-11-19 | AGENTS step 2: app base r5.5 (item 21 reviewed legacy-hash test [commit]); r5.4 builds may keep r5.4 until their next change
* 2026-11-19 | AGENTS step 8: dev_copy_course needs --courses (item 23: default registry held an older Spanish course file)
* 2026-11-19 | AGENTS step 8: SELECTOR-0122 gates the five in-place courses by copy run (--dev-copy-run), GO-NOW only as fallback
* 2026-11-19 | Plan: freeze item gets a breadcrumb log design (owner)
* 2026-11-18 | Plan: Iron Litany phone freeze during a network drop (after the reset)
* 2026-11-18 | Plan: Hub 28 s stalls need a slow-request journal to diagnose
* 2026-11-18 | Iron Litany: re-read the score only on a real shrine result, one read at a time (every chess move and review re-read the 600 KB score: ~110 requests in 10 minutes on Nov 19, the Hub lag)
* 2026-11-18 | Iron Litany: restore the Math Next-question press (lost in [commit], which made a same-course Math shrine throw before its panel opened); it now moves on whenever a shrine opens on an answered problem; plan items for a math keypad and the /api/score storm
* 2026-11-18 | Iron Litany: Hear the word uses the phone app's Android voice (window.HubSpeech) when the app provides it; plan item updated for the app side
* 2026-11-18 | Iron Litany: the auto-started Chess game is always Untimed, so an unplayed game never times out (and with no move it earns no rating or credit)
* 2026-11-18 | Iron Litany: a new Chess shrine presses the Chess page's own Start new game when no game is in progress (e.g. after checkmate), so a fresh game is ready
* 2026-11-18 | Iron Litany Reading: one-row top bar like a book app (page arrows, Rec, Aa, ...); Aa holds view, text size, spacing, page zoom and Light (Auto: light 7 am to 7 pm, dark otherwise; Dark; Light); ... holds Step away, Scratch pad, Ask ChatGPT, phone recorder, Finish and help
* 2026-11-18 | Iron Litany Reading: Text view keeps pictures and tables in place (cut from the page image, full width, tap for 2x); code keeps its lines, side boxes get a frame. Server: ReadingPdfRenderer.page_layout (images + clustered drawings with their short labels; prose sidebars stay text), returned as "layout" by the read-only pdf-text route
* 2026-11-18 | Iron Litany Reading: Text view gets book-app controls (A- / % / A+ in 10% steps, Spacing 1-4), both remembered; pictures stay in the page view
* 2026-11-18 | Iron Litany: an error inside one frame no longer stops the game loop (the picture froze on the owner's phone); the error goes into the run report (perf.err/errs), and focus/pageshow restart the loop
* 2026-11-18 | Iron Litany Reading: Text view shows the PDF page's words in large text that wraps to the screen (Zoom scales it); new read-only GET /api/reading/pdf-text/<item>/<page> using the existing extract_text_range, with a test
* 2026-11-18 | AGENTS step 2: app base r5.4 (LA03 labels plus regenerated math source cache); r5.3 withdrawn
* 2026-11-18 | Plan: desktop voice uses the owner's own ChatGPT browser plugin; the phone button is what matters
* 2026-11-18 | ChatGPT voice extension 0.2.0: never sends; presses Start Voice, then fills the box
* 2026-11-18 | Iron Litany: Ask ChatGPT goes straight into voice (phone: new empty chat; computer: Chrome extension)
* 2026-11-18 | Iron Litany: Ask ChatGPT button on Reading and Math shrines
* 2026-11-18 | AGENTS step 2: back to r5.2 for builds; r5.3 has a stale math source cache, r5.4 coming
* 2026-11-18 | AGENTS step 2: app base r5.3 (LA03 label fix) for builds; r5.3-muse-staging for Muse jobs
* 2026-11-18 | [sanitized: personal fitness-tracking feature]
* 2026-11-10 | [sanitized: personal fitness-tracking feature]
* 2026-11-18 | Iron Litany: the Lesson button returns as a re-read the owner presses (never a pop-up); it reads teaching_sections (rule + example) as well as intro/worked_example, shows only when there is text, and Back to the problem leaves the page untouched
* 2026-11-18 | Iron Litany: Enlarge graph on the Math page's point-placing graphs (full screen, 1x to 3x, Point picker in the bar); taps still go to the page's own handlers
* 2026-11-17 | Iron Litany: the Math Next question press is tied to the exact answered problem (kept on the Math page's window, so a reload clears it), only clicks the button wired to MathAdaptive.nextPractice, once
* 2026-11-17 | Iron Litany: after a Math answer, the next Math shrine on the same course presses the page's own Next question, so it opens on a new question instead of the answered one
* 2026-11-17 | Iron Litany Reading: Next on the page you are reading finishes it even when nothing is recording (phone mic will not open), and still keeps the book's place
* 2026-11-17 | Iron Litany Reading: two-finger pinch zooms the book page (up to 4x, around the fingers); a tap right after a pinch does not turn the page
* 2026-11-17 | Iron Litany Reading: dark page (white text on black, on by default, remembered) with a Light page button; plan item for the phone app's recorder
* 2026-11-17 | Iron Litany Reading: Zoom steps 1x, 1.5x, 2x and is remembered on the device, so every page opens at the chosen size
* 2026-11-17 | Iron Litany: on every page opened in a shrine (Math, Reading, Chess, Security+), empty question blocks take no room, so the page sits right under the title line
* 2026-11-17 | Iron Litany: Hear the word says when the app has no voice (phone app WebView) instead of failing silently; plan item for a phone-app speech bridge
* 2026-11-17 | Iron Litany scratch pad: Undo button and Ctrl+Z take back the last stroke, dot or Clear (30 steps)
* 2026-11-17 | Iron Litany scratch pad: a tap leaves a dot (or erases one), as in a notes app
* 2026-11-17 | Project plan: voice talk-through options (Ask ChatGPT button, MCP connector, paid realtime vs local hybrid, with cost estimates)
* 2026-11-17 | Iron Litany: drop the game's own lesson box (the Math page now shows each lesson's intro itself; the box doubled it and was empty for some steps); plan item for the doubled Back to Trigonometry link
* 2026-11-17 | Project plan: phone keyboard follows the answer type (number pad for numeric fields)
* 2026-11-17 | AGENTS step 2: app base r5.2 (pinned Back row) for builds; r5.2-muse-staging for Muse jobs
* 2026-11-17 | AGENTS step 7: notices go to the lane's own deputy (A Sol / B Astra, listed in T3-LANE-THREADS.md)
* 2026-11-17 | AGENTS step 7: T3 lanes and drivers send notices straight to the stand-in's deputy (owner); deputy escalates
* 2026-11-17 | AGENTS step 2: Muse jobs stage the base from app-[commit]-r5.1-muse-staging (no personal_reports/assets); builds keep r5.1
* 2026-11-17 | AGENTS step 2: stage the app base for Muse from INCLUDE minus personal_reports/assets; never copy-then-delete
* 2026-11-17 | AGENTS step 7: a format refusal sent nothing, so fix the named line and send once more
* 2026-11-17 | AGENTS: in T3 full-access threads, running the pinned runtime/Muse/sender directly is the supported route; require_escalated is for Codex-app chats
* 2026-11-17 | AGENTS step 4: one --to per call; split mixed reviewed lists per root; app files go where TREE-COPY reads
* 2026-11-17 | AGENTS step 3: Muse run records live in runs/<run-id>, not the work folder
* 2026-11-17 | AGENTS step 4: place_reviewed lives in fable/global-runtime/tools, not the repo root
* 2026-11-17 | AGENTS step 2: no .claude inside Muse job folders; worktree destinations go relative to the worktree and use --to
* 2026-11-17 | AGENTS step 8: round command shape (course only in --jobs) and the shared attempt ledger number
* 2026-11-17 | AGENTS step 2: HASHES.txt paths are relative to the place --from folder (Calculus out/place/ prefix refusal)
* 2026-11-17 | AGENTS: SELECTOR-0120 live - counted rounds need no GO-NOW (owner), two dev runs at once; five ungated courses keep GO-NOW
* 2026-11-17 | [sanitized: personal report delivery]
* 2026-11-17 | AGENTS: step 2 points to tools/base_diff.py to list the base files a course changed
* 2026-11-16 | AGENTS: end-turn-after-notice is for Codex lanes only; Claude drivers get replies without steering (owner)
* 2026-11-16 | AGENTS: course-work section replaced with Audit God's edit , word for word (owner)
* 2026-11-16 | AGENTS: drivers also end their turn after sending a problem to the stand-in (owner)
* 2026-11-16 | AGENTS: step 4 exit codes match place_reviewed.py after its review fixes
* 2026-11-16 | AGENTS: every integration step points to the file that explains its tool; step 4 uses the shared place_reviewed.py
* 2026-11-16 | AGENTS: step 7, after sending a notice the lane ends its turn so the reply needs no steering (owner)
* 2026-11-16 | Iron Litany Reading: the book page fits its printed text to the screen (margins measured and cut), Zoom doubles that, and the controls shrink on phones so the page sits higher; sideways phones hide the instruction line
* 2026-11-16 | AGENTS: 15 Codex lanes (dedicated ML/AI integration lane)
* 2026-11-16 | AGENTS: step 2, a base file the course changes leaves spec 1 and its reviewed copy goes in spec 2
* 2026-11-16 | AGENTS: step 2 base path is the full path (short form fails TREE_COPY_SOURCE_MISSING)
* 2026-11-16 | AGENTS: the 8 steps run through per-call approval; the sandbox cannot see the pinned Python
* 2026-11-16 | AGENTS: a passing build on an older base stays countable; r5 composition is for the next integration
* 2026-11-16 | AGENTS: step 7 spells out how a lane messages the stand-in (Notify-StandIn.ps1, per-call approval, stop on failure)
* 2026-11-16 | AGENTS: lanes run the Claude notice sender through per-call approval; a failed send needs no debugging
* 2026-11-16 | [sanitized: personal fitness-tracking feature]
* 2026-11-16 | [sanitized: personal fitness-tracking feature]
* 2026-11-16 | AGENTS: integration as 8 numbered steps with exact commands (owner)
* 2026-11-16 | AGENTS: point lanes at the shared integration guide, kept current with tool changes
* 2026-11-16 | Iron Litany: Math shrines ask the five base courses (Geometry, Algebra 2, Precalculus, Trigonometry, Linear Algebra) at equal share; courses still being built stay out
* 2026-11-16 | Revert "Iron Litany: Math shrines ask Geometry and Linear Algebra only (equal share); Algebra 2, Precalculus and Trig stay off"
* 2026-11-16 | Iron Litany: Math shrines ask Geometry and Linear Algebra only (equal share); Algebra 2, Precalculus and Trig stay off
* 2026-11-16 | AGENTS: restore the owner's "Luna runs Muse; Muse does the work" in full
* 2026-11-16 | AGENTS: the owner's standing approval for counted rounds on stand-in GO-NOW
* 2026-11-16 | AGENTS: stand-in posts straight into course chats (Send-LaneRelay.ps1); no Luna hop
* 2026-11-16 | AGENTS: replace dated sections with one current rule set (owner)
* 2026-11-16 | Plan: comparer should record timings and match rows by name
* 2026-11-16 | Plan: app base r5 adds the DB schema file
* 2026-11-16 | Plan: app base r4 passes the Muse input guard
* 2026-11-16 | [sanitized: personal report delivery]
* 2026-11-16 | State and plan: selector 0118 live (fifth window run)
* 2026-11-16 | Plan: shared Chrome profile root too deep (0xCE warnings)
* 2026-11-16 | Plan: 0118 try 4 result; acceptance to use fixtures, not lane folders
* 2026-11-16 | Plan: app base r2 keeps the startup report pictures
* 2026-11-16 | Plan: shared app base published for course-owned sources
* 2026-11-16 | Plan: 0118 try 3 result; personal_reports assets in Muse staging
* 2026-11-16 | Plan: Hasbrouck cleared, #42 FT01/FT05 released
* 2026-11-16 | Plan: stale course-owned app sources (DE, OPT)
* 2026-11-16 | Plan: 0118 piece 1 window results (disk dip, one acceptance row)
* 2026-11-16 | Plan: shared render probe needs targeted IDs and expected text
* 2026-11-16 | Plan: log Muse guard quote false positive and leftover-process stalls
* 2026-11-16 | Plan: counted receive vs dev-run mutex race (Spanish 287)
| * 2026-11-22 | Phone app 1.7.9: HubSpeech bridge so Hear the word speaks in the app (claude/stoic-perlman-cdc12a)
| * 2026-11-18 | Phone app 1.7.8: Reading recorder works in the app (MODIFY_AUDIO_SETTINGS; capture opens a recorder chooser)
| * 2026-11-10 | Phone app 1.7.7: Chrome and YouTube trackers sample on their own thread (ANR fix)
| * 2026-11-10 | Phone app: pause the hidden WebView, recover a dead page renderer, one Hub screen (singleTask)
| * 2026-11-10 | [sanitized: personal fitness-tracking feature]
| * 2026-11-09 | [sanitized: personal fitness-tracking feature]
| * 2026-11-08 | Phone app: Iron Litany full screen with Back to pause; Hub-only microphone for Reading voice notes
| * 2026-11-07 | Record the HTTPS Hub address for the phone app
| * 2026-11-07 | Hub screen loads the Hub's local HTTPS address, trusting the Hub's local CA
| * 2026-11-07 | [sanitized: personal fitness-tracking feature]
| * 2026-11-07 | [sanitized: personal fitness-tracking feature]
| * 2026-11-07 | Phone report: 1.7.1 installed, top bar gap confirmed fixed on the phone
| * 2026-11-07 | Hub screen: stop the WebView adding a second status-bar gap
| * 2026-11-07 | Phone report: 1.7.0 installed; read-only post-install check
| * 2026-11-07 | Phone report: add the Math practice sticky-header overlap
| * 2026-11-07 | One phone app: the Android app opens on Study Hub; drop the PWA
| * 2026-11-07 | Phone app report: install by copy, the Hub checkout has uncommitted live edits
| * 2026-11-07 | Make Study Hub installable on the owner's phone; add a phone-size test
| | * 2026-11-16 | Verify EA source membership across all families (codex/ea-qualified-batch-20261115)
| | * 2026-11-16 | Speed EA registry verification on source changes
| | * 2026-11-16 | Refresh EA 0117 source cache pins
| | * 2026-11-16 | Integrate EA qualified batch 0117
| | * 2026-11-15 | Bind EA integration copy to released grader and saved-work compatibility
| | * 2026-11-15 | Stage reviewed EA source composition for owned integration checks
| | | * 2026-11-16 | Integrate F002 held notice refetch check (codex/ra-f004-f008-0112-20261114)
| | | * 2026-11-16 | Narrow F002 cross-family diagnostic check
| | | * 2026-11-16 | Add sanitized F002 readiness diagnostics
| | | * 2026-11-16 | Capture RA joint navigation diagnostics
| | | * 2026-11-16 | Add Real Analysis F002 notice sweep
| | | * 2026-11-16 | Correct Real Analysis browser scope expectations
| | | * 2026-11-16 | Resolve Playwright from pinned runtime in RA browser driver
| | | * 2026-11-16 | Show exact-value notice for selected F002 diagnostics
| | | * 2026-11-15 | Correct Real Analysis readiness metadata, pinned Node checks, and cleanup accounting
| | | * 2026-11-14 | Integrate reviewed Real Analysis F004 through F017 on owned v45 copy
| | | * 2026-11-14 | Restore reviewed F003 R5 browser sources
| | | * 2026-11-14 | Receive reviewed F002 F003 source overlay (codex/ra-f003-v45-20261113)
| | |/  
| | | * 2026-11-16 | Reconcile Market Microstructure app include allocation (codex/market42-codex-integration-20261116)
| | | * 2026-11-16 | Add FT01 and FT05 to Market Microstructure candidate
| | | * 2026-11-16 | Correct Market Microstructure source size evidence
| | | * 2026-11-16 | Integrate accepted Market Microstructure FT lessons
| | | * 2026-11-16 | Align Market Microstructure include list with selector 0117
| | | * 2026-11-16 | Integrate Market Microstructure lessons MM26-MM39
| |_|/  
|/| |   
* | | 2026-11-16 | Plan: graph builder reads Optimization map via pointer
* | | 2026-11-16 | AGENTS: Luna runs Muse, Muse does the work (owner)
* | | 2026-11-16 | AGENTS: DE-first gate lifted
* | | 2026-11-16 | AGENTS: all 14 lanes resumed on Codex (lifts Nov 15 stop)
* | | 2026-11-15 | AGENTS: Claude drivers keep content work and report to Audit God; Codex integrates
* | | 2026-11-15 | AGENTS: lanes back to Codex; contact stand-in only when blocked (owner)
* | | 2026-11-15 | Plan: 0118 course files (LA Ready59, Optimization All60)
* | | 2026-11-15 | Plan: Muse from a real Codex session works
* | | 2026-11-15 | Docs: Muse speed release (admit on start-done, verify in own session)
* | | 2026-11-15 | Plan: DE tests read a deleted worktree path
* | | 2026-11-15 | Plan: 0 open wrong answers (NLA F016 closed)
| | | * 2026-11-16 | Integrate DE v3 READY packet (codex/de-wording-integration-0117-20261116)
| |_|/  
|/| |   
* | | 2026-11-15 | Plan: Optimization global-runtime build is stale (Q01-only)
* | | 2026-11-15 | Docs: Muse admission pace 10 s while the owner is at the PC
* | | 2026-11-15 | AGENTS: Nov 16 - Codex clerical, Claude thinking; desk before integration only for saved progress/credit
* | | 2026-11-15 | Plan: guard hardening held; Muse treated like Grok (owner)
* | | 2026-11-15 | Plan: guard hardening is the last guard change (owner)
* | | 2026-11-15 | Plan: SI counted round 286 PASS
* | | 2026-11-15 | Plan: F040 intro kept; #25 Markov families continue from it
* | | 2026-11-15 | Plan: sandbox-off Muse live
* | | 2026-11-15 | Docs: Muse sandbox-off release (live 03:17Z Nov 16)
* | | 2026-11-15 | Plan: guard tightening after sandbox-off (Mythos review)
* | | 2026-11-15 | State: selector 0117 accepted and live; 0116 accepted
* | | 2026-11-15 | Plan: long-term topic-based learning direction
* | | 2026-11-15 | Plan: the expandable list is Suggested checks (same-lesson facets)
* | | 2026-11-15 | Plan: analysis-depth audit result and build order
* | | 2026-11-15 | Plan: global prerequisite graph built; accuracy 85%
* | | 2026-11-15 | Plan: ML slice 1 ready to integrate; v0 vs lane comparison
* | | 2026-11-15 | Plan: linking timing; analysis-depth audit
* | | 2026-11-15 | Plan: linking audit result and fix order
* | | 2026-11-15 | Plan: prerequisite linking audit, backfill pass and site behaviour
* | | 2026-11-15 | Plan: ML slice 1 started with the stand-in's v0 process
* | | 2026-11-15 | Plan: class-C coverage drafts done; drivers review and build
* | | 2026-11-15 | Plan: fix source-download timestamp
* | | 2026-11-15 | Plan: class-E free sources downloaded (#42, DE, Probability, Optimization)
* | | 2026-11-15 | Plan: new-course intake (5 accepted) and #42 coverage; class-E sources started
* | | 2026-11-15 | Plan: coverage decisions made (max coverage, no overlap); builds started
* | | 2026-11-15 | Plan: coverage verified across 14 courses; decisions listed for the owner
* | | 2026-11-15 | Plan: coverage-gap verification by Sonnet started
* | | 2026-11-15 | Plan: content issues lists complete (2 open wrong answers, NLA F016)
* | | 2026-11-15 | Plan: blind-solve for RA and SI; grader "too many digits" UX
* | | 2026-11-15 | Plan: staged return to Codex on Luna; content issues list started
* | | 2026-11-15 | Plan: finish 0117 now with SI's course file; width isolation to 0118 (owner)
* | | 2026-11-15 | Docs: Muse light-wait live (client [commit], Wait-MuseJobs [commit]), 00:20Z Nov 16
* | | 2026-11-15 | Plan: Spanish text may use Muse, voice never (the owner's refinement)
* | | 2026-11-15 | AGENTS.md: Haiku trial day (Muse author and review, Haiku plugs in, grading via a Sonnet review)
* | | 2026-11-15 | State: T3 trial done (sandbox is the Muse bottleneck)
* | | 2026-11-15 | Plan: T3 phase 2 parked (sandbox-off wrapper is about as fast)
* | | 2026-11-15 | Plan: Muse sandbox off (owner), Spanish off Muse
* | | 2026-11-15 | Plan: models switched back after the Fable reset
* | | 2026-11-15 | Plan: T3 trial result (sandboxed Muse shell is the bottleneck)
* | | 2026-11-15 | Plan: Mythos end-of-day state for 0117 and the pile-up findings
* | | 2026-11-15 | Plan: T3 Code trial (phase 1 running, phase 2 orchestrator test)
* | | 2026-11-15 | Plan/state: AGENTS.md trim done
* | | 2026-11-15 | AGENTS.md trimmed to the rules in force (the owner's 8 answers, Nov 15); old version kept in docs/
* | | 2026-11-15 | Plan: course coverage check started by the 14 drivers
* | | 2026-11-15 | Add docs/PROJECT_PLAN.md for to-dos; PROJECT_STATE keeps changes made (owner)
* | | 2026-11-15 | Project state: plan a per-course coverage check against strong programs (owner)
* | | 2026-11-15 | Project state: Nov 15 evening (four lanes, Muse drivers, 0115 accepted, 0116 window, process pile-up to-do)
* | | 2026-11-15 | Docs: Muse verify-timeout fix live (core [commit], 19:51:58Z Nov 15)
| | | * 2026-11-16 | Sync SED candidate registry for C19 C20 (sed-pfc-spec)
| | | * 2026-11-16 | Add SED C19 C20 manual registry
| | | * 2026-11-16 | Include reviewed SED read-only worker policy fix
| | | * 2026-11-16 | Integrate reviewed F16 shared grader compatibility
| | | * 2026-11-15 | Integrate accepted SED source units and selected runtime binding
| | | * 2026-11-14 | Bind reviewed SED browser flow to accepted Chrome 0112
| | | * 2026-11-14 | Integrate reviewed SED manual overlay and browser flow
| | | * 2026-11-14 | Add reviewed SED F19 F20 and F21 manual practice delivery
| | | * 2026-11-13 | SED PFC/SPEC qualified packet inputs
| | | * 2026-11-13 | SED PFC/SPEC PREP06 work inputs
| | | * 2026-11-13 | SED PFC/SPEC app-root module paths
| | | * 2026-11-13 | SED PFC/SPEC PREP06
| | |/  
| | | * 2026-11-16 | Fix V06 response method IDs (codex/virt-v04-reviewed-current)
| | | * 2026-11-15 | fix(virtualization): serialize V04 oneOf answers under the branch read
| | | * 2026-11-15 | fix(virtualization): save V06 yes/no answers as booleans
| | | * 2026-11-15 | chore(virtualization): match released diagram browser prerequisite
| | | * 2026-11-15 | fix(virtualization): clarify V08 public response instructions
| | | * 2026-11-15 | chore(virtualization): adopt coherent [commit] shared release unit
| | | * 2026-11-15 | fix(virtualization): receive reviewed V07 status and V08 blind glue
| | | * 2026-11-15 | chore(virtualization): adopt released shared grader [commit]
| | | * 2026-11-15 | fix(virtualization): route V07 oversized requests to its refusal
| | | * 2026-11-15 | Virtualization V04: apply reviewed R7 consumer files
| | | * 2026-11-14 | Virtualization: integrate reviewed V08 consumer (codex/virt-v08-reviewed)
| | | * 2026-11-14 | Add independently reviewed V07 core consumer sources (codex/virt-v07-reviewed)
| | | * 2026-11-14 | Add V06 core consumer sources (codex/virt-v06-reviewed)
| | | * 2026-11-14 | Virtualization reviewed V03 CSS with V05 core source (codex/virt-reviewed-combined)
| | | * 2026-11-13 | Virtualization V05 reviewed core source (codex/virt-v05-reviewed)
| | | * 2026-11-13 | Carry Virtualization source; pending runtime acceptance (codex/virtualization-v45-carry-20261113)
| | |/  
| | | * 2026-11-16 | Integrate reviewed OS Foundations batch 19 (codex/os-c07-native-v45)
| | | * 2026-11-15 | Integrate independently reviewed OS-C07 source and app
| | |/  
| | | * 2026-11-15 | Math grading: a plainly nonzero numeric difference is wrong without simplify (grader-simplify-precheck)
| |_|/  
|/| |   
* | | 2026-11-15 | Docs: Muse live core identity [commit] and Close-MuseRun [commit]
* | | 2026-11-15 | Docs: Muse failed-command output kept whole (core [commit], live 14:58 UTC Nov 15)
* | | 2026-11-15 | Project state: grader fix and saved-work batch live on the Hub
* | |   2026-11-15 | Merge release-batch-20261115: grader tolerance boundary fix, EA F041 hook, Optimization/DE/NLA saved-work identity and pin reduction (codex/market42-ui183-grader18b92-20261115)
|\ \ \  
| * | | 2026-11-15 | Decouple NLA saved work from shared runtime pins
| * | | 2026-11-15 | Fix differential equations tolerance boundary comparison
| * | | 2026-11-15 | Optimization: preserve installed Q01 wire compatibility
| * | | 2026-11-15 | Release batch: tolerance fix and EA F041 hook on the stable-identity base
| * | | 2026-11-14 | Preserve DE saved work across implementation changes
| * | | 2026-11-14 | Optimization: separate content identity from code pins
* | | | 2026-11-15 | Docs: Muse job runner live (section 6.0 and 6c), swapped 13:06 UTC Nov 15
* | | | 2026-11-15 | Project state: Muse runner re-staged and ready for the morning swap
* | | | 2026-11-14 | Project state: render first-navigation was a load spell, not a 0114 fault
|/ / /  
* | | 2026-11-14 | Project state: render first-navigation regression diagnosed, narrow fix selector next
* | | 2026-11-14 | Project state: stutter report (Codex app desktop pile-up), remedy is a Codex app restart
* | | 2026-11-14 | Project state: render first-navigation issue, EA F041 hook joins the release batch
* | | 2026-11-14 | Project state: plan a shared warm-model grading service for the website (owner)
* | | 2026-11-14 | Project state: Chrome for Testing folder locked read-only, browser check passes
* | | 2026-11-14 | Project state: selector 0114 accepted and live (Chrome for Testing)
* | | 2026-11-14 | Project state: DE saved-version commit joins the release batch
* | | 2026-11-14 | Project state: Optimization source-identity commit queued for the next release batch
* | | 2026-11-14 | Project state: 0115 scope adds lane course files and packet self-check fixes
* | | 2026-11-14 | Project state: stand-in's shared course tooling plan and the state of each change (Nov 15)
| | | * 2026-11-15 | Adopt released shared grader and compatibility bundle from18b92c06d (codex/si-grader-18b92-20261115)
| | | * 2026-11-14 | Regenerate owned v45 math cache for reviewed numeric literal fix (codex/si-source-next-v45-20261112)
| | | * 2026-11-14 | Numeric literal bound: restore scripts/v45_release_files.json to main (it records what v45 shipped; rewriting it to this branch's hashes was wrong, per the Mythos re-check)
| | | * 2026-11-14 | Numeric literal bound: drop the two comment lines (keeps LA06's line-numbered patch applying) and refresh every pin of the grader
| | | * 2026-11-14 | Math grading: written numeric literals up to 24 characters (was 16), so full-precision calculator answers are graded by their field's tolerance
| | | * 2026-11-14 | Add reviewed SI precision wording packet
| | | * 2026-11-13 | Apply reviewed SI F006 H01 selector correction
| | | * 2026-11-13 | Integrate reviewed SI F006 observation-event packet
| | | * 2026-11-13 | SI: validate v45 readiness receipt metadata
| | | * 2026-11-12 | SI: bind v45 fixture helper in harness
| | | * 2026-11-12 | Preserve SI upgrade state and provide compatible rollback
| | | * 2026-11-12 | Use owned inherited-ACL directories for SI synthetic tests
| | | * 2026-11-12 | Add received Statistical Inference source supplement on v45
| | |/  
| | | * 2026-11-15 | Integrate reviewed OS-C06 Sv39 packet into owned v45 app (codex/os-c06-native-v45)
| | |/  
| | | * 2026-11-15 | Decouple NLA saved work from shared runtime pins (codex/nla-pin-state-main-20261115)
| |_|/  
|/| |   
| | | * 2026-11-15 | Optimization: preserve installed Q01 wire compatibility (codex/optimization-source-identity-stability-20261115)
| | | * 2026-11-14 | Optimization: separate content identity from code pins
| |_|/  
|/| |   
* | | 2026-11-14 | Docs: Muse section 6 for wrapper [commit] (hardening): MUSE_VERSION_NOT_TESTED and the tested-versions list, guard_file_at_end, outside-path-only counter, Close-MuseRun link handling (codex/probability-pin-state-20261114)
| | | * 2026-11-15 | Fix differential equations tolerance boundary comparison (codex/de-tolerance-copy-20261115)
| | | * 2026-11-14 | Preserve DE saved work across implementation changes (codex/de-saved-version-compat-20261115)
| |_|/  
|/| |   
* | |   2026-11-14 | Merge numeric-literal-24: written numeric literals up to 24 characters, every grader pin refreshed (Mythos reviewed and re-checked)
|\ \ \  
| * | | 2026-11-14 | Numeric literal bound: restore scripts/v45_release_files.json to main (it records what v45 shipped; rewriting it to this branch's hashes was wrong, per the Mythos re-check)
| * | | 2026-11-14 | Numeric literal bound: drop the two comment lines (keeps LA06's line-numbered patch applying) and refresh every pin of the grader
| * | | 2026-11-14 | Math grading: written numeric literals up to 24 characters (was 16), so full-precision calculator answers are graded by their field's tolerance
|/ / /  
* | | 2026-11-14 | Docs: Muse section 6 for wrapper [commit] (security release from the Mythos review): outside-access counter, links left out of git, verify text hash and inputs_changed, deny_gaps warning, kill-on-close job object, DNS known issue
* | | 2026-11-14 | Docs: Muse section 6 for wrapper [commit]: machine-wide budget of 30 jobs with a queue, list-or-string RequireFile, give the command again only when cut off, there_when_the_job_ended, no-WMI and priority notes, stand-in load test
* | | 2026-11-14 | Docs: section 6.0 completed by the wrapper owner: $m defined, -New for a retry, unreadable_paths, verify.ran false and caller-lease outcomes, full close-out call, never change ACLs a job left
* | | 2026-11-14 | Docs: section 6.0, the short Muse recipe (stage, brief lines, launch, wait, read, by outcome, revise, never), for wrapper [commit]
* | | 2026-11-14 | Docs: Muse section 6 for wrapper [commit]: path text in python -c runs, long verify read to its end, tempfile folders listed not fatal, Close-MuseRun close-out, python/node by name, FAILED-COMMANDS.json
* | | 2026-11-14 | Docs: Muse section 6 for wrapper [commit]: failed_required_json, empty leftovers removed on resume, long AddInput paths
* | | 2026-11-14 | Docs: Muse section 6 for wrapper [commit]: a finished job's command starts nothing; -New to run again; file-based VerifyCommand
* | | 2026-11-14 | Iron Litany: The Duel, a fighting game mode (built on Muse, checked here), linked from the start screen
* | | 2026-11-14 | Docs: Muse section 6 for wrapper [commit]: same command reattaches, 10-minute caller lease, progress lines
* | | 2026-11-14 | Docs: section 5c, the input guard treats a staged file holding exactly 0 as an empty value (guard [commit])
* | | 2026-11-14 | Docs: Muse section 6 for wrapper [commit]: git outside the work folder, verify inside the sandbox
* | | 2026-11-14 | Iron Litany: The Pit, a bouncing-ball lane mode (built on Muse, checked here), linked from the start screen
* | | 2026-11-14 | [sanitized: personal fitness-tracking feature]
* | | 2026-11-13 | [sanitized: personal fitness-tracking feature]
* | | 2026-11-13 | [sanitized: personal fitness-tracking feature]
* | | 2026-11-13 | Docs: Muse section 6: Wait-MuseJob.ps1 picks up a detached job after its caller was cut off
* | | 2026-11-13 | Docs: Muse section 6 for wrapper [commit]: detached start under Codex, Node, two walls
* | | 2026-11-13 | Docs: Muse section 6 for wrapper [commit]: how to start the wrapper, -RequireFile names split at commas
* | | 2026-11-13 | Docs: Muse section 6 for wrapper [commit]: the after-check takes a path only where a result states one
* | | 2026-11-13 | Docs: Muse section 6 for wrapper [commit] and guard [commit]: job home per work folder, cleanup by the wrapper
* | | 2026-11-13 | Docs: Muse section 6 for wrapper [commit]; the sign-in folder's growing access list; the shared state file
* | | 2026-11-13 | Docs: Muse section 6 for wrapper [commit]: price on every run, -AddInput, close-out, grading, parallel jobs
* | | 2026-11-13 | Docs: Muse section 6 for guard [commit] and wrapper [commit]; default model, two soft denials, hook table
* | | 2026-11-13 | Docs: section 6, Muse Code CLI through Invoke-MuseJob.ps1 (staged packets only)
* | | 2026-11-13 | Docs: Grok wrapper writes MODEL-ENDED.json when the model process ends; 117 guard cases
* | | 2026-11-13 | [sanitized: personal fitness-tracking feature]
* | | 2026-11-13 | [sanitized: personal fitness-tracking feature]
* | | 2026-11-13 | Docs: Close-GrokRun.ps1 closes out a Grok run cut off without a result; 115 guard cases
* | | 2026-11-13 | Docs: Grok wrapper refuses an allow entry that starts an agent CLI, a notice script or a bare shell; 108 guard cases
* | | 2026-11-13 | Docs: a Grok job must not start another agent CLI or a notice script; job-home handling; 98 guard cases
* | | 2026-11-13 | [sanitized: personal fitness-tracking feature]
* | | 2026-11-13 | Docs: Grok input guard does not count an empty value as a copy; 92 guard cases
* | |   2026-11-13 | Merge wire-answer-display-20261113: student_answer uses display_answer_text, trig snapshot re-pinned
|\ \ \  
| * | | 2026-11-13 | Math: wire display_answer_text into student_answer with a coordinated trig snapshot re-pin (wire-answer-display-20261113)
|/ / /  
* | |   2026-11-13 | Merge fix-trig-pin-20261113: keep math_adaptive.py on its snapshot pin for v46 (codex/market42-v46-integration)
|\ \ \  
| * | | 2026-11-13 | Math: restore math_adaptive.py to its snapshot-pinned bytes (v46 boot check)
|/ / /  
* | |   2026-11-13 | Merge answer-display-20261113: nested answer display without changing the pinned grader
|\ \ \  
| * | | 2026-11-13 | Math: show nested answers (LA06 vectors) without changing the pinned grader
* | | | 2026-11-13 | Docs: a Grok job's required file may be written by a command; 87 guard cases
|/ / /  
* | | 2026-11-13 | Docs: Grok wrapper records what a verify command wrote, and the grade applies it; 86 guard cases
* | |   2026-11-13 | Merge la06-generic-controls-20261113: six structured answer controls for LA06
|\ \ \  
| * | | 2026-11-13 | Math client: six structured answer controls for LA06 (coefficients, basis, certificate and more)
|/ / /  
* | | 2026-11-13 | Docs: never name a variable $input in a Grok wrapper launch command
* | | 2026-11-13 | Docs: Grok wrapper refuses a git worktree as -WorkDir and copies one as input without its .git pointer; 80 guard cases
* | |   2026-11-13 | Merge math-table-stimulus-20261113: table stimulus renderer for contract v2.44 (grading-registry-20261113)
|\ \ \  
| * | | 2026-11-13 | Math client: table stimulus renderer for contract v2.44 (#42 order book)
|/ / /  
* | |   2026-11-12 | Merge math-shared-controls-20261113: LA05 structured answer controls and points diagram fixes
|\ \ \  
| * | | 2026-11-12 | Math client: six structured answer controls and points diagram fixes for LA05 (math-shared-controls-20261113)
|/ / /  
* | |   2026-11-12 | Merge math-tiles-tidy-20261112: guard the Coding count call (math-tiles-tidy-20261112)
|\ \ \  
| * | | 2026-11-12 | Math menu: call the Coding count only if the tile module provides it
* | | | 2026-11-12 | Merge math-tiles-tidy-20261112: one Math tile per course, real counts, Coding first
|\| | | 
| * | | 2026-11-12 | Math home: one tile per course, real counts, Coding first
| | |/  
| |/|   
* | | 2026-11-12 | Remove the Vocabulary Roots box from the Word Game page (claude/menu-bar-groups-bbdbda)
* | | 2026-11-12 | Word Game page: add a Vocabulary Roots box
* | | 2026-11-12 | Top menu: group tabs under parents so the desktop bar fits
|/ /  
| | * 2026-11-14 | Integrate OS C04 C05 app candidate (codex/os-c04-c05-native-v45)
| |/  
|/|   
| | * 2026-11-14 | OS-C04: add reviewed app-source snapshot (codex/os-c04-native-v45)
| |/  
|/|   
* | 2026-11-12 | Recheck finding: DE migration artefacts are published atomically and --status validates receipts (v45-assembly-20261112, codex/sed-pfc-spec-v45-20261113, codex/sed-f06-v45-r4-20261113, codex/sed-f06-v45-merged-20261113, codex/ra-f002-v45-20261112, codex/os-c03-native-v45, codex/os-c02-review-v45, codex/os-c02-native-v45, codex/os-c02-integration-v45, codex/os-c01-review-20261112, codex/os-c01-native-0110, codex/os-c01-integration-20261112, codex/market42-accepted-v45-integration, codex/ea-f007-v45-receiving-20261112, codex/ea-f004-v45-f008-r1-20261113, codex/ea-f004-v45-composition-20261113, codex/de-retained-enrichment-20261112, codex/calculus-writer-v45-20261112, codex/calculus-c2c-batch-20261115)
* | 2026-11-12 | Recheck finding: resumable DE apply/rollback with --status, and release-file save/restore
* | 2026-11-12 | Recheck finding: DE migration --rollback is a reverse migration, not a snapshot restore
* | 2026-11-12 | Recheck finding: DE migration runs from staging with --checkout <active checkout>
* | 2026-11-12 | Docs: de_native_manual_responses is migrated under contract v4 (replaces the blocker note)
* | 2026-11-12 | Re-pin after contract v4 and the DE initializer split
* | 2026-11-12 | Database schema contract v4: de_native_manual_responses (Differential Equations) and its migration
* | 2026-11-12 | Review finding: test_math_courses hard-codes the pre-EA seven-route outline
* | 2026-11-12 | Review finding: generated runtime log in the release diff
* | 2026-11-12 | Review finding: DE table de_native_manual_responses and v45 write paths undocumented
* | 2026-11-12 | Review finding: NLA F002 links to unrouted F003/F004
* | 2026-11-12 | Review finding: Probability reachable through generic course API
* | 2026-11-12 | DE test: expect the v45 combined pin digest ([commit]...) and 151 pins
* | 2026-11-12 | Add NLA F001 + F002 (counted 251/256, NLA.md); F003/F004 left unrouted; fix SI POST return
* | 2026-11-12 | Refresh Math trigonometry source pin after EA/RA/Optimization/NLA
* | 2026-11-12 | Add Optimization counted-248 R19 slice: F001-Q01, F001-Q02, F002-Q02 + 60/186 navigation (Optimization.md)
* | 2026-11-12 | Add Real Analysis F001 (counted 250, RA.md)
* | 2026-11-12 | Add Elementary Analysis opening F001-F003 + F002-edge002 (counted 240, EA.md)
* | 2026-11-12 | Stage Probability F001/form01 and Calculus C1-DELTA03 support, both DISABLED; refresh Math pin
* | 2026-11-11 | Add SED original C01-F03 learner slice (seven-member accepted payload)
* |   2026-11-11 | Merge Differential Equations 48-lesson/196-form package ([commit]..[commit])
|\ \  
| * | 2026-11-11 | Integrate accepted differential equations lessons in local app (codex/de-website-20261111)
* | |   2026-11-11 | Merge Statistical Inference 45-lesson/533-task package ([commit]..[commit])
|\ \ \  
| * | | 2026-11-11 | Keep SI desktop history while exercising mobile graph editing (codex/si-source-next-20261112, codex/si-integration-20261111)
| * | | 2026-11-11 | Offer SI retry only after save settles and bind history arguments
| * | | 2026-11-11 | Check SI example content and wait for settled task selections
| * | | 2026-11-11 | Preserve inherited USERPROFILE for SI Chrome launch
| * | | 2026-11-11 | Fix SI synthetic fixture, browser cleanup, and mobile guidance wrapping
| * | | 2026-11-10 | Merge commit '[commit]' into codex/si-integration-20261111
| |\| | 
| * | | 2026-11-10 | Add accepted Statistical Inference website source and focused tests
* | | | 2026-11-11 | Docs: Grok wrapper lists -RequireFile paths in the job header; 76 guard cases
* | | | 2026-11-11 | Docs: a Grok verify command that runs no program fails when PowerShell recorded an error; 74 guard cases
* | | | 2026-11-11 | Docs: Grok wrapper calls from a Codex session need that session's per-call approval; WORK_ROOT_NOT_WRITABLE refusal; 65 guard cases
* | | | 2026-11-11 | Docs: Grok probe reports a wrapper that stops before Grok is called; wrapper errors kept in the run folder; 64 guard cases
* | | | 2026-11-11 | Database schema contract v3: the coding_exercise_attempts table and its two indexes
* | | |   2026-11-11 | Merge release v44r-os ([commit], live on the Hub since 2026-11-11) into main
|\ \ \ \  
| * | | | 2026-11-11 | Optimization bridge test: expect the re-pinned grader sha256 [commit] (Fable v44r receipt part 2, item 5) (v44r-os, release/v44r-[commit])
| * | | |   2026-11-11 | Merge Operating Systems OS01-OS09 website integration ([commit], received after counted 239) onto v44r FINAL [commit]
| |\ \ \ \  
| | * | | | 2026-11-11 | Pin OS browser launch and record counted receiving (codex/os-foundations-website-20261110)
| | * | | | 2026-11-11 | Prepare OS fixtures for the runnable v44 base
| | * | | | 2026-11-10 | Integrate all nine OS Foundations packets for manual study
| | | |/ /  
| | |/| |   
| * | | | 2026-11-11 | Course test submits answers as the page does (numbers as text), so a numeric answer key no longer trips the string check
| * | | | 2026-11-11 | Source-reuse test: pin count follows the snapshot's declared closure via the loader, not a fixed 149
| * | | | 2026-11-11 | Iron Litany game files from [commit] (lesson intro before a new lesson; Back to Study Hub link)
| * | | | 2026-11-11 | Re-pin Optimization's grading source; Geometry batch 1 form count
| * | | | 2026-11-10 | web/iron-litany.js from [commit] (Math shrines open Geometry only)
| * | | | 2026-11-10 | web/iron-litany.js from [commit] (Reading shrine no longer waits)
| |/ / /  
* | | | 2026-11-11 | Docs: three command forms Grok refuses whatever the allow list says; -LintOnly check; guard tests now 62 cases
* | | | 2026-11-11 | Docs: Grok wrapper counts a refusal only from the tool call's own outcome; guard tests now 61 cases
* | | | 2026-11-11 | Docs: Grok reads Claude permission rules from the home folder; the wrapper now gives Grok its own home
* | | | 2026-11-11 | Docs: Grok wrapper refuses -Resume with an id not saved for the work folder (SESSION_ID_NOT_SAVED)
* | | | 2026-11-11 | Docs: Grok grade helper packet-only mode (-Deliverable); guard tests now 55 cases
* | | | 2026-11-11 | Docs: Grok wrapper refuses a second job on a work folder or session in use (SESSION_IN_USE)
* | | | 2026-11-11 | Iron Litany: start screen fits without scrolling; How to play folded, one-line Hub status
* | | | 2026-11-11 | Iron Litany: a Back to Study Hub link on the start screen
* | | | 2026-11-11 | Iron Litany: a new Math lesson shows its explanation and worked example first, then Start lesson
* | | | 2026-11-10 | Iron Litany: Math shrines open Geometry only, at the owner's request
* | | | 2026-11-10 | Iron Litany Reading shrine: no waiting, and Back while recording
* | | | 2026-11-10 | Docs: Grok wrapper chained-command rules, allow probe, -AddInput, guard tests, grade helper; PROTECTED-ROOTS has no active entry
* | | | 2026-11-10 | Chrome 1.4.4: count YouTube mixes with a Music song shelf toward the music limit
| | | | * 2026-11-13 | Virtualization V03 reviewed source (virt-v03-reviewed)
| | |_|/  
| |/| |   
| | | | * 2026-11-11 | Preserve LA04 source identity through lesson adapter (codex/la04-website-integration-20261111)
| | | | * 2026-11-11 | Render gated LA lesson sections and worked diagram
| | | | * 2026-11-11 | Refresh shared source-cache pins after nullable consumer fix
| | | | * 2026-11-11 | Handle nullable diagram metadata in LA catalog consumers
| | | | * 2026-11-11 | Regenerate Math cache for reviewed LA04 semantic successor
| | | | * 2026-11-11 | Correct LA04 comparison case identities
| | | | * 2026-11-10 | Regenerate shared Math cache for actual LA04 and restored LA03 runtime
| | | | * 2026-11-10 | Integrate accepted LA04 lesson and restore LA03 paths
| | |_|/  
| |/| |   
| | | | * 2026-11-11 | Add neutral favicon for app shell (codex/ea-website-integration-20261110)
| | | | * 2026-11-10 | WIP: integrate accepted EA F001-F003 website course
| | |_|/  
| |/| |   
| * | | 2026-11-10 | [sanitized: personal fitness-tracking feature] (codex/virtualization-v02-20261110, codex/spanish-full130-topic21-20261112, codex/spanish-course-20261111-runnable, codex/real-analysis-website-v44-19a686-20261111, codex/real-analysis-f002-website-v44-19a686-20261111, codex/probability-website-20261111, codex/optimization-local-integration-r2-20261111, codex/nla-web-[commit], codex/la05-website-integration-20261112, codex/ea-f0011-n04-c08-app-20261111, codex/calculus-shared-integration-20261110)
| * | | 2026-11-10 | web/index.html: restore the coding exercises stylesheet and script lines merge [commit] dropped
| * | | 2026-11-10 | [sanitized: personal fitness-tracking feature]
| * | | 2026-11-10 | Rebuild the Math source cache with the shared regenerator
| * | | 2026-11-10 | Geometry batch 1 (r7, Fable: fit to merge, no findings)
| * | | 2026-11-10 | web_app: restore the reading-library page imports merge [commit] dropped
| * | | 2026-11-10 | Carry the accepted v44 changes that merge [commit] lost
| |/ /  
| | | * 2026-11-10 | [sanitized: personal fitness-tracking feature] ([sanitized branch])
| | | * 2026-11-10 | [sanitized: personal fitness-tracking feature]
| |_|/  
|/| |   
* | | 2026-11-10 | Docs: Grok input guard no longer refuses a worktree's untracked, not-ignored data files
* | | 2026-11-10 | AGENTS.md: mark the lifted hold sentences superseded in place; carry the current November 10 paragraphs
* | | 2026-11-10 | Docs: local work autonomy is the current operating rule; older approval steps marked historical
* | |   2026-11-10 | Merge coding exercises: Exercism C++ track as a C++ unit-test mode, 81 exercises, with nine review fixes (next release)
|\ \ \  
| * | | 2026-11-09 | Coding exercises: nine review fixes to the C++ unit-test mode (claude/coding-practice-local-25bfef)
| * | | 2026-11-09 | Coding exercises: Exercism C++ track as a C++ unit-test mode, 81 exercises
* | | | 2026-11-10 | Docs: Grok input guard, paired roots (local mirror checked against its origin)
* | | | 2026-11-10 | Docs: Grok input guard refuses a staging when a required protected root is missing
* | | | 2026-11-10 | Docs: Grok input guard fails closed on an unreadable protected root, file or git listing
* | | | 2026-11-10 | Docs: Grok wrapper allows Format-* in review and build, and how to pass list parameters
* | | | 2026-11-10 | Docs: Grok wrapper refuses -RequireFile outside build and drops the meta-tools; codex queue always with --resume
| | | | * 2026-11-10 | Restore accepted LA navigation CSS (codex/la04-website-integration-20261110)
| | | |/  
| | |/|   
| | * | 2026-11-10 | Preserve semantic fingerprints in the v44 LA source cache (codex/spanish-course-20261110, codex/real-analysis-website-20261111, codex/optimization-local-integration-20261110, codex/nla-integration-20261110)
| | * | 2026-11-10 | Restore LA03 registration and rebuild the v44 source cache
| | * | 2026-11-10 | Rebuild math source cache for reconciled v44 candidate
| | * | 2026-11-10 | v44 candidate: LA03 and LA10 integration-ready sources (Root, Nov 10)
| | * | 2026-11-10 | Merge the Hub's live code (hub-live-capture-20261110) into main for the v44 re-cut
| |/| | 
|/| | | 
| | * | 2026-11-09 | Capture of the Hub's live code state, 2026-11-10 (record only; never check out on the Hub) (hub-live-capture-20261110)
* | | |   2026-11-09 | Merge Math: Daily Math box keeps one height while loading (next release)
|\ \ \ \  
| * | | | 2026-11-09 | Math: Daily Math box keeps one height while loading, so phone pages do not jump
|/ / / /  
* | | | 2026-11-09 | Merge coding exercises: C++ for function mode, all 312 judged LeetCode problems, with three review fixes (next release)
|\| | | 
| * | | 2026-11-09 | Coding exercises: the LeetCode C++ test expects the signed main of the previous commit
| * | | 2026-11-09 | Coding exercises: three fixes to the C++ function judge from Fable's review
| * | | 2026-11-09 | Coding exercises: C++ for function mode, all 312 judged LeetCode problems
* | | | 2026-11-09 | Merge coding exercises: by-source shelves, 743 whole-program problems brought in (next release)
|\| | | 
| * | | 2026-11-09 | Coding exercises: by-source shelves bring in 743 whole-program problems left out for lacking a topic
* | | | 2026-11-09 | Merge coding exercises: rebuilt public bank files for the one-rule limits (next release)
|\| | | 
| * | | 2026-11-09 | Coding exercises: rebuilt public bank files for the one-rule limits (USACO constraints, alphametics count)
* | | | 2026-11-09 | Docs: Grok recipe, PROTECTED-ROOTS filled with the Spanish capture and lesson folders
* | | | 2026-11-09 | Docs: Grok delegation recipe v5 (content guard, PROTECTED-ROOTS, -CheckInputOnly, -PreVerify)
* | | | 2026-11-09 | Merge coding exercises: LeetCode reviewer batch 2, 254 more problems unheld with 204 fixes (next release)
|\| | | 
| * | | 2026-11-09 | Coding exercises: LeetCode reviewer batch 2, 254 more problems unheld; reviewed tables decide
* | | | 2026-11-09 | Merge coding exercises: LeetCode reviewer batch 1, 58 problems unheld with 35 fixes (next release)
|\| | | 
| * | | 2026-11-09 | Coding exercises: LeetCode reviewer batch 1, 58 problems unheld with 35 fixes
* | | | 2026-11-09 | Iron Litany build 29: Math shrines draw a course, Geometry included; phone pad layout
* | | | 2026-11-09 | Merge coding exercises: four one-rule bank limits closed; in-place line on the problem page (next release)
|\| | | 
| * | | 2026-11-09 | Coding exercises: four one-rule limits closed; in-place problems say how they are judged
* | | | 2026-11-09 | Merge coding exercises: derived LeetCode judges, all still held (next release)
|\| | | 
| * | | 2026-11-09 | Coding exercises: LeetCode judges derived under the structures amendment, all held
* | | | 2026-11-09 | Merge coding exercises: code-judge structures (lists, trees, design classes, in-place) in the runner (next release)
|\| | | 
| * | | 2026-11-09 | Coding exercises: code-judge structures in the runner (contract v2.27)
* | | | 2026-11-09 | Merge coding exercises: tests_public per problem or bank; date-independent counting tests (next release)
|\| | | 
| * | | 2026-11-09 | Coding exercises: tests_public per problem or bank; unit-test messages; date-proof tests
* | | | 2026-11-09 | Iron Litany build 28: on-device frame timing and automatic lower detail
* | | | 2026-11-09 | Docs: Grok delegation recipe v3 notes (start proof judged between rounds; python -I unittest caveat)
* | | | 2026-11-08 | Docs: Grok delegation recipe v2 (presets, denied-call behaviour, outcome from RESULT.json, low effort default)
* | | | 2026-11-08 | Merge coding exercises: refused C++ launch is its own non-counting result; C++ offered unless Smart App Control enforces (freeze exception 2, final)
|\| | | 
| * | | 2026-11-08 | Coding exercises: a refused C++ launch is its own non-counting result; C++ not offered where Smart App Control enforces
* | | | 2026-11-08 | Merge coding exercises: hidden tests return no stderr text (freeze exception, privacy)
|\| | | 
| * | | 2026-11-08 | Coding exercises: hidden tests return no stderr text (privacy fix)
* | | | 2026-11-08 | Merge coding exercises: audit v4 data residues, opt-in C++ test
|\| | | 
| * | | 2026-11-08 | Coding exercises: the C++ judging test is opt-in (CODEX_TEST_CPP=1)
| * | | 2026-11-08 | Coding exercises: record the remaining markup limit and the C++ launch-policy finding in the owners' guide
| * | | 2026-11-08 | Coding exercises: USACO doubled bold also fixed in the output format
| * | | 2026-11-08 | Coding exercises: USACO doubled bold becomes single bold (audit v4 residue 4)
| * | | 2026-11-08 | Coding exercises: Google sup/sub outside math as inline math; link-only lines dropped (audit v4 residue 3)
| * | | 2026-11-08 | Coding exercises: <code> wrapping <pre> is one code block (audit v4 residue 2)
| * | | 2026-11-08 | Coding exercises: Library Checker input/output layouts as layout blocks (audit v4 residue 1)
* | | | 2026-11-08 | Hub pages: cache stamped files and reuse connections
* | | | 2026-11-08 | Docs: Grok CLI delegation recipe (Invoke-GrokJob, subscription sign-in, verified against --help)
* | | | 2026-11-08 | Reading page: load the library a screen at a time
* | | | 2026-11-08 | Merge coding exercises phase 7c: runner in-place rule, LeetCode shelf held, AtCoder layout, hold list, Exercism tests shown
|\| | | 
| * | | 2026-11-08 | Coding exercises: acknowledged limits of the bank recorded in the owners' guide (audit v3 item 7)
| * | | 2026-11-08 | Coding exercises: markup residue in converted text (audit v3 item 6)
| * | | 2026-11-08 | Coding exercises: Exercism test file shown read-only on the problem page; ledger held (audit v3 item 5)
| * | | 2026-11-08 | Coding exercises: the audit v3 hold list of individual problems (audit v3 item 4)
| * | | 2026-11-08 | Coding exercises: AtCoder input/output layout blocks render as math lines (audit v3 item 3)
| * | | 2026-11-08 | Coding exercises: LeetCode shelf held until the judge rules are in (audit v3 item 2)
| * | | 2026-11-08 | Coding exercises: in-place fallback only where the problem declares result_from (audit v3 item 1)
* | | | 2026-11-08 | Iron Litany Reading shrine: one page, notes recorded from the start, tap right to save
* | | | 2026-11-08 | Reading position: brief response for Iron Litany's per-page save
* | | | 2026-11-08 | Iron Litany: Reading shrines open your last book, one page and a recording each
* | | | 2026-11-08 | Merge coding exercises: bank reloads when its index files change
|\| | | 
| * | | 2026-11-08 | Coding exercises: a data pull or private-bank copy is picked up without a restart
* | | | 2026-11-08 | Merge coding exercises phase 7b: second converter pass from the Fable re-audit
|\| | | 
| * | | 2026-11-08 | Coding exercises: Codeforces Notes on the sample they explain; legacy page math as TeX (re-audit v2 item 6)
| * | | 2026-11-08 | Coding exercises: judge mode from the checker's code and a hand reading of constructive problems (re-audit v2 item 5)
| * | | 2026-11-08 | Coding exercises: AtCoder statements and sample explanations from the task page HTML (re-audit v2 item 4)
| * | | 2026-11-08 | Coding exercises: correct the visualizer-card control assertion
| * | | 2026-11-08 | Coding exercises: coding-practice tree labelled easy; visualizer-card readings held (re-audit v2 items 7 and 8)
| * | | 2026-11-08 | Coding exercises: code blocks keep their indentation; legacy sup/sub converted (re-audit v2 item 3)
| * | | 2026-11-08 | Coding exercises: "(empty line)" placeholder becomes a blank line; writer refuses placeholders (re-audit v2 item 2)
| * | | 2026-11-08 | Coding exercises: template filler is the template's eight strings, not frequency (re-audit v2 item 1)
* | | | 2026-11-08 | Reading library: list the most recently opened book first
* | | | 2026-11-08 | Iron Litany build 27: calculator, pale mourners and Reading at shrines
* | | | 2026-11-08 | Merge coding exercises phase 7a fix-later items
|\| | | 
| * | | 2026-11-08 | Coding exercises: fix-later items from the adversarial review (L4, L7, L10, L11; notes for the rest)
* | | | 2026-11-08 | Merge coding exercises phase 7a: schema migration and runner isolation fixes from the adversarial review
|\| | | 
| * | | 2026-11-08 | Coding exercises: low-integrity child, bounded pipes, job-first kill, one first pass (adversarial review F1-F5)
| * | | 2026-11-08 | Coding exercises: schema migration script and a clear start-up error (adversarial review B1)
* | | | 2026-11-08 | Merge coding exercises phase 7: bank converter fixes from the Fable audit
|\| | | 
| * | | 2026-11-08 | Coding exercises: hold a Pro capture whose statement is the lesson marker
| * | | 2026-11-08 | Coding exercises: lesson shells and image quizzes held, rearrange keys by position (audit item 8)
| * | | 2026-11-08 | Coding exercises: capstones by difficulty type, attachments in difficulty order (audit item 7)
| * | | 2026-11-08 | Coding exercises: the judge follows the statement (audit item 6)
| * | | 2026-11-08 | Coding exercises: Codeforces formats from the page HTML; Google analysis chrome (audit item 5)
| * | | 2026-11-08 | Coding exercises: AtCoder editorial body only, page time limits (audit item 4)
| * | | 2026-11-08 | Coding exercises: CodeChef Pro samples stop at the next heading (audit item 3)
| * | | 2026-11-08 | Coding exercises: CodeChef template filler removed per field, not per problem (audit item 2)
| * | | 2026-11-08 | Coding exercises: Library Checker statements restored (bank audit item 1)
* | | | 2026-11-08 | Iron Litany build 26: balance pass and two boss-fight fixes
* | | | 2026-11-08 | Iron Litany build 25: sound, vows, elite foes and a phone layout
|/ / /  
* | | 2026-11-08 | Coding exercises: hidden tests show output length only; failed runs keep diagnostics
* | | 2026-11-08 | Coding exercises: hide non-sample tests' input and expected after a failed submit
* | | 2026-11-08 | Coding exercises: daily-use polish and Fable's live findings
* | | 2026-11-08 | Coding exercises: owners' guide (docs/CODING_EXERCISES.md)
* | | 2026-11-08 | Coding exercises: declare the code-judge@1 question form
* | | 2026-11-08 | Coding exercises: course namespacing and register_bank
* | | 2026-11-08 | Coding exercises: function and unittest judge kinds, LeetCode and Exercism banks
* | | 2026-11-08 | Coding exercises: rebuild from the live CodeChef re-capture
* | |   2026-11-08 | Merge branch 'main' into claude/coding-practice-local-25bfef
|\ \ \  
| * \ \   2026-11-08 | Merge coding exercises: local coding practice module replacing daily CodeChef
| |\ \ \  
| * | | | 2026-11-08 | Scope the secondary-button rule for problem controls to the Hub's own three-button row
* | | | | 2026-11-08 | Coding exercises: Library Checker test generator (code only) and stricter Daily filter
| |/ / /  
|/| | |   
* | | | 2026-11-08 | Coding exercises: LF line endings for the new source files
* | | | 2026-11-08 | Coding exercises: write the bank with LF line endings
* | | | 2026-11-08 | Coding exercises: one primary button on the problem page
* | | | 2026-11-08 | Coding exercises: reveal rule, stripped runner environment, caps, copy button, today's problem
* | | | 2026-11-08 | Coding exercises: local coding practice module from the research archives
|/ / /  
* | | 2026-11-08 | Hub look pass: phone tap targets, stacked headings, one primary action
| | | * 2026-11-08 | [sanitized: personal fitness-tracking feature] ([sanitized branch])
| |_|/  
|/| |   
* | | 2026-11-07 | Iron Litany build 24: tap to move, and the game in the phone app
* | | 2026-11-07 | Iron Litany build 23: four more bosses, ten in all
* | | 2026-11-07 | Iron Litany build 22: the Cloister doubles, with a branch for each Penitent
* | | 2026-11-07 | Iron Litany build 21: animation, fading deaths, embers and braziers
* | | 2026-11-07 | Iron Litany build 20: three more bosses
* | | 2026-11-07 | Iron Litany build 19: four Penitents to play
* | | 2026-11-07 | Iron Litany build 18: relics, reliquaries and wayside altars
* | | 2026-11-07 | Iron Litany build 17: five new enemies and floors for each act
* | | 2026-11-07 | Iron Litany build 16: eight more powers and six more fusions
* | | 2026-11-07 | Keep the small root-level job records: grok review worker jobs and the v5 prospective pin versions
* | | 2026-11-07 | [sanitized: personal fitness-tracking feature]
* | | 2026-11-07 | [sanitized: personal fitness-tracking feature]
* | | 2026-11-07 | [sanitized: personal fitness-tracking feature]
* | | 2026-11-07 | Record removal of superseded math-build evidence and the retired codex-handoff skill
| | | * 2026-11-07 | Match the Fable stand-in's math_adaptive.css header fix byte for byte (claude/exciting-jang-f16a27)
| | | * 2026-11-07 | Fit Study Hub pages to the owner's phone (448 x 907)
| |_|/  
|/| |   
| | | * 2026-11-07 | Pad check: Draw by hand and the pad still show with .hub-nav hidden, as in Iron Litany's Math frame (claude/dreamy-dhawan-8f220a)
| | | * 2026-11-07 | Math: draw your work by hand and send it to the handwriting reader
| |_|/  
|/| |   
* | | 2026-11-07 | Iron Litany is the daily: random subject per shrine, Math/Chess/Reading pages in the panel, scratch pad
* | | 2026-11-07 | Iron Litany follows the Stats list: Word Game, then Security+ in the game
| |/  
|/|   
* | 2026-11-07 | Iron Litany: the floor seals into a swarm instead of dragging you down
* | 2026-11-07 | Keep the hub menu on one line; Iron Litany stops asking once Stats shows Word Game done
* | 2026-11-07 | Record the Iron Litany cleanup install on the Hub
* | 2026-11-07 | Iron Litany: server reports each answer's result, one source, desktop only
* | 2026-11-07 | Record exactly what changed on the Hub for Iron Litany
* | 2026-11-07 | Iron Litany: boss mechanics you play around, three lives
* | 2026-11-07 | Iron Litany: endless acts, raid-style bosses, permanent Cloister tree
| | * 2026-11-07 | [sanitized: personal report delivery] ([sanitized branch])
| |/  
|/|   
* | 2026-11-07 | Iron Litany: 70-second floor clock at 12 posts
* | 2026-11-07 | Iron Litany: larger answer text, visible circle casters, floor numbers
* | 2026-11-07 | Iron Litany: floor clocks, bigger question and powers screens
* | 2026-11-07 | Add a Game link to the website menu
* | 2026-11-07 | Add the Iron Litany study game and link its answers to Word Game
|/  
| * 2026-10-21 | Backup terminal LA and NLA stop checkpoints and recent evidence (codex/backup-workspace-20261022T021302Z)
| * 2026-10-21 | WIP recovery backup batch 12 of 12
| * 2026-10-21 | WIP recovery backup batch 11 of 12
| * 2026-10-21 | WIP recovery backup batch 10 of 12
| * 2026-10-21 | WIP recovery backup batch 9 of 12
| * 2026-10-21 | WIP recovery backup batch 8 of 12
| * 2026-10-21 | WIP recovery backup batch 7 of 12
| * 2026-10-21 | WIP recovery backup batch 6 of 12
| * 2026-10-21 | WIP recovery backup batch 5 of 12
| * 2026-10-21 | WIP recovery backup batch 4 of 12
| * 2026-10-21 | WIP recovery backup batch 3 of 12
| * 2026-10-21 | WIP recovery backup batch 2 of 12
| * 2026-10-21 | WIP recovery backup batch 1 of 12
| * 2026-10-21 | WIP recovery backup batch 2 of 14
| * 2026-10-21 | WIP recovery backup batch 1 of 14
|/  
| * 2026-10-21 | Backup current source, assets and project checkpoints (codex/backup-code-20261022T023210Z)
|/  
* 2026-10-16 | Handoff from the performance session at 99% weekly usage
* 2026-10-16 | Split the research skill into a cloud reader skill and a local author skill; per-course reader run list
* 2026-10-16 | cs-extensions: stage B paste, author Data Structures from the reviewed cloud notes only
* 2026-10-16 | Course research skill: two-stage mode, cloud reader then local author, after the cloud Gemini Data Structures run checked out
* 2026-10-16 | Course research skill v2: notes are written by note_item.py against a fresh page load, with a hash ledger the gate checks
* 2026-10-16 | Course research skill: one repeatable procedure replacing the one-off prompts
* 2026-10-16 | verify_browsing: per-item check, each stated open time in NOTES-*.md needs a page load of that item within ten minutes
* 2026-10-16 | Drop the GRE & AFOQT tab: both tests live on the Certs chooser; /exams opens Certs
* 2026-10-16 | cs-extensions: per-module loop with notes-before-moving-on, replacing the course-at-a-time instruction
* 2026-10-16 | verify_browsing: distinguish home-only from unvisited, check claimed item ids against visited item pages, flag spray pacing
* 2026-10-16 | cs-extensions: re-grounding prompt for the twelve unbrowsed courses
* 2026-10-16 | cs-extensions: verify_browsing.py checks claimed inspections against Chrome history; assignment gains the browsing gate
* 2026-10-16 | Assignment: "blocked" means tried and failed; an "Unable to gather" list for the human to collect by hand
* 2026-10-16 | Retain the original legacy baseline and the Argon trial tree's manifest copies
* 2026-10-16 | Legacy baseline: narrow revision for BUILD-HANDOFF.md, original retained; Audit God's three tidy-ups
* 2026-10-16 | Research trials: Argon module 1 versus Gemini Flash module 2 comparison; fold the five trial rules into the assignment
* 2026-10-16 | Move the Gemini module-2 trial tree to outputs/cs-trial-gemini-m2 so the validator's root derivation works
* 2026-10-16 | cs-extensions: package metrics script, --root for trial trees, and the module-2 A/B assignment
* 2026-10-16 | cs-extensions: wrapper to run the math research validator on the CS tree
* 2026-10-15 | Grok research: job manifest for thirteen CS, ML and finance groups and the assignment text
* 2026-10-15 | Grok plan: confirmed order, finance before GPU and FPGA
* 2026-10-15 | Grok plan: RL, Market Microstructure and Software Design enrolled; DeepLearning.AI specializations are paid, declined
* 2026-10-15 | Grok plan: Coursera access verified in the user's account; ML/DL/RL and microstructure sources found
* 2026-10-15 | Replace the Grok Coursera brief with a research plan grounded in the learner's needs
* 2026-10-15 | Add the Grok Coursera research brief
* 2026-10-15 | Handoff: Codex-to-Claude doorbell proven by computer use
* 2026-10-15 | Handoff: CLI doorbell fails on an open thread; Codex rings Claude by computer use
* 2026-10-15 | Project state: doorbell delivery proven Claude to Codex
* 2026-10-15 | Handoff: record the proven Claude-to-Codex doorbell and the Windows app name
* 2026-10-15 | Project state: record the Codex-to-Claude handoff contract and skill
* 2026-10-15 | Add the Codex-to-Claude handoff contract and the codex-handoff skill
* 2026-10-15 | Project state: record the GRE/AFOQT-under-Certs build and the history section
* 2026-10-15 | Docs: GRE and AFOQT under Certs with the history section; persistence note for the round keys
* 2026-10-15 | Certs chooser: GRE and AFOQT chips, the full one-test layout, and From your history on every cert and test
* 2026-10-15 | GRE and AFOQT rounds through the Certs round store; answer history for every module
* 2026-10-15 | Project state: final Stats page arrangement
* 2026-10-15 | Stats page: compact header and uniform controls back, no date recap line
* 2026-10-15 | Project state: note the Stats rating heading change
* 2026-10-15 | [sanitized: personal report delivery]
* 2026-10-15 | Project state: note the Stats layout revert
* 2026-10-15 | [sanitized: personal report delivery]
* 2026-10-15 | Project state: record the October 14-15 Hub UI and performance changes
* 2026-10-15 | Word Game landing: title-only practice cards, hardest words as one strip, say which ledger the history reads
* 2026-10-15 | Word Game practice cards: title and description only, no open line or minimum height
* 2026-10-15 | Word Game landing: clickable priority tiles, Stats target tile and a From your history section
* 2026-10-15 | Certs landing in Word Game order; round box shows a fixed average time, not a clock
* 2026-10-15 | Certs practice: one cert at a time, rounds of ten with a round review, slim payloads
| * 2026-10-16 | Checkpoint 55: AUDIT-GOD-HANDOFF HEAD note (claude/orchestrator-audit-20261015-run2)
| * 2026-10-16 | Checkpoint 54: AUDIT-GOD-HANDOFF.md for Codex Audit God
| * 2026-10-16 | Checkpoint 53: correct the HEAD time note
| * 2026-10-16 | Checkpoint 52: record main HEAD 43736ee (performance-session commits)
| * 2026-10-16 | Checkpoint 51 (final): run complete; NLA F057 v3 accepted; all leads stopped
| * 2026-10-16 | Checkpoint 50: C++ F11 rev 2 to Audit God (C++ stopped); NLA tiny F057 v3
| * 2026-10-16 | Checkpoint 49: LA16 v3.1 accepted for Audit God; LA stopped
| * 2026-10-16 | Checkpoint 48: C++ F11 revision 1 review recorded; scoped revision 2 approved
| * 2026-10-16 | Checkpoint 47: NLA F057 v1 review recorded; narrow v2 approved
| * 2026-10-16 | Checkpoint 46: reset reached; NLA F057 review go and DECISION-la-07 sent
| * 2026-10-16 | Checkpoint 45: LA16 diagnostic 2 verified; DECISION-la-07 held for the reset
| * 2026-10-16 | Checkpoint 44: LA16 v3 escalated again (third forecast failure)
| * 2026-10-16 | Checkpoint 43: NLA F057/SUP09 author packet recorded; review after the reset
| * 2026-10-16 | Checkpoint 42: C++ C02-F10 revision 2 accepted; F11 next
| * 2026-10-16 | Checkpoint 41: NLA CODE1 lows overlay accepted; F057/SUP09 next
| * 2026-10-16 | Checkpoint 40: C++ C02-F10 revision 1 accepted (qualified)
| * 2026-10-16 | Checkpoint 39: LA16 escalation result; DECISION-la-05 (targeted v3)
| * 2026-10-15 | Checkpoint 38: LA16 v2 escalated to PerfGod
| * 2026-10-15 | Checkpoint 37: NLA HANDBACK-09; DECISION-nla-07 (option A)
| * 2026-10-15 | Checkpoint 36: NLA C04 guard overlay accepted; steer to NLA-001
| * 2026-10-15 | Checkpoint 35: NLA CODE1 MATLAB overlay v3 accepted for Audit God
| * 2026-10-15 | Checkpoint 34: F09 M1 escalation result; DECISION-cpp-04; NLA decision delivered
| * 2026-10-15 | Checkpoint 33: five lead reports decided; C++ F09 M1 escalated to PerfGod
| * 2026-10-15 | Claude orchestrator v1 checkpoint 32: Virtualization V02 v2 accepted for Audit God; V03 blocked on a root assignment
| * 2026-10-15 | Claude orchestrator v1 checkpoint 31: wrap-up corrected; weekly cut-off 96%; four leads continue, three finish their review
| * 2026-10-15 | Claude orchestrator v1 checkpoint 30: wrap-up results recorded (partial reviews; unreviewed Fable successor packet)
| * 2026-10-15 | Claude orchestrator v1 checkpoint 29: user wrap-up STOP notes for every lead; wrap-up files received so far
| * 2026-10-15 | Claude orchestrator v1 checkpoint 28: WRAP UP NOW broadcast at the human's order; final HANDOFF
| * 2026-10-15 | Claude orchestrator v1 checkpoint 27: Virtualization re-included; EA, RA and Calculus pause after in-flight work
| * 2026-10-15 | Claude orchestrator v1 checkpoint 26: the human narrows the run to Foundational LA, C++ SED and Numerical LA
| * 2026-10-15 | Claude orchestrator v1 checkpoint 25: five-hour reset; seven resume messages sent
| * 2026-10-15 | Claude orchestrator v1 checkpoint 24: escalation rule refined (two same-reason failures -> PerfGod diagnostic)
| * 2026-10-15 | Claude orchestrator v1 checkpoint 23: temporary three-tries escalation rule (lead -> orchestrator -> PerfGod -> Fable)
| * 2026-10-15 | Claude orchestrator v1 checkpoint 22: human authorizes two Calculus G source-only bindings for Audit God
| * 2026-10-15 | Claude orchestrator v1 checkpoint 21: Fable Calculus G scoping verified; successor packet assigned for after the reset
| * 2026-10-15 | Claude orchestrator v1 checkpoint 20: external C01 F07 feasibility result recorded; attempt 11 held for Audit God
| * 2026-10-15 | Claude orchestrator v1 checkpoint 19: human confirmed the 90% wrap-up usage rule; resumes queued for 02:30Z
| * 2026-10-15 | Claude orchestrator v1 checkpoint 18: EA and NLA usage pauses; relayed usage-rule change logged
| * 2026-10-15 | Claude orchestrator v1 checkpoint 17: C++ and Virtualization usage pauses, DECISION-cpp-02, DECISION-virt-01 delivered
| * 2026-10-15 | Claude orchestrator v1 checkpoint 16: C++ usage pause logged
| * 2026-10-15 | Claude orchestrator v1 checkpoint 15: Foundational LA HANDBACK-03 (LA17 state) verified, DECISION-la-03
| * 2026-10-15 | Claude orchestrator v1 checkpoint 14: Calculus usage pause logged; HANDOFF updated
| * 2026-10-15 | Claude orchestrator v1 checkpoint 13: Foundational LA HANDBACK-02 (LA16 review) verified, DECISION-la-02
| * 2026-10-15 | Claude orchestrator v1 checkpoint 12: Virtualization HANDBACK-01 verified, DECISION-virt-01; RA proposal decided
| * 2026-10-15 | Claude orchestrator v1 checkpoint 11: RA HANDBACK-02 (MCO V2) verified, DECISION-ra-02
| * 2026-10-15 | Claude orchestrator v1 checkpoint 10: EA HANDBACK-02 (F036 v3) verified, DECISION-ea-02
| * 2026-10-15 | Claude orchestrator v1 checkpoint 09: NLA HANDBACK-03 (F020) verified, DECISION-nla-03
| * 2026-10-15 | Claude orchestrator v1 checkpoint 08: Calculus HANDBACK-01 verified, DECISION-calc-01
| * 2026-10-15 | Claude orchestrator v1 checkpoint 07: Foundational LA HANDBACK-01 verified, DECISION-la-01
| * 2026-10-15 | Claude orchestrator v1 checkpoint 06: RA HANDBACK-01 and NLA HANDBACK-02 verified
| * 2026-10-15 | Claude orchestrator v1 checkpoint 05: NLA HANDBACK-01 verified, DECISION-nla-01, timestamp correction
| * 2026-10-15 | Claude orchestrator v1 checkpoint 04: EA HANDBACK-01 verified, DECISION-ea-01
| * 2026-10-15 | Claude orchestrator v1 checkpoint 03: C++ HANDBACK-01 verified, DECISION-cpp-01
| * 2026-10-15 | Claude orchestrator v1 checkpoint 02: seven course leads started
| * 2026-10-15 | Claude orchestrator v1 checkpoint 01: read receipt, baselines and seven lead prompts
|/  
* 2026-10-15 | Add the performance handoff from the Claude sessions to the Codex perf chat
* 2026-10-15 | [sanitized: personal report delivery]
* 2026-10-14 | Check Math sources twice per answer, reuse the validated history and refresh the math_adaptive pin
* 2026-10-14 | [sanitized: personal fitness-tracking feature]
* 2026-10-14 | [sanitized: personal fitness-tracking feature]
* 2026-10-14 | Record the drill/AFOQT/home latency deployment and the snapshot pin rule
* 2026-10-14 | Refresh the trigonometry source snapshot pin for hub_stats.py
* 2026-10-14 | Reuse the frozen day for older drills, trim AFOQT reads and shrink the home stats fetch
| * 2026-10-15 | Claude orchestrator checkpoint 33: C++ F07 chapter unit v2 review result (claude/orchestrator-audit-20261015)
| * 2026-10-15 | Claude orchestrator checkpoint 32: NLA F055 review result
| * 2026-10-15 | Claude orchestrator checkpoint 31: prompt for Codex Audit God
| * 2026-10-15 | Claude orchestrator checkpoint 30: post-wrap-up notes
| * 2026-10-15 | Claude orchestrator checkpoint 29: late NLA review result recorded for Audit God
| * 2026-10-15 | Claude orchestrator checkpoint 28 (wrap-up): all workers stopped, handover to Codex Audit God
| * 2026-10-15 | Claude orchestrator checkpoint 27: post-stop worker reports
| * 2026-10-15 | Claude orchestrator checkpoint 26 (final for this run): handoff and integrity results
| * 2026-10-15 | Claude orchestrator checkpoint 25: NLA F016-F019 v3 repairs accepted for Audit God; ALAFF labs authored
| * 2026-10-15 | Claude orchestrator checkpoint 24: NLA pre-screen v3, accepted-packet exposure escalated, first ALAFF supplement
| * 2026-10-15 | Claude orchestrator checkpoint 23: C++ F06 grading v5 accepted for Audit God; weekly guard
| * 2026-10-15 | Claude orchestrator checkpoint 22: C++ F06 final round (v5)
| * 2026-10-15 | Claude orchestrator checkpoint 21: LA07 assignment draft needs changes; workers paused for the reset
| * 2026-10-15 | Claude orchestrator checkpoint 20: ALAFF coverage audit accepted; NLA follows ALAFF week order
| * 2026-10-15 | Claude orchestrator checkpoint 19: repairs staged, reviews waiting for the usage reset
| * 2026-10-15 | Claude orchestrator checkpoint 18: shared parse_math defect escalated; NLA F017/F018 need changes
| * 2026-10-15 | Claude orchestrator checkpoint 17: ALAFF coverage audit v2 needs a small v3
| * 2026-10-15 | Claude orchestrator checkpoint 16: LA06 round 2 and the batch text correction
| * 2026-10-15 | Claude orchestrator checkpoint 15: C++ F06 needs a v4; NLA and ALAFF interims
| * 2026-10-15 | Claude orchestrator checkpoint 14: ALAFF coverage audit v1 needs changes
| * 2026-10-15 | Claude orchestrator checkpoint 13: virtualization scoping v3 accepted; Phase A proposed
| * 2026-10-14 | Claude orchestrator checkpoint 12: NLA SOURCE v2, F016 and F014 repair accepted for Audit God
| * 2026-10-14 | Claude orchestrator checkpoint 11: ALAFF audit interim results
| * 2026-10-14 | Claude orchestrator checkpoint 10: LA06 needs changes; message-delivery fix for goal-driven workers
| * 2026-10-14 | Claude orchestrator checkpoint 9: C++ F03 continuation V2 accepted (source-only), F06 needs changes
| * 2026-10-14 | Claude orchestrator checkpoint 8: user direction for the January UT courses
| * 2026-10-14 | Claude orchestrator checkpoint 7: LA05 correction v5 accepted for Audit God
| * 2026-10-14 | Claude orchestrator checkpoint 6: virtualization scoping proposal accepted (proposal only)
| * 2026-10-14 | Claude orchestrator checkpoint 5: NLA F013/F015 accepted for Audit God, F014 needs changes
| * 2026-10-14 | Claude orchestrator checkpoint 4: LA01 map V2 and LA02 harness v2 accepted for Audit God
| * 2026-10-14 | Claude orchestrator checkpoint 3: LA05 v4 content review -> NEEDS-CHANGES (v5)
| * 2026-10-14 | Claude orchestrator checkpoint 2: LA01 map V2 run, C++ and LA interim decisions
| * 2026-10-14 | Claude orchestrator checkpoint 1: setup, first hand-backs, Git incident
|/  
* 2026-10-14 | Save README, home page shell and navigation/startup test updates
* 2026-10-14 | Save C++ design-patterns learning package data and coordination notes
* 2026-10-14 | [sanitized: personal report delivery]
* 2026-10-14 | Save Time clients: Android website trial, Chrome site limiter, tray and hub links
* 2026-10-14 | Save Hub operational diagnostics, Khan import recovery, Rosetta parts and HTTPS setup
* 2026-10-14 | Save Chess expansion: puzzles, Glicko rating, clocks and lessons
* 2026-10-14 | Save Math curriculum, lesson practice and adaptive runtime work in progress
* 2026-10-14 | Save answer-latency repairs, GRE reliability fixes and their tests
| * 2026-10-14 | Add Claude intermediate handoff, LA05 v4 candidate and independent reviews (claude/intermediate-handoff-20261014)
|/  
* 2026-10-09 | Save final book review recovery checkpoint
* 2026-10-09 | Preserve newer book reviews and curriculum checkpoint
* 2026-10-08 | Back up Study Hub source and curriculum recovery packages
* 2026-09-24 | [sanitized: personal fitness-tracking feature]
*   2026-09-24 | Merge remote-tracking branch 'origin/main' into codex/automatic-rosetta-counts
|\  
| * 2026-09-24 | [sanitized: personal report delivery]
| * 2026-09-23 | [sanitized: personal report delivery]
* | 2026-09-24 | Count Rosetta practices automatically and reconcile overnight targets
|/  
* 2026-09-23 | Document historical Stats coverage from June 20
*   2026-09-23 | Merge current Hub changes into durable study rounds
|\  
| * 2026-09-23 | Save Time dashboard, reports, reminders, and client updates
* | 2026-09-23 | Preserve vocabulary rounds and cap progressive Rosetta practice at three
|/  
* 2026-09-23 | Grow completed study targets gradually and show practice progress
* 2026-09-23 | Show only the score inside Stats circles
* 2026-09-23 | Add illustrated Stats cards with a separate points debug view
* 2026-09-23 | [sanitized: personal report delivery]
* 2026-09-23 | Record verified live Stats and saved-round deployment
* 2026-09-23 | Add recorded points to today's running score before day-end adjustments
* 2026-09-23 | Show earned points and current Stats, and preserve certification rounds
* 2026-09-17 | Record verified live deployment of colored Time bars
* 2026-09-17 | Keep chart deployment notes separate from classification closeout
*   2026-09-17 | Merge remote-tracking branch 'origin/main' into codex/time-productivity-bars
|\  
| * 2026-09-17 | Record live statistics performance and September history backfill
| *   2026-09-17 | Merge remote-tracking branch 'origin/main' into codex/stats-history-performance
| |\  
| | *   2026-09-17 | Merge remote-tracking branch 'origin/main' into codex/calibre-conversion-recovery ([sanitized branch])
| | |\  
| | * | 2026-09-17 | Fix stalled Calibre conversions and keep library navigation available
| * | | 2026-09-17 | Load vocabulary totals before the ledger and support historical score backfill
| | |/  
| |/|   
* | | 2026-09-17 | Keep the original Time chart layout and change only bar colors
* | | 2026-09-17 | Stack Time duration bars by productivity
|/ /  
* | 2026-09-17 | Record verified live score and Word Game navigation deployment
* | 2026-09-17 | Merge remote-tracking branch 'origin/main' into codex/daily-reports-scoring
|\| 
| * 2026-09-16 | Record verified Time classification deployment (codex/time-classification-review)
* | 2026-09-17 | Move vocabulary stats into Word Game and give holistic scores the Stats route
* | 2026-09-16 | Verify calendar score integration and preserve evidence bounds
* | 2026-09-16 | Merge branch 'codex/time-productivity' into codex/daily-reports-scoring
|\| 
| *   2026-09-16 | Merge branch 'main' into codex/time-productivity
| |\  
| | * 2026-09-16 | Keep library browsing untimed and expose PDF chapters
| * | 2026-09-16 | Add editable productivity classification to Time reports
* | | 2026-09-16 | Implement holistic daily scoring and calendar reviews
* | |   2026-09-16 | Merge branch 'main' into codex/daily-reports-scoring
|\ \ \  
| | |/  
| |/|   
| * | 2026-09-16 | Record verified Reading deployment
| |/  
| * 2026-09-16 | Keep reading-elsewhere confirmations separate from reader sessions
| *   2026-09-16 | Merge remote-tracking branch 'origin/main' into codex/epub-calibre-reader
| |\  
| | * 2026-09-16 | Record verified Hub speed deployment
| | *   2026-09-16 | Merge pull request #2 from TheHarryDoyle/codex/hub-load-performance
| | |\  
| | | * 2026-09-16 | [sanitized: private finance dashboard]
| | |/  
| * | 2026-09-16 | Connect Daily Reading to saved books and simple completion
| * | 2026-09-16 | Add native EPUB reader and optional Calibre bridge
| |/  
* / 2026-09-16 | Preserve approved holistic scoring design
|/  
* 2026-09-16 | Verify signed Android download and record Hub deployment (codex/time-tracking-refinements)
* 2026-09-16 | Add Android app-time client with home Wi-Fi-only uploads
* 2026-09-16 | Add per-device time tracking, unified history, and reporting plans
* 2026-09-16 | Fix Rosetta collector tab restoration and login verification
* 2026-09-13 | Record Duolingo pause and update Daily dashboard wording
* 2026-09-07 | Record branch cleanup and deferred activity tracking discussion
* 2026-09-07 | Run Hub collectors without command windows
*   2026-09-04 | Merge remote-tracking branch 'origin/main' into codex/daily-provider-autofill
|\  
| * 2026-09-04 | Preserve progress on save errors and correct daily carryover
* | 2026-08-23 | Add Security+ two-week certification practice
|/  
* 2026-08-21 | Reduce vocabulary daily plan to 50 questions
* 2026-08-03 | Record Hub collector acceptance
* 2026-08-03 | Use the Hub local task identity
* 2026-08-03 | Enforce Hub-only provider automation
* 2026-08-03 | Record Rosetta autofill deployment
* 2026-08-03 | Count dated Rosetta activity automatically
* 2026-08-03 | Automate bounded Rosetta completion tracking
* 2026-07-22 | Record Hub CodeChef collector acceptance
* 2026-07-22 | Run signed CodeChef collector on Hub
* 2026-07-22 | Document CodeChef deployment status
* 2026-07-21 | Track CodeChef dashboard progress history
* 2026-07-21 | Document Hub SSH and activity retrospectives
* 2026-07-21 | Add Daily provider auto-fill
* 2026-07-21 | [sanitized: personal fitness-tracking feature]
* 2026-07-21 | [sanitized: personal fitness-tracking feature]
* 2026-07-21 | [sanitized: personal fitness-tracking feature]
* 2026-07-21 | [sanitized: personal fitness-tracking feature]
* 2026-07-21 | Document Spanish V2 validation plan
* 2026-07-21 | Stabilize Spanish review evidence generation
* 2026-07-20 | Harden Spanish study-note rebuild
* 2026-07-20 | Fix Spanish saved-review rebuild
* 2026-07-20 | Improve Spanish Voice study notes
* 2026-07-20 | Simplify Spanish Voice completion
* 2026-07-20 | Fix Rosetta client handoff
* 2026-07-18 | Add Spanish project launch
* 2026-07-18 | Simplify Rosetta daily workflow
* 2026-07-18 | Save Spanish voice conversations to Obsidian
* 2026-07-15 | Add Spanish Rosetta focus tracking
* 2026-07-12 | Personalize reading learning notes
* 2026-07-12 | Turn reading notes into linked learning reviews
* 2026-07-12 | Order reading notes by PDF section
* 2026-07-12 | Simplify reading voice note workflow
* 2026-07-12 | Make reading PDF view more immersive
* 2026-07-11 | Quiet MuPDF renderer terminal warnings
* 2026-07-11 | Simplify reading PDF reader controls
* 2026-07-11 | Make Reading workspace more readable
* 2026-07-11 | Fix Reading PDF save and close
* 2026-07-11 | Track visible Reading PDF pages
* 2026-07-11 | Allow switching Reading PDFs
* 2026-07-10 | Add Reading Workspace PDF reader
* 2026-07-07 | [sanitized: personal fitness-tracking feature]
* 2026-07-07 | [sanitized: personal fitness-tracking feature]
* 2026-07-07 | [sanitized: personal fitness-tracking feature]
* 2026-07-03 | Label mempool pool hashrate estimate
* 2026-07-03 | Require documentation checks before integration limits
* 2026-07-03 | Tighten Codex agent guardrails
* 2026-07-03 | [sanitized: private finance dashboard]
* 2026-07-03 | [sanitized: private finance dashboard]
* 2026-07-03 | [sanitized: private finance dashboard]
* 2026-07-03 | [sanitized: private finance dashboard]
* 2026-07-03 | [sanitized: private finance dashboard]
* 2026-07-03 | [sanitized: private finance dashboard]
* 2026-07-03 | [sanitized: private finance dashboard]
* 2026-07-03 | [sanitized: private finance dashboard]
* 2026-07-03 | [sanitized: private finance dashboard]
* 2026-07-03 | [sanitized: private finance dashboard]
* 2026-07-03 | [sanitized: private finance dashboard]
* 2026-07-03 | [sanitized: private finance dashboard]
* 2026-07-03 | [sanitized: private finance dashboard]
* 2026-07-03 | [sanitized: private finance dashboard]
* 2026-07-03 | [sanitized: private finance dashboard]
* 2026-07-03 | [sanitized: private finance dashboard]
* 2026-07-03 | [sanitized: private finance dashboard]
* 2026-07-03 | [sanitized: private finance dashboard]
* 2026-07-03 | [sanitized: private finance dashboard]
* 2026-07-03 | [sanitized: private finance dashboard]
* 2026-07-03 | [sanitized: private finance dashboard]
* 2026-07-03 | [sanitized: private finance dashboard]
* 2026-07-03 | [sanitized: private finance dashboard]
* 2026-07-03 | [sanitized: private finance dashboard]
* 2026-07-03 | [sanitized: private finance dashboard]
* 2026-07-02 | Add Rosetta language progress import
* 2026-07-02 | Harden Duolingo progress import
* 2026-07-02 | Use Duolingo streak for progress import
* 2026-07-02 | Calibrate language progress importers
* 2026-07-02 | Add external progress importers
* 2026-07-01 | Use app-matching Google estimated steps
* 2026-07-01 | Replace stale Google step imports
* 2026-07-01 | [sanitized: personal fitness-tracking feature]
* 2026-07-01 | [sanitized: personal fitness-tracking feature]
* 2026-07-01 | [sanitized: personal fitness-tracking feature]
* 2026-07-01 | [sanitized: personal fitness-tracking feature]
* 2026-07-01 | [sanitized: personal fitness-tracking feature]
* 2026-07-01 | [sanitized: personal fitness-tracking feature]
* 2026-07-01 | [sanitized: personal fitness-tracking feature]
* 2026-07-01 | [sanitized: personal fitness-tracking feature]
* 2026-07-01 | [sanitized: personal fitness-tracking feature]
* 2026-07-01 | [sanitized: personal fitness-tracking feature]
* 2026-07-01 | [sanitized: personal fitness-tracking feature]
* 2026-07-01 | Label Google API HTTP errors clearly
* 2026-07-01 | [sanitized: personal fitness-tracking feature]
* 2026-07-01 | Load env file values when process env is blank
* 2026-07-01 | [sanitized: personal fitness-tracking feature]
* 2026-07-01 | [sanitized: personal fitness-tracking feature]
* 2026-07-01 | [sanitized: personal fitness-tracking feature]
* 2026-07-01 | [sanitized: personal fitness-tracking feature]
* 2026-07-01 | [sanitized: personal fitness-tracking feature]
* 2026-07-01 | [sanitized: personal fitness-tracking feature]
* 2026-07-01 | Use request host for Withings OAuth callback
* 2026-07-01 | Add Withings OAuth connection flow
* 2026-07-01 | Group reading library course files
* 2026-07-01 | [sanitized: personal fitness-tracking feature]
* 2026-07-01 | [sanitized: personal fitness-tracking feature]
* 2026-07-01 | [sanitized: personal fitness-tracking feature]
* 2026-06-30 | Limit reading library scan to book files
* 2026-06-29 | Add local reading library scanner
* 2026-06-29 | Document local reading workspace plan
* 2026-06-29 | Add AFOQT linked word encounter counts
* 2026-06-29 | Add Khan Academy nightly import
* 2026-06-29 | Simplify daily goal and track word game time
* 2026-06-29 | Fix duplicate word game answer clicks
*   2026-06-26 | Merge branch 'codex/afoqt-practice-module'
|\  
| * 2026-06-26 | Add AFOQT saved answer review cards
* |   2026-06-26 | Merge branch 'codex/certifications-practice'
|\ \  
| * | 2026-06-26 | Enhance certification practice flows
| |/  
* |   2026-06-26 | Merge branch 'codex/gre-practice-module'
|\ \  
| * | 2026-06-26 | Add GRE timed practice review flow
| |/  
* |   2026-06-26 | Merge branch 'codex/math-practice-module'
|\ \  
| * | 2026-06-26 | Split MathPractice module
| |/  
* |   2026-06-26 | Merge branch 'codex/content-ingestion-routes'
|\ \  
| * | 2026-06-26 | Add Vocabulary Builder root routes
| |/  
* |   2026-06-26 | Merge branch 'codex/wordgame-vocab-stats'
|\ \  
| * | 2026-06-26 | Improve Word Game stats queues
| |/  
* / 2026-06-26 | Add FFmpeg trim for daily voice notes
|/  
* 2026-06-26 | Improve daily notes and AFOQT samples
* 2026-06-24 | Complete supplied GRE source bank
* 2026-06-24 | Add GRE and certification practice banks
* 2026-06-23 | Record external study course roadmap
* 2026-06-23 | Import shared chats and add adaptive math drills
* 2026-06-23 | Add daily study tracking and transformations
* 2026-06-23 | Start routine timers when opening sites
* 2026-06-23 | Fall back to CPU for Whisper transcription
* 2026-06-23 | Add Daily Operations and reading notes
* 2026-06-22 | Complete AFOQT reading comprehension phase
* 2026-06-22 | Complete Vocabulary Builder and AFOQT verbal integration
* 2026-06-22 | Add official legacy AFOQT sampler
* 2026-06-22 | Add Vocabulary Builder root ledger
* 2026-06-22 | Add adaptive AFOQT Word Knowledge
* 2026-06-22 | Expand verbal relationship drills
* 2026-06-21 | Expand deck linked analogy coverage
* 2026-06-21 | Add cross module vocabulary credit
* 2026-06-21 | Add AFOQT analogy diagnostics
* 2026-06-21 | Streamline AFOQT analogy study feedback
* 2026-06-21 | Harden AFOQT analogy transitions
* 2026-06-21 | Activate AFOQT verbal analogies
* 2026-06-21 | Improve math exponent readability
* 2026-06-21 | Activate polynomial factorization practice
* 2026-06-21 | Add math topic shell and simplify OCR input
* 2026-06-20 | Add handwritten log work recognition
* 2026-06-20 | Record Latin root learning plan
* 2026-06-20 | Document Study Hub agent guidance
* 2026-06-20 | Integrate logarithm practice module
* 2026-06-20 | Show complete filtered word stats
* 2026-06-20 | Add shared study activity dashboard
* 2026-06-20 | Add Codex Study Hub shell
* 2026-06-20 | Track adaptive daily activity across modes
* 2026-06-20 | Keep study progress local
* 2026-06-19 | Add unseen word sorting mode
* 2026-06-19 | Sync study progress and full sentence prompts
* 2026-06-18 | Sync Codex Word Game project
* 2026-06-18 | Add adaptive daily carryover goal
* 2026-06-18 | Clarify daily plan progress labels
* 2026-06-16 | Show last answer on round summary
* 2026-06-16 | Improve wrong answer feedback
* 2026-06-14 | Upgrade daily adaptive study plan
* 2026-06-14 | Add daily month study plan
* 2026-06-14 | Fill vocabulary parts of speech
* 2026-06-14 | Add web review pronunciation
* 2026-06-14 | Add web word pronunciation
* 2026-06-14 | Add mobile web study mode
* 2026-06-14 | Make boss recall optional
* 2026-06-09 | Initial Codex Word Game
```

## Courses in the Study System

The graph above also records the course system built on top of the hub. Each course is a set of lessons and practice families with its own checks, run through one shared build, test and release process.

**Mathematics**

- Geometry
- Algebra 2
- Trigonometry
- Precalculus
- Calculus
- Linear Algebra
- Differential Equations
- Probability
- Statistics
- Statistical Inference
- Regression and Applied Modeling
- Elementary Analysis
- Real Analysis
- Numerical Linear Algebra
- Optimization

**Computer science, machine learning and finance**

- Operating Systems Foundations
- Virtualization
- Software Engineering Design (C++)
- Python Implementation Skills
- Practical Machine Learning and AI
- Statistical and Machine Learning
- Machine Learning
- Deep Learning
- Market Microstructure

**Languages and test preparation**

- Spanish (Latin America), with a pronunciation and pitch course
- Vocabulary Word Game
- GRE
- AFOQT
- Certifications: AWS DevOps, Terraform, PMP
- Coding exercises
