# AFOQT Reading Comprehension Audit

Last verified: 2026-06-22.

## Current Format

Pearson VUE's official AFOQT page describes Reading Comprehension as 25 questions in 24 minutes. It measures the ability to understand both stated and implied passage meaning:

`https://www.pearsonvue.com/us/en/afoqt.html`

The Study Hub timed mode follows that count and limit. All active passages and questions are original unofficial practice and are not operational test material.

## Rejected Source Bank

The earlier local AFOQT trainer claimed 150 Reading Comprehension rows. Its generator used only five short passages, cycled through six generic prompt forms, and reused the same small distractor list across unrelated passages. Each passage therefore appeared about 30 times, and several answer explanations did not depend on the actual passage.

That bank was rejected rather than imported. Its rows are not active and cannot affect activity or vocabulary progress.

## Active Bank

`data/afoqt_reading_comprehension.json` contains:

- 10 distinct original passages
- 50 distinct questions
- two complete 25-question section pools
- five answer choices per question
- exactly 10 correct answers in each A-E position
- 10 questions in each audited reading skill

Each passage has one question from every skill family:

- main idea
- stated detail
- inference
- vocabulary in context
- author purpose or passage structure

Every item includes a concise explanation tied to passage evidence. The bank loader rejects blank or repeated IDs, short passages, missing skill families, duplicate choices, invalid keys, missing explanations, unbalanced answer positions, and unbalanced skill coverage. Correct choices and explanations are omitted from the question-list API.

## Practice Modes

- Guided Study: 10 untimed questions, prioritizing passages with unseen items or previous misses
- Target Weak Reading Skills: 10 questions weighted toward the two lowest recorded skill families
- Timed Section: 25 questions in 24 minutes, grouped as five complete passages

Untimed answers advance immediately and retain the prior explanation. Timed answers defer feedback until the after-action review. The review includes the final response, skill breakdown, missed questions, correct questions, and a Markdown tutoring export.

## Learning And Persistence

Reading events use module `afoqt` and section `reading_comprehension` in `data/study_hub.db`. Events retain mode, question skill, passage ID and title, selected and correct choices, difficulty, response time, and whether a vocabulary term was explicitly tested.

Reading performance never changes vocabulary accuracy. Only vocabulary-in-context questions may use the existing conservative credit bridge:

- correct: `0.25` partial credit to the one explicitly tested deck word
- wrong: exposure only, with no mastery penalty
- all other reading questions: no vocabulary credit or exposure

`data/progress.json` remains the source of truth for resulting vocabulary mastery. `data/study_hub.db` retains separate reading skill evidence.

## Verification

Tests cover bank size, passage size, skill balance, answer-position balance, unique choices, hidden answer keys, run-selection sizes, existing vocabulary linkage, API recording, conservative vocabulary credit, and live progress-file protection.
