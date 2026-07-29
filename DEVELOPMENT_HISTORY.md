# Codex Study Hub Development History

This document is a public-safe rendering of the complete Git history preserved in the private Codex Study Hub repository. It shows every commit reachable from the real branch heads, including dates, commit subjects, branch tips, forks, and merges. Commit hashes, author metadata, emails, and private deployment details are omitted.

AI assistance was used to extract, verify, sanitize, and format this graph. Most subjects below are the original Git commit subjects. A small number that described non-public source material are replaced with bracketed summaries. Branch names are retained because they are necessary to understand the real topology.

## Project Arc

Codex Study Hub has the broadest and most iterative history in this portfolio. It began as a desktop vocabulary game, became a local web study hub, and then accumulated math, reading, daily planning, personal integrations, language-study workflows, and deployment automation through regular use. The June 26 graph records a genuine parallel-development and merge cycle. Later commits show repeated test, correction, and acceptance work against the personal deployment rather than a single generated upload.

## How to Read the Graph

- `*` is one unique commit.
- Vertical and diagonal lines show parent relationships.
- A branch name in parentheses marks the preserved tip of that branch.
- A line with two parents is an actual merge commit.
- The graph runs from newest to oldest.
- GitHub-generated pull-request refs are explained separately because a synthetic PR merge is not evidence that a branch reached `main`.

## Branch and Merge Summary

All June 26 feature branches began from the same base: `[sanitized: improve daily notes and synthesized-practice workflow]`.

| Branch | Preserved tip | Result |
|---|---|---|
| `main` | 2026-07-21, `Plan personal health composite` | Canonical preserved line with 159 commits and six actual June 26 merge commits. |
| `codex/daily-operations-voice-obsidian` | 2026-06-26, `Add FFmpeg trim for daily voice notes` | Incorporated first as the new main-line base. Its tip became the first parent of the next merge, so no dedicated merge commit exists. |
| `codex/wordgame-vocab-stats` | 2026-06-26, `Improve Word Game stats queues` | Merged with an actual two-parent merge commit. |
| `codex/content-ingestion-routes` | 2026-06-26, sanitized as `add synthesized root-practice routes` | Merged with an actual two-parent merge commit. |
| `codex/math-practice-module` | 2026-06-26, `Split MathPractice module` | Merged with an actual two-parent merge commit. |
| `codex/gre-practice-module` | 2026-06-26, sanitized as `add timed synthesized-practice review flow` | Merged with an actual two-parent merge commit. |
| `codex/certifications-practice` | 2026-06-26, sanitized as `enhance synthesized-practice flows` | Merged with an actual two-parent merge commit. |
| `codex/afoqt-practice-module` | 2026-06-26, `Add AFOQT saved answer review cards` | Merged with an actual two-parent merge commit. |
| `codex/rescue-shared-wip-20260626` | 2026-06-26, `Checkpoint shared study hub WIP` | Preserved one commit outside `main`; never merged. |
| `codex/daily-provider-autofill` | 2026-07-22, `Record Hub CodeChef collector acceptance` | Six commits beyond the July 21 `main` tip; not merged into real `main`. GitHub preserved only a synthetic PR merge preview. |

The six real June 26 merge commits occurred in this order:

1. Word Game statistics
2. Content-ingestion and root routes
3. Math module
4. Timed-practice module
5. Synthesized-practice flows
6. AFOQT practice

## Complete Sanitized Git Graph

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

## Pull-Request Metadata

The preserved pull-request head is an exact alias of `codex/daily-provider-autofill` and adds no commit. GitHub also preserved one synthetic two-parent merge preview between that branch and `main`. The preview is not reachable from either real branch head and did not alter `main`, so it is excluded from the graph above.

Sanitized synthetic subject:

```text
2026-07-22 | GitHub synthetic PR merge snapshot
```

## Completeness Check

- Unique commits reachable from real branch heads: 166
- Commits reachable from `main`: 159
- Additional real commits outside `main`: 7
- Additional commits on `codex/daily-provider-autofill`: 6
- Additional commits on the rescue branch: 1
- Actual merge commits: 6
- Commit entries shown in the graph: 166
- GitHub-generated synthetic PR merge objects outside the real branch heads: 1
- Unique commits across every preserved ref: 167

The complete private repository remains the source of truth. This document is a readable history summary, not a replacement Git history.
