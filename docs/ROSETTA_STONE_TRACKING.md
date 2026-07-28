# Rosetta Stone Spanish Tracking

Codex Study Hub treats Rosetta Stone as one permanent Spanish (Latin America)
routine. The primary rule is one ordinary Start-to-Finish session: **Start
Rosetta** begins the server timer, and closing the Rosetta tab on a supported
desktop browser finishes it when the learner returns to the Hub. The explicit
finish button is always available for phones, reloads, blocked popups, or a lost
tab handle. The Hub does not inspect or claim a particular lesson or plan card.
After Rosetta, Spanish Voice has its own one-click completion. Saving a Voice
transcript for Gemma and Obsidian is useful but optional.

The **I already studied on phone** action remains available when study happened
outside a session started from the Hub.

## Machine Roles

- `[Hub PC]` Runs Codex Study Hub, stores events, runs local processing, and
  exports to Obsidian. It is not used for Rosetta, ChatGPT/Grok Voice,
  microphone input, or interactive browser work.
- `[Study PC]` Is the user's VA/VE computer and primary desktop study device.
  Rosetta desktop study, ChatGPT/Grok Voice, any optional transcript handoff,
  and client-side browser behavior run here.
- `[Phone]` May be used for Rosetta mobile study, ChatGPT/Grok Voice, and Study
  Hub access.
- The Study PC and phone access the Hub over the home LAN or Tailscale.

No step in this workflow may require audio or interactive browser use on the
Hub PC. The optional focus helper's loopback-only transport does not match this
topology and is not required by the finished Start/Finish workflow.

## Daily card workflow

Rosetta does not reuse the generic routine bookkeeping form. The learner never
has to type a current position, next step, quantity, or session note.

1. `[Study PC]` or `[Phone]` **Start Rosetta** opens the official plan page and
   starts the Hub-hosted session.
2. `[Study PC]` Closing the Rosetta tab and returning finishes the exact active
   session when the browser preserves the child-tab handle. `[Phone]`, or any
   desktop recovery case, uses **I finished with Rosetta**. **I already studied
   on phone** records a real session that was started outside the Hub.
3. The separate Spanish conversation section stays available after completion.
   `[Study PC]` or `[Phone]` **Start Spanish Voice** opens the existing
   ChatGPT Spanish Project and copies a short natural-conversation starter.
   Paste it once and start Voice on that client device. The first question asks
   what the learner just practiced or remembers from Rosetta, then uses that
   answer naturally; not remembering simply continues the conversation.
4. `[Study PC]` or `[Phone]` When Voice ends, choose **I finished Spanish
   Voice**. This is the normal one-click finish and does not require a
   transcript.
5. Optional: expand **Spanish conversation archive**, paste the complete new
   conversation or load a local `.txt`/`.md` transcript, and select
   **Organize & save new transcript**. `[Hub PC]` performs the Gemma processing
   and export. Once a transcript is stored, **Rebuild review from stored
   transcript** reruns Gemma and the safe export without another paste or file.

## Spanish Conversation Notes

The Rosetta card keeps a separate Spanish conversation handoff visible only
after the Rosetta session is completed. The launch action
opens the configured Spanish Project and copies a stable starter that asks for
natural conversation instead of flashcards, translation questions, or
vocabulary testing. It does not claim a current Rosetta Unit or Lesson. The
starter explicitly suppresses the learner's normal timestamp instruction so
Voice does not read a date and time aloud. It also asks for short level-matched
Spanish, English clarification when requested, and accurate correction without
unsupported claims of mastery. Its opening continuity question connects the
conversation to whatever the learner actually remembers from the preceding
Rosetta session without claiming a Unit, Lesson, or completion detail.

The daily finish and the optional note are deliberately separate. **I finished
Spanish Voice** records that the conversation happened. It does not claim that
a transcript was saved or reviewed. The optional section accepts a direct paste
into its text box or a local `.txt`/`.md` transcript, then sends the source to
the Hub for Gemma and Obsidian. There is no extra **Use copied chat** step: when
the optional path is used, paste directly and save. After that one save, the Hub
can rebuild the review from its stored source without exposing the transcript
in an API response. An explicitly selected completed Rosetta session remains
rebuildable even after it is older than yesterday; only the no-ID automatic
Daily fallback is limited to today or yesterday. The Hub does not navigate, download, or extract the
signed-in ChatGPT conversation page.

