---
title: Installation
description: Install GPTChangelog and its optional terminal interface.
---

# Installation

GPTChangelog requires Python 3.12 or newer and Git.

## uv and uvx

```bash
uv tool install gptchangelog
gptchangelog --version

# Optional Textual interface
uv tool install 'gptchangelog[tui]'

# Run once without a persistent installation
uvx gptchangelog --help
```

If the installed command is unavailable on your `PATH`, run `uv tool update-shell`
and open a new shell. Use `uv tool list` to see the installed version.

## pipx or pip

```bash
pipx install gptchangelog

# In an activated virtual environment
python -m pip install gptchangelog
```

Use `'gptchangelog[tui]'` as the package requirement to include Textual.

## Update

Run `gptchangelog check-update` to compare the installed version with the latest
compatible stable release on PyPI. The command works outside a Git repository
and needs no provider login. An unavailable package index returns a nonzero
exit code.

Successful generation in a terminal checks for updates at most once every
24 hours. When it finds a compatible update, the bare command and `--interactive`
offer to install it with `uv tool`, `pipx`, or `pip` in a virtual environment.
Press Enter to decline, or confirm to run the installer and verify the version.
Other installations and prompt-free terminal runs get manual instructions.
Notices and installer output use stderr.

Quiet, check, dry-run, JSON, and `--output -` invocations skip the automatic
check. Runs with redirected streams or `CI` set also skip it. Set `GPTCHANGELOG_NO_UPDATE_CHECK=1`
to disable it. A failed update check leaves generation usable.

| Installation | Upgrade command |
| --- | --- |
| `uv tool install` | `uv tool upgrade gptchangelog` |
| `pipx install` | `pipx upgrade gptchangelog` |
| `pip` in a virtual environment | `python -m pip install --upgrade gptchangelog` |
| One-off `uvx` | `uvx gptchangelog@latest --version` |
| Editable checkout | `git pull --ff-only` followed by `uv sync --locked` |

```bash
gptchangelog --version
```

### Older Python in a uv tool environment

If `uv tool upgrade` leaves GPTChangelog on an older version, its tool environment may still use Python 3.11. Rebuild it with Python 3.12 and verify the installed version.

```bash
uv tool upgrade --python 3.12 gptchangelog
gptchangelog --version
```

## Source checkout

```bash
git clone https://github.com/xjodoin/gptchangelog.git
cd gptchangelog
uv sync --dev --extra docs --extra release --extra tui
uv run pytest
```

## Verify

```bash
gptchangelog --version
gptchangelog config validate
```

Configuration validation reports the selected provider, profile, model, and whether the required authentication is available. It does not generate a changelog.
