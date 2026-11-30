# Public Review Snapshot

Prepared: 2026-07-27

## Context and AI Assistance

Codex Study Hub is a personally deployed study system that I design and operate for my own learning workflow. I set the goals, study rules, and deployment requirements and evaluate the system in regular use; AI-assisted coding tools were used during implementation, testing, documentation, and iterative review. AI assistance was also used to audit and sanitize this public snapshot and to create the linked sanitized development history.

The public repository began as a sanitized snapshot and keeps a deliberately short, publication-only history. The private working history includes deployment-specific documentation, local configuration context, and private runtime references, so this public copy uses a reviewed snapshot rather than replaying that history. It preserves the application's architecture, source, tests, original and synthesized practice, persistence design, custom learning workflow, and functional intent.

The project can run after its dependencies are installed. Optional integrations require the reader's own credentials, environment configuration, and compatible local services; it is not a turnkey copy of my personal deployment.

## Preserved Development History

[`DEVELOPMENT_HISTORY.md`](DEVELOPMENT_HISTORY.md) renders all 990 commits (refreshed November 30, 2026) reachable from the real branch heads with their dates, public-safe subjects, and actual parent relationships. It shows the June 26 branch fan-out and six real merges, the line incorporated without a dedicated merge commit, the unmerged rescue checkpoint, and the later six-commit provider branch whose GitHub PR merge was only synthetic. Hashes, author metadata, emails, and private deployment details are omitted.

## Publication Boundary

The snapshot retains the original and synthesized questions included here and the custom learning, scoring, review, reading, planning, and persistence workflows around them. Optional local content is not required for startup; its loaders and browser routes handle an unconfigured installation explicitly.

Real progress, SQLite databases and sidecars, environment files, OAuth tokens, browser profiles, caches, audio, and recovery folders remain private. `data/progress.example.json` is an empty synthetic schema example and is safe to publish.

The complete personal repository remains preserved privately. This public snapshot is not the deployment remote used by the live Study Hub.

Copyright (c) 2026 Harrison Doyle. All rights reserved.
