import json
import subprocess
import sys
from pathlib import Path

import pytest

from gptchangelog import __version__

RELEASE_METADATA = Path(__file__).resolve().parents[1] / "scripts/release_metadata.py"


@pytest.mark.skipif(not RELEASE_METADATA.is_file(), reason="maintainer checkout only")
@pytest.mark.parametrize("quote", ['"', "'"])
def test_release_preview_and_apply_use_the_json_version(tmp_path, quote):
    package = tmp_path / "gptchangelog" / "__init__.py"
    package.parent.mkdir()
    original = f"__version__ = {quote}{__version__}{quote}\n__date__ = {quote}2025-10-01{quote}\n"
    package.write_text(original, encoding="utf-8")
    changelog = tmp_path / "CHANGELOG.md"
    history = "# Changelog\n\n## [Unreleased]\n\n"
    changelog.write_text(history, encoding="utf-8")
    major, minor, _ = map(int, __version__.split("."))
    version = f"{major}.{minor + 1}.0"
    draft = tmp_path / "release.json"
    draft.write_text(
        json.dumps(
            {
                "status": "generated",
                "version": f"v{version}",
                "validation": {"valid": True},
                "changelog": f"## [v{version}] - 2026-11-30\n\nRelease notes.\n",
            }
        ),
        encoding="utf-8",
    )

    preview = subprocess.run(
        [sys.executable, str(RELEASE_METADATA), "preview", str(draft)],
        cwd=tmp_path,
        capture_output=True,
        check=True,
        text=True,
    )
    assert preview.stdout.strip() == version
    assert package.read_text(encoding="utf-8") == original
    assert changelog.read_text(encoding="utf-8") == history

    subprocess.run(
        [sys.executable, str(RELEASE_METADATA), "apply", str(draft)],
        cwd=tmp_path,
        check=True,
    )
    assert package.read_text(encoding="utf-8") == (
        f"__version__ = {quote}{version}{quote}\n__date__ = {quote}2026-11-30{quote}\n"
    )
    assert changelog.read_text(encoding="utf-8") == (
        history + f"## [v{version}] - 2026-11-30\n\nRelease notes.\n"
    )
