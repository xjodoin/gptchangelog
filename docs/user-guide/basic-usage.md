---
title: Basic Usage
description: Generate, preview, validate, and write changelogs safely.
---

# Basic Usage

## Generate a release

```bash
gptchangelog
```

In a terminal, the bare command previews the draft, offers an edit, and saves
the changelog. Use `gptchangelog generate --ui plain` to write it without prompts.
With redirected streams or `CI` set, the bare command uses prompt-free generation.

Without `--since`, GPTChangelog starts at the nearest reachable release tag.
It can also use a newer tag on a separate release merge if a reachable parent
has the tagged tree and contains the other parents' histories. The range excludes
the hotfix's own history, so earlier development commits still appear if they
were outside that release. Without a usable release tag, GPTChangelog includes
the root commit and starts at `0.0.0`.

## Select a range

```bash
gptchangelog generate --since v1.0.0 --to v1.1.0
gptchangelog generate --since HEAD~20 --to HEAD
gptchangelog generate --repo ../project --since v2.0.0
```

Both references are resolved before any model request. A tag for an integrated
release merge can be used explicitly. Invalid or divergent ranges fail with a
nonzero exit code.

## Preview and pipe output

```bash
gptchangelog generate --dry-run > release.md
gptchangelog generate --output - > release.md
gptchangelog generate --dry-run --format json | jq .version
```

Only the requested artifact is written to stdout. Diagnostics use stderr.

## Safe file updates

```bash
gptchangelog generate --output CHANGELOG.md
gptchangelog generate --check
```

Writing is atomic. GPTChangelog rejects duplicate or non-monotonic versions,
symlink targets, unresolved template placeholders, code fences, malformed
headings, and unsupported source references. Existing `[Unreleased]` content is
preserved. `--force` only replaces a matching existing release.

Use `--force` only when intentionally replacing an existing version:

```bash
gptchangelog generate --force --current-version 1.4.0
```

## Models

```bash
# Default GPT-6.2 Sol profile
gptchangelog generate --profile balanced

# GPT-6.2 Astra
gptchangelog generate --profile quality

# Explicit override
gptchangelog generate --model gpt-6.2-astra
```

## Interface

```bash
gptchangelog generate --interactive
gptchangelog generate --ui textual
gptchangelog generate --ui plain
```

Textual requires the `tui` package extra. Use `--ui textual` for a full-screen
review with the interactive prompts. The bare command keeps its prompts in the terminal.

When an interactive run saves Markdown, it offers these actions in order.

1. Commit the saved changelog on the current branch. The commit includes only that file.
2. Create `release/<version>` at the new commit. Your current branch stays checked out.
3. Push the new release branch to `origin`.

Each confirmation defaults to no. Declining a step ends the Git prompts.
The changelog is saved before the prompts. If it already had local edits or
the repository is in the middle of a Git operation, review and commit the saved
file manually. Dry runs, check mode, JSON output, and stdout output skip the
Git prompts.