The two records remain explicit: Voice can be complete with no transcript, and
a transcript can be absent even after Voice completion. When the learner does
save a full Voice transcript, that transcript is also sufficient evidence to
mark Voice complete, so the optional archive path never requires a second
finish click. Older saved conversations receive the same redacted completion
status without rewriting their original transcript.

Saving the transcript attaches it to the existing Rosetta session from today
or yesterday, so a conversation that crosses midnight is not discarded. It does
not create another Rosetta completion, add focused seconds, or alter
`data/progress.json`. Duplicate submissions are ignored by content hash. Source
text over 120,000 characters is rejected explicitly instead of being silently
cut off. A duplicate request does not rerun Gemma or rewrite Obsidian; use the
dedicated rebuild control when a fresh review is wanted.

Local Gemma runs a route-specific three-stage review: extract transcript
evidence, audit Spanish and coach claims, then render a concise study aid. For a
direct-fit session, the audit sees both the raw transcript and extracted ledger
so an extraction mistake can still be caught. Longer sessions preserve bounded
chunk labels and exact quoted spans through reduction. The final note separates
what the learner produced from what the coach supplied, labels possible ASR
errors, covers useful function or "glue" words and sentence frames, permits only
defensible memory connections, and ends with exactly three concrete targets.
It must not invent Rosetta lesson content, pronunciation evidence, mastery,
quizzes, or flashcards. `CODEX_SPANISH_LM_SOURCE_CHARS` defaults to 12,000
characters and is safely clamped. `CODEX_SPANISH_LM_CONTEXT_TOKENS` defaults to
16,384 and must match the context configured for the model currently loaded in
LM Studio; overrides below the supported 8,192-token minimum are clamped to
8,192. The Hub validates all nine headings,
the correction-list shape, the 500-word limit, and exactly three next targets.
It retries blank visible model output once, then reports only sanitized response
metadata if the retry is also blank. It retries one malformed final draft, then
keeps the previous stored review if the replacement still fails validation or
export. Blank intermediate reductions are rejected rather than silently
dropping evidence. A failed replacement remains visibly marked **Review rebuild
pending** after a page reload until a rebuild is committed. Gemma output is
stored separately from the user-provided transcript. If Gemma is unavailable,
the complete transcript remains saved for a later rebuild.

When `CODEX_OBSIDIAN_VAULT` points to the vault on the Hub computer, the note is
written under `2 - Source Material/Spanish/Conversations/`. Set
`CODEX_OBSIDIAN_SPANISH_FOLDER` to a different relative vault folder if needed.
Spanish save/rebuild requests are serialized on the Hub, and note publication
uses a same-folder temporary file plus atomic replacement. A missing vault or a
failed database path update leaves the prior review/note intact and keeps the
replacement pending instead of reporting a stale note as ready.
With the default folder, an actual `python web_app.py` Hub startup migrates Markdown under the legacy
`6 - Full Notes/Spanish/` tree into `2 - Source Material/Spanish/`, preserving
relative folders and file contents. It never overwrites an existing destination
note, and matching session markers update the stored Obsidian link. An explicit
custom Spanish folder disables that automatic legacy move. Importing the Python
module or constructing the note processor does not move vault files, so test
discovery cannot trigger the migration.
The note contains both **Conversation Review** and **Full Conversation
Transcript**. A re-export replaces only the recorded file inside that Spanish
folder when it contains the matching full session marker and its generated
checksum proves the note has not been manually edited. Otherwise a new unique
filename is used so Obsidian edits are preserved.

## Verified Study PC Run

The real Study PC workflow was exercised on 2026-07-20. The Hub recorded:

- one completed Rosetta session lasting 8 minutes 9 seconds;
- one Spanish Voice conversation lasting 7 minutes 38 seconds; and
- one linked Obsidian export for that transcript.

The Daily UI confirmed the redacted conversation and export status. Subsequent
inspection of the generated Markdown found that the first review was not good
enough: it credited coach-supplied language to the learner, treated possible
speech-recognition substitutions as definite errors, and overstated successful
communication and mastery. The new three-stage contract addresses those exact
failures, and **Rebuild review from stored transcript** lets the stored session
use it after the Hub is updated. The first live rebuild migrated the original
note into Source Material, then safely left it unchanged when Gemma returned no
visible stage-1 evidence. Transcript capture remains outside ordinary daily
completion.

## Planned Rosetta Mapping And Local Voice Phase

