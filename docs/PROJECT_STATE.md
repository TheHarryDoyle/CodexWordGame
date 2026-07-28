# Public Project State

## Scope

This document describes the public review snapshot, not the private working installation.

The snapshot includes the vocabulary game, Study Hub server/client, original AFOQT-style practice, math practice, reading and daily-workspace code, optional integration code, reproducible content builders, and tests.

## Content Boundary

Included:

- 1,187 base vocabulary entries
- 1,008 Vocabulary Builder entries
- 250 original AFOQT-style Verbal Analogies questions
- deck-generated Word Knowledge questions
- original Reading Comprehension content
- original math and root-practice content

Not included:

- commercial GRE or certification question banks
- source-locked sample banks, derived assets, or source provenance
- live progress, activity databases, tokens, browser profiles, caches, or recovery folders

Optional-bank routes remain present. Missing content produces an explicit unavailable payload and an explanatory browser view.

## Runtime And Persistence

The default runtime files are `data/progress.json` and `data/study_hub.db`. Both are ignored. Tests can redirect them with environment variables and use temporary locations.

The public snapshot must remain usable without private content:

1. Python modules compile.
2. `web_app.py` imports with omitted banks absent.
3. Original AFOQT-style banks retain their validation rules.
4. Optional-bank APIs return empty/unavailable payloads.
5. Browser routes display a deliberate public-snapshot notice.

## Active Included Practice

- Vocabulary: definition, reverse-definition, sentence, synonym, antonym, review, unseen, and daily modes
- AFOQT-style: Verbal Analogies, Word Knowledge, and Reading Comprehension
- Math: logarithms, factorization, and function transformations
- Roots: Vocabulary Builder root meanings and word families

## Publication Baseline

The snapshot was derived from private commit `c3d0ec6680956bb227d7ffc64f8da9dcaefe9087`. The private checkout and live Hub were not modified while preparing it.
