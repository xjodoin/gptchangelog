# GPTChangelog

Generate validated changelogs from Git history with OpenAI or an existing Codex login.

GPTChangelog keeps release mechanics deterministic: Git ranges are validated locally, semantic versions are calculated from classified commits, model output is schema-validated, and Markdown is rendered and written atomically.

## Features

- Conventional-commit analysis with noise filtering and source commit tracking
- Deterministic semantic-version increments
- GPT-6 Luna commit processing in batches, followed by structured release drafting
- GPT-6.2 Sol by default for OpenAI and Codex
- Markdown and JSON output with auditable entry-to-commit provenance
- English, French, and Spanish rendering
- Atomic, monotonic, duplicate-safe updates that preserve an `[Unreleased]` section
- OpenAI API-key and Codex login providers
- Optional Textual review UI
- Update notices for interactive installations

## Requirements and installation

GPTChangelog requires Python 3.12 or newer and Git. Use `uv tool` for an
isolated CLI installation.

```bash
uv tool install gptchangelog
gptchangelog --version

# Include the optional terminal UI
uv tool install 'gptchangelog[tui]'
```

You can also install it with `pipx install gptchangelog` or
`python -m pip install gptchangelog` in an activated virtual environment.

You can also run it without a persistent installation:

```bash
uvx gptchangelog --help

# Run this checkout
uvx --from . gptchangelog --help
```

## Updates

Successful interactive generation checks PyPI at most once every 24 hours.
When a compatible update is available, the bare command offers to install it
with `uv tool`, `pipx`, or `pip` in a virtual environment. The prompt defaults
to no. Confirm to run the installer and verify the installed version. Other
installations get manual upgrade instructions.

The check stays silent in CI, previews, JSON output, quiet mode, and
noninteractive sessions. Set `GPTCHANGELOG_NO_UPDATE_CHECK=1` to disable it.

```bash
gptchangelog check-update
uv tool upgrade gptchangelog
```

