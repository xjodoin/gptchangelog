## Installation Instructions for gptchangelog

### Prerequisites

Install Python 3.12 or newer. Install the [uv](https://docs.astral.sh/uv/) CLI if you plan to work with the project from source.

For an isolated command-line installation, use `uv tool`:

```sh
uv tool install gptchangelog
gptchangelog --version

# Optional Textual interface
uv tool install 'gptchangelog[tui]'
```

You can also install with `pipx install gptchangelog` or `python -m pip install gptchangelog` inside an activated virtual environment.

### Updates

Run `gptchangelog check-update` for an immediate PyPI check. Interactive
generation can show an update notice once a day. Set
`GPTCHANGELOG_NO_UPDATE_CHECK=1` to turn off automatic checks.

```sh
uv tool upgrade gptchangelog
```

Use `pipx upgrade gptchangelog` or `python -m pip install --upgrade gptchangelog`
if you installed with `pipx` or `pip`. [Installation guide](docs/user-guide/installation.md#update)

### Steps to Install

1. **Clone the Repository:**

   ```sh
   git clone https://github.com/xjodoin/gptchangelog.git
   cd gptchangelog
   ```

2. **Sync Dependencies with uv:**

   ```sh
   uv sync --dev --extra docs --extra release --extra tui
   ```

   This command creates a managed `.venv` and installs the package in editable mode together with tooling required for development, documentation, and release workflows.

3. **Activate the Virtual Environment:**

   ```sh
   source .venv/bin/activate  # On Windows use `.venv\Scripts\activate`
   ```

### Verify the Installation

You can verify the installation by running the `gptchangelog` command:

```sh
uv run gptchangelog --help
```

### One-Off Runs with uvx (No Install)

If you just want to run GPTChangelog without installing it, you can use `uvx`:

```sh
uvx gptchangelog --help
```

To run directly from a local checkout without creating a virtual environment:

```sh
uvx --from . gptchangelog --help
```

### Additional Information

- **Running Tests:** (if applicable)
  
  If your project includes tests, you can run them with:

```sh
uv run pytest
```

- Remove a `uv tool` installation with:

```sh
uv tool uninstall gptchangelog
```

### Authentication

Export `OPENAI_API_KEY` for OpenAI API usage, or run `codex login` for Codex subscription usage. Validate the resolved configuration with:

```sh
uv run gptchangelog config validate
```
