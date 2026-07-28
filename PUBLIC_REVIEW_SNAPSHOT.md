# Public Review Snapshot

Prepared: 2026-07-27

Base private commit: `c3d0ec6680956bb227d7ffc64f8da9dcaefe9087`

## What This Copy Is

This is a temporary, sanitized review copy of Codex Study Hub. It is designed to show the application's architecture, original study content, persistence model, tests, and user experience without publishing local runtime state or restricted question material.

## What Was Omitted

- commercial GRE and certification question banks
- source-locked sample banks, derived images, provenance reports, and importer/build scripts for those sources
- internal agent handoff instructions

The optional routes were not allowed to become startup hazards. Their loaders tolerate absent local files, their APIs identify the content as unavailable, and their browser views explain the public-snapshot boundary.

## What Was Not Touched

The private checkout, live Hub, GitHub repository visibility, runtime progress, and activity database were not modified while producing this working tree.

## Reversibility

The original state is recoverable from the base commit above. This snapshot should be published as its own review branch or repository; it should not replace the private working installation or be pulled onto the Hub.

## Runtime Data Rule

Real progress, SQLite databases and sidecars, environment files, OAuth tokens, browser profiles, caches, audio, and recovery folders must remain untracked. `data/progress.example.json` is an empty synthetic schema example and is safe to publish.

Copyright (c) 2026 Harrison Doyle. All rights reserved.
