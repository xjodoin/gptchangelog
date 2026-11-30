"""Check PyPI for a compatible stable release without installing it."""

import json
import os
import sys
import time
from http.client import HTTPException
from importlib.metadata import PackageNotFoundError, distribution
from pathlib import Path
from urllib.request import Request, urlopen

from packaging.specifiers import SpecifierSet
from packaging.tags import sys_tags
from packaging.utils import parse_sdist_filename, parse_wheel_filename
from packaging.version import Version

PYPI_INDEX = "https://pypi.org/simple/gptchangelog/"
INSTALL_GUIDE = "https://xjodoin.github.io/gptchangelog/user-guide/installation/#update"
CHECK_INTERVAL = 24 * 60 * 60
MAX_INDEX_BYTES = 512 * 1024


class UpdateCheckError(RuntimeError):
    """The public package index could not provide a usable update result."""


def latest_version(*, timeout: float) -> Version:
    request = Request(
        PYPI_INDEX, headers={"Accept": "application/vnd.pypi.simple.v1+json"}
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            data = response.read(MAX_INDEX_BYTES + 1)
        if len(data) > MAX_INDEX_BYTES:
            raise ValueError("Package index response exceeds the size limit.")
        files = json.loads(data)["files"]
        if not isinstance(files, list):
            raise ValueError("Package index response has no file list.")
    except (OSError, HTTPException, KeyError, TypeError, ValueError) as exc:
        raise UpdateCheckError("Could not check for updates on PyPI.") from exc

    python = Version(".".join(map(str, sys.version_info[:3])))
    compatible_tags = set(sys_tags())
    releases = []
    for file in files:
        if not isinstance(file, dict) or file.get("yanked"):
            continue
        filename = file.get("filename")
        requires_python = file.get("requires-python") or ""
        if not isinstance(filename, str) or not isinstance(requires_python, str):
            continue
        try:
            if not SpecifierSet(requires_python).contains(python):
                continue
            if filename.endswith(".whl"):
                name, version, _, tags = parse_wheel_filename(filename)
                if tags.isdisjoint(compatible_tags):
                    continue
            else:
                name, version = parse_sdist_filename(filename)
        except ValueError:
            continue
        if name == "gptchangelog" and not version.is_prerelease:
            releases.append(version)
    if not releases:
        raise UpdateCheckError("PyPI has no compatible stable GPTChangelog release.")
    return max(releases)


def upgrade_hint() -> str:
    prefix = Path(sys.prefix)
    try:
        package = distribution("gptchangelog")
        if not package.read_text("direct_url.json"):
            if (prefix / "uv-receipt.toml").is_file():
                return "Run `uv tool upgrade gptchangelog` to update."
            if (prefix / "pipx_metadata.json").is_file():
                return "Run `pipx upgrade gptchangelog` to update."
            if (package.read_text("INSTALLER") or "").strip() == "pip":
                return "Run `python -m pip install --upgrade gptchangelog` in the install environment."
    except (OSError, PackageNotFoundError):
        pass
    return f"See {INSTALL_GUIDE} for upgrade instructions."


def update_message(installed: Version, latest: Version) -> str:
    return (
        f"GPTChangelog {latest} is available (installed {installed}). {upgrade_hint()}"
    )


def automatic_update_notice(installed: str) -> str | None:
    """Return a notice at most once per cache interval, including offline runs."""
    cache_root = os.environ.get("XDG_CACHE_HOME")
    try:
        root = Path(cache_root) if cache_root else Path.home() / ".cache"
        if not root.is_absolute():
            root = Path.home() / ".cache"
        marker = root / "gptchangelog" / "last-update-check"
        if marker.is_symlink():
            return None
        try:
            if 0 <= time.time() - marker.stat().st_mtime < CHECK_INTERVAL:
                return None
        except FileNotFoundError:
            pass
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.touch(mode=0o600)
        current = Version(installed)
        latest = latest_version(timeout=1.0)
    except (OSError, RuntimeError, ValueError):
        return None
    return update_message(current, latest) if latest > current else None
