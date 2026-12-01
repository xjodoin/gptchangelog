"""Check for compatible releases and upgrade managed installations."""

import json
import os
import shlex
import subprocess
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


class UpgradeError(RuntimeError):
    """The package manager could not install the offered update."""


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


def upgrade_command() -> tuple[str, ...] | None:
    """Find a package manager for the installation that is currently running."""
    prefix = Path(sys.prefix)
    try:
        package = distribution("gptchangelog")
        if not package.read_text("direct_url.json"):
            if (prefix / "uv-receipt.toml").is_file():
                return ("uv", "tool", "upgrade", "gptchangelog")
            if (
                prefix.parent.name == "venvs"
                and (prefix / "pipx_metadata.json").is_file()
            ):
                return ("pipx", "upgrade", "gptchangelog")
            if (
                sys.prefix != sys.base_prefix
                and (package.read_text("INSTALLER") or "").strip() == "pip"
            ):
                return (
                    sys.executable,
                    "-I",
                    "-m",
                    "pip",
                    "install",
                    "--upgrade",
                    "gptchangelog",
                )
    except (OSError, PackageNotFoundError):
        pass
    return None


def upgrade_hint() -> str:
    command = upgrade_command()
    if command:
        return f"Run `{shlex.join(command)}` to update."
    return f"See {INSTALL_GUIDE} for upgrade instructions."


def update_message(installed: Version, latest: Version) -> str:
    return (
        f"GPTChangelog {latest} is available (installed {installed}). {upgrade_hint()}"
    )


def automatic_update(installed: Version) -> Version | None:
    """Check at most once per cache interval, including offline runs."""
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
        latest = latest_version(timeout=1.0)
    except (OSError, RuntimeError, ValueError):
        return None
    return latest if latest > installed else None


def install_upgrade(command: tuple[str, ...], latest: Version) -> Version:
    """Run the installer and read the resulting version from a fresh process."""
    prefix = Path(sys.prefix)
    env = os.environ.copy()
    if command[0] == "uv":
        env["UV_TOOL_DIR"] = str(prefix.parent)
    elif command[0] == "pipx":
        env["PIPX_HOME"] = str(prefix.parent.parent)
    try:
        cwd = Path.home()
        subprocess.run(command, cwd=cwd, env=env, stdout=sys.stderr, check=True)
    except (OSError, RuntimeError, subprocess.CalledProcessError) as exc:
        raise UpgradeError(f"Could not upgrade GPTChangelog. {exc}") from exc
    try:
        result = subprocess.run(
            [
                sys.executable,
                "-I",
                "-c",
                "from importlib.metadata import version; print(version('gptchangelog'))",
            ],
            cwd=cwd,
            capture_output=True,
            text=True,
            check=True,
        )
        installed = Version(result.stdout.strip())
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        raise UpgradeError(
            "The installer finished, but the installed version could not be verified."
        ) from exc
    if installed < latest:
        raise UpgradeError(
            f"The installer kept GPTChangelog at {installed}. The offered update was {latest}."
        )
    return installed
