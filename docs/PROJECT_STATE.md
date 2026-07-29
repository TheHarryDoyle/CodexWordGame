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

The public snapshot retains the original and synthesized questions listed above and the custom learning workflow around them. Optional local content can be supplied separately and is not required for startup.

Live progress, activity databases, tokens, browser profiles, caches, and recovery folders remain outside the public repository.

Optional practice routes remain present. When local content is not configured, their APIs return an explicit empty payload and the browser explains how to configure them.

## Runtime And Persistence

The default runtime files are `data/progress.json` and `data/study_hub.db`. Both are ignored. Tests can redirect them with environment variables and use temporary locations.

The public snapshot must remain usable without private content:

1. Python modules compile.
2. `web_app.py` imports without optional local content.
3. Original AFOQT-style banks retain their validation rules.
4. Optional practice APIs return explicit empty payloads when local content is not configured.
5. Browser routes display a deliberate public-snapshot notice.

## Active Included Practice

- Vocabulary: definition, reverse-definition, sentence, synonym, antonym, review, unseen, and daily modes
- AFOQT-style: Verbal Analogies, Word Knowledge, and Reading Comprehension
- Math: logarithms, factorization, and function transformations
- Roots: Vocabulary Builder root meanings and word families

## Publication Baseline

This reviewed snapshot was derived from the preserved private project history. Preparing it did not modify the private checkout or live deployment.
