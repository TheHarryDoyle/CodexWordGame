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
* 2026-10-16 | Handoff from the performance session at 99% weekly usage (main)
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
* 2026-10-15 | Stats page: Update now under the artwork, Stats rating as a plain heading with one line
* 2026-10-15 | Project state: note the Stats layout revert
* 2026-10-15 | Revert "Stats page: smaller header, uniform control row, Update now under the artwork, rules and debug at the bottom"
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
* 2026-10-15 | Stats page: smaller header, uniform control row, Update now under the artwork, rules and debug at the bottom
* 2026-10-14 | Check Math sources twice per answer, reuse the validated history and refresh the math_adaptive pin
* 2026-10-14 | Record page-load latency findings, the static 304 and Daily health-card deployment, and what remains
* 2026-10-14 | Answer 304 for unchanged static files and keep only the health card in the Daily payload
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
* 2026-10-14 | Save report artwork policy, reminder pictures and Stats presentation updates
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
* 2026-09-24 | Adapt daily targets downward and progress treadmill by weekly half minutes
*   2026-09-24 | Merge remote-tracking branch 'origin/main' into codex/automatic-rosetta-counts
|\  
| * 2026-09-24 | Scale small reminder pictures to fill the display area
| * 2026-09-23 | Clean complete-head reminder cutouts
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
* 2026-09-23 | Anchor Stats circles to each artwork and resume Word Game on return
* 2026-09-23 | Record verified live Stats and saved-round deployment
* 2026-09-23 | Add recorded points to today's running score before day-end adjustments
* 2026-09-23 | Show earned points and current Stats, and preserve certification rounds
| * 2026-09-30 | Codex worktree snapshot: startup-cleanup
| | * 2026-09-30 | Codex worktree snapshot: startup-cleanup
| |/  
|/|   
* | 2026-09-17 | Record verified live deployment of colored Time bars
* | 2026-09-17 | Keep chart deployment notes separate from classification closeout
* |   2026-09-17 | Merge remote-tracking branch 'origin/main' into codex/time-productivity-bars
|\ \  
| * | 2026-09-17 | Record live statistics performance and September history backfill
| * | 2026-09-17 | Merge remote-tracking branch 'origin/main' into codex/stats-history-performance
| |\| 
| | *   2026-09-17 | Merge remote-tracking branch 'origin/main' into codex/calibre-conversion-recovery (codex/email-reports-archive)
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
| | | * 2026-09-16 | Render Hub immediately and bound Avalon dashboard reads
| | |/  
| * | 2026-09-16 | Connect Daily Reading to saved books and simple completion
| * | 2026-09-16 | Add native EPUB reader and optional Calibre bridge
| |/  
* / 2026-09-16 | Preserve approved holistic scoring design
|/  
| * 2026-09-30 | Codex worktree snapshot: startup-cleanup
|/  
| * 2026-09-17 | On codex/email-reports-archive: autostash (refs/stash)
|/| 
| * 2026-09-17 | index on codex/email-reports-archive: 5fcc686 Verify signed Android download and record Hub deployment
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
* 2026-07-21 | Plan personal health composite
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
| * 2026-06-26 | Add AFOQT saved answer review cards
* |   2026-06-26 | [sanitized: merge synthesized-practice feature branch]
|\ \  
| * | 2026-06-26 | [sanitized: enhance synthesized-practice flows]
| |/  
* |   2026-06-26 | [sanitized: merge timed-practice feature branch]
|\ \  
| * | 2026-06-26 | [sanitized: add timed synthesized-practice review flow]
| |/  
* |   2026-06-26 | Merge branch 'codex/math-practice-module'
|\ \  
| * | 2026-06-26 | Split MathPractice module
| |/  
* |   2026-06-26 | Merge branch 'codex/content-ingestion-routes'
|\ \  
| * | 2026-06-26 | [sanitized: add synthesized root-practice routes]
| |/  
* |   2026-06-26 | Merge branch 'codex/wordgame-vocab-stats'
|\ \  
| * | 2026-06-26 | Improve Word Game stats queues
| |/  
* / 2026-06-26 | Add FFmpeg trim for daily voice notes
|/  
| * 2026-06-26 | Checkpoint shared study hub WIP (origin/codex/rescue-shared-wip-20260626)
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
