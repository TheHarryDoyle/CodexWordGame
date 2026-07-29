# Codex Study Hub: Word Game

Codex Study Hub combines a Pygame vocabulary game with a local web application for vocabulary, math, reading, AFOQT-style practice, daily planning, and optional personal integrations.

> **Public admissions-review snapshot.** Codex Study Hub is a personally deployed study system I design and operate with AI-assisted coding tools. AI assistance was also used to audit and sanitize this copy. The source, tests, custom learning workflow, and functional intent are retained; personal runtime state and deployment-specific material remain private. See the [sanitized rendering of all 166 commits preserved behind the real private branch heads](DEVELOPMENT_HISTORY.md) and the [publication boundary](PUBLIC_REVIEW_SNAPSHOT.md).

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
