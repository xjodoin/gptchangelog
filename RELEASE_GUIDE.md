# Releasing GPTChangelog

Run the tests, docs build, and packaging checks before publishing a release.

```bash
uv sync --locked --extra release
uv run pytest -q
uv run mkdocs build --strict
```

Use a clean checkout on the branch you intend to release, with an `origin`
remote and permission to push the branch and tag. Authenticate the configured
GPTChangelog provider and make PyPI credentials available to Twine.

```bash
gptchangelog config validate
./release.sh
```

The script generates one JSON draft for the current Git commit. In an
interactive terminal you can edit the Markdown before previewing the draft.
The preview validates the proposed version and changelog insertion. An empty
range exits successfully. Cancelling the preview leaves the checkout untouched.

After confirmation, the script applies the approved changelog, updates the
package version and release date, and builds the wheel and source distribution.
It checks the distributions with Twine and verifies that both package versions
match the proposed tag. It then commits the changes, pushes the commit and tag
together, and uploads the checked artifacts to PyPI.

## Recovering from a failed release

If a step fails after confirmation, the script prints the directory containing
the draft and any built artifacts. Check the working tree and local tag before
retrying a failed build or Git push.

If the Git push succeeded and the PyPI upload failed, retry with the same
distributions using the path printed by the script.

```bash
./deploy.sh /path/to/gptchangelog-release.XXXXXX/dist
```

Twine skips files already uploaded during a partial upload.
