# Khan Academy Daily Tracking

## Current Safe Path

Codex Study Hub tracks Khan Academy as a local Daily Operations routine. Khan work is stored in `data/study_hub.db` as routine sessions and does not touch `data/progress.json`, vocabulary mastery, vocabulary accuracy, spaced-repetition scheduling, or missed-word state.

On 2026-06-29, the logged-in Khan Academy Progress page was checked through the user's Chrome session. Ten paginated Progress pages, 100 visible rows, all used the same six-cell table structure: activity/course, date, level, change, correct/total problems, and time minutes. Sampled courses included Algebra 2, Trigonometry, High school geometry, Precalculus, Arithmetic, and AP/College Calculus BC. The automatic path should therefore read table rows directly from the DOM and use copy-paste parsing only as a manual fallback.

The Daily page supports two local Khan flows:

- Start a Khan timer from `/daily`, then log the completed lesson or practice set.
- Backfill missing days by pasting the Khan Progress table into the Khan card. The importer recognizes Khan's multi-line activity rows, ignores zero-minute rows, sums same-day activity into one completed Khan day, and keeps the activity titles in the session note. Simple rows also work when they include a date, a duration, and optional topic or note, for example:

```text
2026-06-29 | 42 min | High school geometry | circles and trig
Jun 29 1 hr 15 min Trigonometry identities
Yesterday 30m Algebra 2 equations
```

The importer creates completed Khan sessions only for dates that do not already have a completed Khan session. This avoids double-counting days that were already logged manually or imported earlier. Imported sessions retain the original row, topic label, minute count, and an explicit `progress_json_impact: none` marker.

## API And Account Boundary

The old public Khan Academy API has been removed/archived. Khan's archived API README says usage-time fields were deprecated and the old API endpoints were scheduled for removal in 2020, with newer usage-time reports available through the Progress tab and Teacher Tools: <https://github.com/Khan/khan-api>. There is not currently a Study Hub integration that stores Khan credentials, types passwords, changes Khan account state, or imports anything beyond the visible Progress table.

This is deliberate. The Progress page is useful, but authenticated browser automation is more brittle and more sensitive than normal local study tracking. The supported automatic path is therefore limited to reading visible Progress rows from a dedicated logged-in browser profile, or later ingesting any official export the learner provides.

## Local Nightly Importer

The preferred automatic path is the local script `scripts/import_khan_progress.py`. It uses Playwright with an isolated browser profile under `data/khan_browser_profile/`, opens only the Khan Progress page, reads the visible table, and imports normalized rows through the same Daily Operations Khan importer. It does not use Codex tokens, Gemma, stored passwords, or the user's normal Chrome tab group.

Install the optional dependency once on the always-on Hub computer:

```powershell
python -m pip install -r requirements_khan.txt
```

Set up login once:

```powershell
python scripts\import_khan_progress.py --setup-login
```

That opens a dedicated browser profile. Log into Khan Academy normally and wait until the Progress table is visible. If Khan later expires the session, rerun the same setup command.

Test without writing to `study_hub.db`:

```powershell
python scripts\import_khan_progress.py --dry-run
```

Register the nightly 11:50 p.m. Windows task:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup_khan_import_task.ps1
```

If the task computer needs a specific Python path, pass it explicitly:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup_khan_import_task.ps1 -Python "C:\Path\To\python.exe"
```

Each run writes `data/khan_import_status.json`. The Daily page reads that file and shows the latest success or failure. If Khan asks for login, MFA, CAPTCHA, or the table changes, the script fails closed and records that manual login or review is needed.

If a nightly run is missed, backfill a specific date without using Codex:

```powershell
python scripts\import_khan_progress.py --date 2026-06-29
```

The importer should:

1. Use only the dedicated logged-in Khan browser profile.
2. Never type or store Khan credentials.
3. Open only the Khan Progress page.
4. Read visible DOM table rows for the day ending at the 11:50 p.m. run.
5. Follow **Next** while rows still include that date, with a ten-page safety cap.
6. Normalize matching rows into date/minutes/course/activity facts and import them with `DailyOperationsStore.import_khan_activity_text`.
7. Verify `data/progress.json` is unchanged when that file exists.
8. Fail closed if Khan asks for login, MFA, CAPTCHA, or if the table shape changes.

The earlier Codex app automation was useful as a proof-of-concept and was paused on 2026-06-29. The local Windows scheduled task should replace it for normal use so nightly imports do not consume Codex tokens.

If Khan Academy later provides an official learner activity export or documented API for personal progress, that should replace browser automation. The importer is intentionally shaped around normalized date/minute/topic rows so an official export can feed the same local persistence layer without changing Daily Operations.