`check-update` checks PyPI immediately. Use the upgrade command for your
installation method. [Installation and upgrades](docs/user-guide/installation.md#update)

## Authentication

For the OpenAI API, export a key. GPTChangelog does not write API keys to project configuration by default.

```bash
export OPENAI_API_KEY='...'
gptchangelog config init
```

To use Codex subscription access, let Codex manage its own login and token refresh:

```bash
codex login
gptchangelog config init
```

Codex is the default provider when none is selected, even when `OPENAI_API_KEY` is set. Use `--provider openai` to select the OpenAI API.

Use `gptchangelog config show` to inspect configuration and `gptchangelog config validate` to check the resolved provider and model.

## Basic usage

Run in a terminal to preview the draft, optionally edit it, and save `CHANGELOG.md`.

```bash
gptchangelog
```

After saving, GPTChangelog offers to commit the changelog on the current branch,
create `release/<version>` at that commit, and push the release branch to
`origin`. Each step requires its own confirmation. The previously checked-out
branch stays active, and unrelated staged changes stay in the index.

Use `generate --ui plain` for a prompt-free write, or add `--interactive` when
supplying options and you want the interactive flow.

```bash
gptchangelog generate --ui plain
gptchangelog generate --repo ../another-project --interactive
```

Generate raw Markdown without writing a file:

```bash
gptchangelog generate --dry-run > release.md
```

Generate machine-readable output:

```bash
gptchangelog generate --dry-run --format json > release.json
```

Generate for another repository and explicit range:

```bash
gptchangelog generate \
  --repo ../another-project \
  --since v1.4.0 \
  --to HEAD
```

Use the quality model profile:

```bash
gptchangelog generate --profile quality
```

The profiles resolve to:

- `balanced` (default): `gpt-6.2-sol` for both providers
- `quality`: `gpt-6.2-astra` for both providers

`--model` remains available as an explicit override.

Before drafting the release, GPT-6 Luna condenses commit messages in batches of
up to 40, using its default reasoning effort. The selected profile or `--model`
controls the final changelog model; commit processing stays on Luna. Every
source commit ID and its locally determined category are preserved and validated
at every stage. If the condensed history still exceeds the input or schema
limit, GPTChangelog groups smaller drafts and combines their topics. A record
that cannot fit or a set of topics that cannot be reduced safely stops
generation before any file is written.

The release model groups related changes by outcome in every section,
including Maintenance and Tests. GPTChangelog removes Git attribution
trailers and recognizes leading issue keys such as `TK-123` before classifying
the subject. For example,
separate patches for retrying an interrupted import and avoiding duplicates
can produce one bullet about resuming imports without duplicate records.
The JSON entry lists both source commits in `commit_ids`. Fixes scoped to CI
or confined to recognized CI files and accompanying documentation appear under
CI/CD. Breaking changes keep their own section.

## Output and safety controls

```text
--output FILE, -o FILE       Write to a file; use - for stdout
--format markdown|json       Select artifact format
--dry-run                    Print the artifact without writing
--check                      Validate generation without modifying files
--force                      Replace an existing version intentionally
--interactive, -i            Preview, edit, and choose Git actions
--quiet                      Suppress diagnostic output
--ui auto|textual|plain      Select the review interface
```

Progress shows which commit batch or release step is running and how long it
takes. Terminals show a live timer. Redirected logs show one start and finish
message per step. Progress goes to stderr, so Markdown and JSON on stdout stay
usable in pipelines. Use `--quiet` to hide progress.
JSON also defaults to stdout when `--output` is omitted, preventing accidental
replacement of `CHANGELOG.md` with a machine-readable artifact.

Interactive mode uses a single terminal flow. Use `--ui textual` to open the optional Textual review or `--ui plain` for CI.

## Configuration

Project configuration lives at `.gptchangelog/config.ini`; global configuration lives at `~/.config/gptchangelog/config.ini`. Project configuration takes precedence.
On POSIX systems, a configuration containing a stored API key must have mode
`0600`; insecure legacy files are rejected with a remediation command.

```ini
[openai]
provider = openai
profile = balanced
```

Environment and CLI precedence is:

1. CLI flags
2. `GPTCHANGELOG_PROVIDER`, `GPTCHANGELOG_PROFILE`, and `GPTCHANGELOG_MODEL`
3. project configuration
4. global configuration
5. defaults

`OPENAI_API_KEY` supplies API authentication. For Codex, GPTChangelog invokes the supported non-interactive Codex client and does not parse cached tokens itself.

## Output contract

Commit messages are treated as untrusted source data. The structured model
response must cite supplied commit identifiers, which lets GPTChangelog reject
invented or omitted source changes. Version selection, categories,
localization, headings, and Markdown rendering remain deterministic.

Breaking changes require a Conventional Commit `!` marker or a
blank-line-separated `BREAKING CHANGE:`/`BREAKING-CHANGE:` footer. Words such as
"remove" or "breaking" in an ordinary subject never trigger a major version.
JSON artifacts include every normalized release entry, its source commit IDs,
and source-versus-covered commit counts.

Legacy prompt-rendering helpers remain import-compatible, but the `generate`
command no longer loads project prompt overrides. This prevents templates from
silently changing the validated release contract.

## CI example

```yaml
name: Generate changelog

on:
  workflow_dispatch:

jobs:
  changelog:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0
      - uses: actions/setup-python@v5
        with:
          python-version: '3.12'
      - run: pip install gptchangelog
      - name: Generate release notes
        env:
          OPENAI_API_KEY: ${{ secrets.OPENAI_API_KEY }}
        run: |
          gptchangelog generate \
            --provider openai \
            --since "$(git describe --tags --abbrev=0 HEAD^)" \
            --to "$GITHUB_SHA" \
            --dry-run --format json > release.json
```

## Development

```bash
uv sync --dev --extra docs --extra release --extra tui
uv run pytest --cov=gptchangelog
uv run mypy --check-untyped-defs gptchangelog scripts
uv run black --check gptchangelog scripts tests
uv run isort --check-only gptchangelog scripts tests
uv run mkdocs build --strict
```

## License

MIT