**Status: planning and evidence gathering only. Nothing in this section is
implemented or authorized for deployment yet.** The current no-form Rosetta and
Spanish Voice workflow remains unchanged while this study runs.

### Observed baseline

The 2026-07-20 Rosetta screenshots establish the following starting evidence:

- **Home:** `Basics and Beyond`, Week 1 / Day 2, Lesson 1 **Basic sentences**;
  Vocabulary and Grammar are completed, while Pronunciation is pending.
- **Explore All Content:** Unit 1 **Language Basics**, Lesson 1 **Basic
  sentences**; Core Lesson, Vocabulary, and Grammar are completed, while Reading
  is pending.
- **My Reports:** Spanish (Latin America), Level 1, Unit 1 > Lesson 1. The page
  exposes activity status, score, last attempt, and time spent. The observed
  rows show Core Lesson completed Jun 24 (12 minutes), Vocabulary completed Jul
  18 (1 minute), Grammar completed Jul 20 (6 minutes), and Summary in progress
  Jul 20 (20 minutes). These are progress metadata; My Reports does not
  reveal the actual words or grammar taught.
- **Plan Overview:** `Basics and Beyond` is a six-week plan with five assigned
  days per week and a 30-minute daily target.
- **Explore All Content:** the curriculum browser separately exposes 20 units.

The six-week plan schedule and the 20-unit curriculum are different axes. No
conversion between them is assumed, and no course-duration forecast is valid
until the project defines whether "finished" means finishing the selected plan,
the 20-unit curriculum, a proficiency target, or some combination. No prior
21.5-week estimate is retained.

### Empirical mapping study and decision gate

For the next 10-14 plan assignments the learner actually completes, collect a
small observation record containing:

- plan name, plan week, and plan day;
- curriculum unit, lesson number, and lesson title;
- activity type, explicit status, score, last attempt, and time spent;
- source page (`Home`, `Explore All Content`, or `My Reports`); and
- capture timestamp.

Join the three pages only after repeated observations validate the relationship
among plan assignment, unit, lesson, and activity. Preserve missing fields as
missing rather than inferring them. Treat completed activities whose last-attempt
date predates the current plan assignment as older history, not evidence that
today's assignment was completed.

Any future mapped completion signal must use Rosetta's explicit activity state.
The 30-minute plan target is scheduling guidance, not a completion proxy;
focused time and `evidence_count` are never lesson/activity completion. The
current optional focus helper remains development instrumentation, and its
30-minute routine-credit behavior must not be reused for mapped completion.

A future conversation handoff may use a validated lesson title or topic as
context, but it must not claim that My Reports disclosed the lesson's actual
vocabulary or grammar. Actual lesson content may be attached only from a
compliant, explicit source. Until that source exists, the conversation should
continue to ground itself in what the learner says they remember.

After 10-14 observations, stop and assess whether the mapping produces tangible
conversation value. At that gate, choose the smallest compliant capture method
that supports the demonstrated value. Do not build a large Chrome extension or
account-automation path before this evidence exists.

### Local voice-provider phase

The first local prototype is push-to-talk, with the microphone/UI remaining on
the Study PC or phone and Study Hub owning timer, state, and logging. The compute
target is the machine with the 8 GB RTX 2080; confirm that host during design
rather than moving microphone interaction onto the Hub PC. Keep lighter speech
components on CPU or run GPU-heavy components sequentially to stay within VRAM.

Planned provider roles:

- Gemma in LM Studio for dialogue and coach decisions;
- Speaches with faster-whisper for speech-to-text;
- Kokoro or Piper for the first text-to-speech slice, with Qwen3-TTS 0.6B as a
  later quality experiment;
- Silero VAD for turn boundaries; and
- Study Hub for push-to-talk controls, timing, session state, and activity logs.

During development, `[Study PC/VE]` may use LM Link to reach the model loaded in
LM Studio on `[Hub PC]`. Starting the temporary LM Studio server on VE exposes a
VE-local OpenAI-compatible endpoint for private prompt, schema, and formatting
tests while inference still runs on the Hub model. This avoids repeated Hub
pull/restart cycles while the harness itself is being refined. Run those tests
without a live activity store or Obsidian export, stop the temporary VE server
afterward, and do not mistake this bridge for deployment: final acceptance still
requires the committed code to be pulled on the Hub, its Python server restarted,
and the stored transcript rebuilt through the real Study Hub route.

