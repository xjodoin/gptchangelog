---
title: GPTChangelog
description: Generate validated, source-grounded changelogs from Git history.
---

# GPTChangelog

GPTChangelog generates source-grounded release notes from Git history while keeping release mechanics deterministic and safe.

## What it does

- Validates the requested Git range before contacting a model
- Includes the root commit correctly for first releases
- Classifies conventional and inferred commit types
- Calculates the next semantic version locally
- Processes commit messages with GPT-6 Luna, then requests one release-note draft
- Requires source commit IDs for generated entries
- Renders consistent English, French, or Spanish Markdown
- Rejects malformed or duplicate releases
- Updates changelog files atomically
- Produces clean Markdown or JSON for CI pipelines

## Models

GPT-6 Luna first processes commit messages using its default reasoning effort.
Both providers use GPT-6.2 Sol for the default `balanced` profile and GPT-6.2 Astra for `quality`.

```bash
gptchangelog generate --profile balanced
gptchangelog generate --profile quality
```

## Quick start

```bash
pip install gptchangelog
export OPENAI_API_KEY='...'
gptchangelog generate --provider openai
```

Or reuse a Codex login:

```bash
codex login
gptchangelog generate --provider codex
```

Preview without writing:

```bash
gptchangelog generate --dry-run > release.md
```

Continue with [Getting Started](getting-started.md) or browse the [User Guide](user-guide/index.md).
