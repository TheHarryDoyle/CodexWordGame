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
* 2026-07-22 | Record Hub CodeChef collector acceptance (codex/daily-provider-autofill)
* 2026-07-22 | Run signed CodeChef collector on Hub
* 2026-07-22 | Document CodeChef deployment status
* 2026-07-21 | Track CodeChef dashboard progress history
* 2026-07-21 | Document Hub SSH and activity retrospectives
* 2026-07-21 | Add Daily provider auto-fill
* 2026-07-21 | Plan personal health composite (main)
* 2026-07-21 | Align health dashboard section separators
* 2026-07-21 | Clarify health metrics and collapse workouts
* 2026-07-21 | Fix Google Health daily activity refresh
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
* 2026-07-07 | Clarify health activity load panel
* 2026-07-07 | Improve health sleep and activity load dashboard
* 2026-07-07 | Improve health activity sync
* 2026-07-03 | Label mempool pool hashrate estimate
* 2026-07-03 | Require documentation checks before integration limits
* 2026-07-03 | Tighten Codex agent guardrails
* 2026-07-03 | Normalize F2Pool network status units
* 2026-07-03 | Require F2Pool reward rows for payouts
* 2026-07-03 | Require dated F2Pool payout rows
* 2026-07-03 | Label Avalon network context source
* 2026-07-03 | Use settled F2Pool payouts only
* 2026-07-03 | Use recent valid Avalon rate sample
* 2026-07-03 | Keep Avalon network rows visible
* 2026-07-03 | Hide missing Avalon network context rows
* 2026-07-03 | Add Avalon pool network context
* 2026-07-03 | Make Avalon payout chart selectable
* 2026-07-03 | Fill Avalon payout chart from pool days
* 2026-07-03 | Show Avalon pool-day payout trend
* 2026-07-03 | Show Avalon yesterday value in balance card
* 2026-07-03 | Project Avalon payout to pool reset
* 2026-07-03 | Trim Avalon mining economics rows
* 2026-07-03 | Show Avalon baseline sample freshness
* 2026-07-03 | Report newest Avalon seed row by date
* 2026-07-03 | Refine Avalon history and seed labels
* 2026-07-03 | Clarify Avalon seed and collapse mode history
* 2026-07-03 | Add Avalon baseline audit and mode history
* 2026-07-03 | Clarify Avalon AC runtime metrics
* 2026-07-03 | Refine Avalon miner dashboard readability
* 2026-07-03 | Clarify Avalon miner dashboard metrics
* 2026-07-03 | Autodiscover Avalon scheduler clone folders
* 2026-07-03 | Add read-only Avalon miner dashboard
* 2026-07-02 | Add Rosetta language progress import
* 2026-07-02 | Harden Duolingo progress import
* 2026-07-02 | Use Duolingo streak for progress import
* 2026-07-02 | Calibrate language progress importers
* 2026-07-02 | Add external progress importers
* 2026-07-01 | Use app-matching Google estimated steps
* 2026-07-01 | Replace stale Google step imports
* 2026-07-01 | Use Google Health rollups for steps
* 2026-07-01 | Keep health sleep sources separate
* 2026-07-01 | Combine health sources by metric ownership
* 2026-07-01 | Limit Google Health rollup page size
* 2026-07-01 | Log Google Health sync diagnostics
* 2026-07-01 | Use Google Health physical rollups
* 2026-07-01 | Clarify Google Health API disabled errors
* 2026-07-01 | Use Google Health API daily rollups
* 2026-07-01 | Revert "Add native Fitbit activity summaries"
* 2026-07-01 | Add native Fitbit activity summaries
* 2026-07-01 | Improve health trend point selection
* 2026-07-01 | Label Google API HTTP errors clearly
* 2026-07-01 | Import Google Health aggregate observations
* 2026-07-01 | Load env file values when process env is blank
* 2026-07-01 | Add Google Health OAuth connector
* 2026-07-01 | Use desktop OAuth setup for Google Health
* 2026-07-01 | Prefer Google Health credential names
* 2026-07-01 | Add local HTTPS support for health callbacks
* 2026-07-01 | Add health auto sync and trend dashboard
* 2026-07-01 | Import Withings health observations
* 2026-07-01 | Use request host for Withings OAuth callback
* 2026-07-01 | Add Withings OAuth connection flow
* 2026-07-01 | Group reading library course files
* 2026-07-01 | Document health connector setup
* 2026-07-01 | Make health baseline automation-first
* 2026-07-01 | Add health baseline lab
* 2026-06-30 | Limit reading library scan to book files
* 2026-06-29 | Add local reading library scanner
* 2026-06-29 | Document local reading workspace plan
* 2026-06-29 | Add AFOQT linked word encounter counts
* 2026-06-29 | Add Khan Academy nightly import
* 2026-06-29 | Simplify daily goal and track word game time
* 2026-06-29 | Fix duplicate word game answer clicks
*   2026-06-26 | Merge branch 'codex/afoqt-practice-module'
|\
| * 2026-06-26 | Add AFOQT saved answer review cards (codex/afoqt-practice-module)
* |   2026-06-26 | [sanitized: merge synthesized-practice feature branch]
|\ \
| * | 2026-06-26 | [sanitized: enhance synthesized-practice flows] (codex/certifications-practice)
| |/
* |   2026-06-26 | [sanitized: merge timed-practice feature branch]
|\ \
| * | 2026-06-26 | [sanitized: add timed synthesized-practice review flow] (codex/gre-practice-module)
| |/
* |   2026-06-26 | Merge branch 'codex/math-practice-module'
|\ \
| * | 2026-06-26 | Split MathPractice module (codex/math-practice-module)
| |/
* |   2026-06-26 | Merge branch 'codex/content-ingestion-routes'
|\ \
| * | 2026-06-26 | [sanitized: add synthesized root-practice routes] (codex/content-ingestion-routes)
| |/
* |   2026-06-26 | Merge branch 'codex/wordgame-vocab-stats'
|\ \
| * | 2026-06-26 | Improve Word Game stats queues (codex/wordgame-vocab-stats)
| |/
* / 2026-06-26 | Add FFmpeg trim for daily voice notes (codex/daily-operations-voice-obsidian)
|/
| * 2026-06-26 | Checkpoint shared study hub WIP (codex/rescue-shared-wip-20260626)
|/
* 2026-06-26 | [sanitized: improve daily notes and synthesized-practice workflow]
* 2026-06-24 | [sanitized: expand synthesized question coverage]
* 2026-06-24 | [sanitized: add synthesized question workflows]
* 2026-06-23 | Record external study course roadmap
* 2026-06-23 | Import shared chats and add adaptive math drills
* 2026-06-23 | Add daily study tracking and transformations
* 2026-06-23 | Start routine timers when opening sites
* 2026-06-23 | Fall back to CPU for Whisper transcription
* 2026-06-23 | Add Daily Operations and reading notes
* 2026-06-22 | Complete AFOQT reading comprehension phase
* 2026-06-22 | [sanitized: complete root-based and verbal integration]
* 2026-06-22 | [sanitized: add local practice sampler]
* 2026-06-22 | [sanitized: add root-practice ledger]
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
