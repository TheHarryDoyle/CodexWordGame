# AFOQT Verbal Analogies Audit

## Public Bank

The public snapshot contains 250 original AFOQT-style questions in `data/afoqt_verbal_analogies.json`. It does not include source-locked supplements.

Structural checks require:

- unique IDs, prompts, and correct pairs
- exactly five distinct A-E choices
- one valid answer key per question
- balanced correct-answer positions
- relationship, distractor, and explanation metadata
- enough questions for a 25-question timed section

The bank covers 13 relationship families. Two curated expansions use 400 reviewed synonym and antonym pairs from the included vocabulary metadata.

## Runtime Boundary

The API exposes prompts and choices but keeps answer keys server-side until an answer is submitted. AFOQT-style attempts use the shared activity store. Vocabulary credit is limited to explicitly eligible included deck terms.

The candidate ledger is generated only from public vocabulary sources, and generation never reads or writes `data/progress.json`.