Use Sottaku as an integrated learner-state and spaced-review product reference,
not as an automatic dependency or a reason to turn the experience into drills.
FSRS may later schedule review of items the learner demonstrably struggled to
produce or understand. The primary Spanish experience remains
conversation-first, not flashcard-first.

## ChatGPT Automation Boundary

As checked on 2026-07-20, the current OpenAI Terms of Use prohibit automatic or
programmatic extraction of data or output. Therefore the project does not run a
scheduled Playwright job against the learner's signed-in ChatGPT conversation.
This is a current service constraint, not a claim that browser automation is
technically impossible. Reference:
`https://openai.com/policies/terms-of-use/`.

The normal workflow remains low-friction despite that boundary: finishing
Spanish Voice is one click and requires no transcript. Gemma/Obsidian capture
is an optional, user-initiated archive step. The supported account-backup path
is an occasional ChatGPT data export, not a per-session automation. A future
Realtime API workflow could provide browser/mobile audio and streaming
transcripts directly to Study Hub, but it would be a separate metered API app
and would not automatically reuse the existing consumer ChatGPT Project and
its conversation history.

## Optional Focus Helper

Rosetta Stone documents the consumer `Your Plan` surface, but no personal
Classic progress API, webhook, or completion export was found. Its website and
TOTALe terms also restrict automated extraction and nonstandard navigation
agents. The older local Playwright report scraper is therefore retired rather
than scheduled.

The optional development helper never reads page content. It observes only whether the
focused Chrome window's active tab has the exact hostname
`totale.rosettastone.com`.

Official references checked for this decision:

- Your Plan: `https://support.rosettastone.com/all-about-our-your-plan-feature/`
- Recommended practice time: `https://support.rosettastone.com/time-spent-learning-a-new-language/`
- Website terms: `https://resources.rosettastone.com/CDN/us/pdfs/eulas/US_terms_and_conditions.pdf`
- TOTALe terms: `https://resources.rosettastone.com/CDN/us/pdfs/eulas/totale-rworld-terms-of-use-eng.pdf`

## Optional Helper Limitation

The checked-in helper posts only to `http://127.0.0.1:8000`. That works only
when Chrome and the Hub server run on the same computer. The real deployment is
different: Chrome runs on the Study PC and the server runs on the Hub PC. Loading this
version on the Study PC cannot report to the Hub, and the user must not be asked to study
or run Chrome on the Hub PC to work around that mismatch.

This does not block normal use. The Study PC uses tab-close completion or the
explicit finish button, and the phone uses the explicit finish or already-studied
action. A same-computer loopback helper setup may be used by developers as a code
smoke test only; it is not the user's operating workflow.

## Data And Completion Boundary

- The current development helper sends `{local_date, focused_seconds}` to
  `http://127.0.0.1:8000/api/daily/rosetta-focus`.
- The endpoint accepts this heartbeat only from the local Chrome helper or a
  non-browser process on the same computer, and accepts only today or yesterday.
- `routine_focus_daily` stores the highest reported focused-second total for
  that date, so retries cannot double count.
- If the optional helper reaches 30 minutes in a same-machine development test,
  the Hub completes an existing active Rosetta timer or creates one completed
  Rosetta session with quantity `1`.
- Session details explicitly say `active_time_not_lesson_content` and
  `progress_json_impact: none`.
- The helper has no content script and never reads DOM text, form fields,
  cookies, credentials, Rosetta storage, or lesson results.
- A Rosetta login or redirect page does not count because its hostname is not
  `totale.rosettastone.com`.

The `/daily` Rosetta card centers the ordinary session state and shows optional
focus data only after a helper heartbeat exists. In the real Study-PC/Hub
topology, no heartbeat from the current helper is expected because loopback
points back to the Study PC. Do not diagnose that expected mismatch as a
disabled extension or ask the user to move study to the Hub PC.

## Login Or Spinning Page

The public Rosetta login edge can be available while an authenticated page or
browser session still has trouble. A login or redirect page on another hostname
does not count. Because the helper deliberately does not inspect page content,
it cannot distinguish a usable lesson from a spinner that remains on
`totale.rosettastone.com`; switch away from or close that tab during an outage
so the time is not counted. The UI continues to label the evidence as active
time rather than lesson completion. Rosetta's official troubleshooting
recommends the root login page, signing out of other sessions, disabling content
filtering, and clearing Rosetta site cache/cookies when access remains stuck.
