---
title: Getting Started
description: Install, authenticate, and generate a validated changelog.
---

# Getting Started

GPTChangelog requires Python 3.12 or newer, Git history, and either an OpenAI API key or a Codex login.

## Install

```bash
uv tool install gptchangelog

# Optional terminal UI
uv tool install 'gptchangelog[tui]'
```

For a one-off run:

```bash
uvx gptchangelog --help
```

## Authenticate

Codex is the default provider. Run `codex login` to use your Codex subscription.

To use the OpenAI API, select the provider and export your key in the same shell.

```bash
export GPTCHANGELOG_PROVIDER=openai
export OPENAI_API_KEY='...'
```

From your Git repository, run `gptchangelog config validate` to confirm the provider and model. See [Configuration](user-guide/configuration.md) to save a provider preference.

## Generate

Run the bare command from your Git repository in a terminal.

```bash
gptchangelog
```

1. **Follow progress.** GPTChangelog reads Git history, then shows the active batch and elapsed time as GPT-6 Luna processes the commits. For 103 commits, the first batch reads `Processing batch 1/3 with gpt-6-luna (commits 1–40 of 103)`. Drafting and validation have their own progress messages.
2. **Review the draft.** GPTChangelog shows the generated release notes and offers to open your editor. It validates the result and saves it to `CHANGELOG.md`.
3. **Choose Git actions.** You can commit the changelog, create `release/<version>` at that commit, and push the branch to `origin`. Each step has a separate confirmation that defaults to no. [Git actions](user-guide/basic-usage.md#interface)
4. **Install an update if offered.** After a successful run, GPTChangelog can check PyPI. When it finds a compatible update for a supported installation, accepting the prompt runs the installer and verifies the new version. [Update behavior](user-guide/installation.md#update)

## Preview and automate

Use `gptchangelog generate --ui plain` for a prompt-free write. Add `--interactive` when you supply options and want draft review, for example `gptchangelog generate --profile quality --interactive`.

Preview raw Markdown without modifying files:

```bash
gptchangelog generate --dry-run > release.md
```

Generate JSON for automation:

```bash
gptchangelog generate --dry-run --format json > release.json
```

The default balanced profile uses GPT-6.2 Sol. The quality profile uses GPT-6.2 Astra.

## Next steps

- [Basic usage](user-guide/basic-usage.md)
- [Configuration](user-guide/configuration.md)
- [Output contract](user-guide/templates.md)
- [CI and advanced usage](user-guide/advanced-usage.md)
