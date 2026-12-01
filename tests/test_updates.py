import io
import json
import re
from types import SimpleNamespace

import pytest
from packaging.version import Version

from gptchangelog import cli, updates


def test_pypi_check_selects_newest_compatible_stable_release(monkeypatch):
    payload = {
        "files": [
            {"filename": "gptchangelog-0.9.0.tar.gz"},
            {
                "filename": "gptchangelog-0.11.0-py3-none-any.whl",
                "requires-python": ">=3.12",
            },
            {"filename": "gptchangelog-1.0.0.tar.gz", "yanked": "withdrawn"},
            {"filename": "gptchangelog-2.0.0rc1.tar.gz"},
            {"filename": "gptchangelog-3.0.0.tar.gz", "requires-python": ">=99"},
            {"filename": "gptchangelog-4.0.0-py2-none-any.whl"},
        ]
    }

    def open_index(request, *, timeout):
        assert request.full_url == "https://pypi.org/simple/gptchangelog/"
        assert request.get_header("Accept") == "application/vnd.pypi.simple.v1+json"
        assert timeout == 5.0
        return io.BytesIO(json.dumps(payload).encode())

    monkeypatch.setattr(updates, "urlopen", open_index)
    assert updates.latest_version(timeout=5.0) == Version("0.11.0")


@pytest.mark.parametrize("offline", [False, True])
def test_automatic_check_throttles_successes_and_failures(
    tmp_path, monkeypatch, offline
):
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path))
    calls = []

    def check(*, timeout):
        calls.append(timeout)
        if offline:
            raise updates.UpdateCheckError("PyPI unavailable")
        return Version("0.11.0")

    monkeypatch.setattr(updates, "latest_version", check)
    latest = updates.automatic_update(Version("0.10.1"))
    assert latest == (None if offline else Version("0.11.0"))
    assert updates.automatic_update(Version("0.10.1")) is None
    assert calls == [1.0]


def test_explicit_check_fetches_without_repo_or_automatic_checks(monkeypatch, capsys):
    monkeypatch.setenv("GPTCHANGELOG_NO_UPDATE_CHECK", "1")
    monkeypatch.setattr(cli, "get_package_version", lambda: "0.10.1")
    monkeypatch.setattr(cli, "latest_version", lambda **kwargs: Version("0.11.0"))
    monkeypatch.setattr(updates, "upgrade_hint", lambda: "Upgrade via your installer.")
    assert cli.app(["check-update"]) == 0
    out, err = capsys.readouterr()
    assert "0.11.0 is available (installed 0.10.1)" in out
    assert err == ""


def test_uv_tool_install_gets_uv_upgrade_hint(tmp_path, monkeypatch):
    class InstalledPackage:
        def read_text(self, filename):
            return None

    (tmp_path / "uv-receipt.toml").touch()
    monkeypatch.setattr(updates.sys, "prefix", str(tmp_path))
    monkeypatch.setattr(updates, "distribution", lambda name: InstalledPackage())
    assert "uv tool upgrade gptchangelog" in updates.upgrade_hint()


@pytest.mark.parametrize("manager", ["pipx", "pip", "editable"])
def test_upgrade_command_respects_installation_metadata(tmp_path, monkeypatch, manager):
    prefix = tmp_path / "venvs" / "gptchangelog"
    prefix.mkdir(parents=True)
    monkeypatch.setattr(updates.sys, "prefix", str(prefix))
    metadata = {"INSTALLER": "pip\n"}
    if manager == "pipx":
        (prefix / "pipx_metadata.json").touch()
    elif manager == "editable":
        metadata["direct_url.json"] = '{"dir_info": {"editable": true}}'
    monkeypatch.setattr(
        updates, "distribution", lambda name: SimpleNamespace(read_text=metadata.get)
    )
    if manager == "pipx":
        assert updates.upgrade_command() == ("pipx", "upgrade", "gptchangelog")
    elif manager == "pip":
        assert updates.upgrade_command() == (
            updates.sys.executable,
            "-I",
            "-m",
            "pip",
            "install",
            "--upgrade",
            "gptchangelog",
        )
    else:
        assert updates.upgrade_command() is None


@pytest.mark.parametrize(
    ("flags", "env", "tty", "expected"),
    [
        ([], {}, True, True),
        ([], {}, False, False),
        ([], {"CI": "true"}, True, False),
        ([], {"GPTCHANGELOG_NO_UPDATE_CHECK": "1"}, True, False),
        (["--format", "json"], {}, True, False),
        (["--output", "-"], {}, True, False),
        (["--dry-run"], {}, True, False),
        (["--check"], {}, True, False),
        (["--quiet"], {}, True, False),
    ],
)
def test_generate_only_notifies_on_interactive_markdown(
    monkeypatch, flags, env, tty, expected
):
    class InputOutput(io.StringIO):
        def isatty(self):
            return tty

    for key in ("CI", "GPTCHANGELOG_NO_UPDATE_CHECK"):
        monkeypatch.delenv(key, raising=False)
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    for name in ("stdin", "stdout", "stderr"):
        monkeypatch.setattr(cli.sys, name, InputOutput())
    monkeypatch.setattr(cli, "run_gptchangelog", lambda args: 0)
    monkeypatch.setattr(cli, "automatic_update", lambda installed: Version("0.13.0"))
    monkeypatch.setattr(cli, "update_message", lambda *args: "Update available.")

    assert cli.app(["generate", *flags]) == 0
    assert ("Update available." in cli.sys.stderr.getvalue()) == expected
    assert cli.sys.stdout.getvalue() == ""


@pytest.mark.parametrize("accepted", [False, True])
def test_bare_command_upgrades_only_after_confirmation(monkeypatch, accepted):
    class Terminal(io.StringIO):
        def isatty(self):
            return True

    for key in ("CI", "GPTCHANGELOG_NO_UPDATE_CHECK"):
        monkeypatch.delenv(key, raising=False)
    for name in ("stdin", "stdout", "stderr"):
        monkeypatch.setattr(cli.sys, name, Terminal())
    command = ("uv", "tool", "upgrade", "gptchangelog")
    latest = Version("0.13.0")
    events = []

    def generate(args):
        assert args.interactive
        events.append("generated")
        return 0

    def prompt(message, *, console, default):
        assert message == "Upgrade GPTChangelog from 0.12.0 to 0.13.0 now?"
        assert default is False
        events.append("asked")
        return accepted

    def install(args, offered):
        assert args == command and offered == latest
        events.append("upgraded")
        return latest

    monkeypatch.setattr(cli, "run_gptchangelog", generate)
    monkeypatch.setattr(cli, "get_package_version", lambda: "0.12.0")
    monkeypatch.setattr(cli, "automatic_update", lambda installed: latest)
    monkeypatch.setattr(cli, "upgrade_command", lambda: command)
    monkeypatch.setattr(cli.Confirm, "ask", staticmethod(prompt))
    monkeypatch.setattr(cli, "install_upgrade", install)

    assert cli.app([]) == 0
    assert events == ["generated", "asked"] + (["upgraded"] if accepted else [])
    diagnostics = re.sub(r"\x1b\[[0-9;]*m", "", cli.sys.stderr.getvalue())
    assert ("upgraded to 0.13.0" in diagnostics) == accepted


@pytest.mark.parametrize("installed", ["0.12.0", "0.13.0"])
def test_installer_verifies_the_version_in_the_active_environment(
    tmp_path, monkeypatch, installed
):
    prefix = tmp_path / "tools" / "gptchangelog"
    monkeypatch.setattr(updates.sys, "prefix", str(prefix))
    monkeypatch.setenv("UV_TOOL_DIR", str(tmp_path / "different-tools"))
    calls = []

    def run(command, **kwargs):
        calls.append(command)
        if len(calls) == 1:
            assert kwargs["env"]["UV_TOOL_DIR"] == str(prefix.parent)
        else:
            assert command[:3] == [updates.sys.executable, "-I", "-c"]
            assert kwargs["capture_output"] is True
        return SimpleNamespace(stdout=installed + "\n")

    command = ("uv", "tool", "upgrade", "gptchangelog")
    monkeypatch.setattr(updates.subprocess, "run", run)
    if installed == "0.12.0":
        with pytest.raises(updates.UpgradeError, match="kept GPTChangelog at 0.12.0"):
            updates.install_upgrade(command, Version("0.13.0"))
    else:
        assert updates.install_upgrade(command, Version("0.13.0")) == Version("0.13.0")
    assert calls[0] == command and len(calls) == 2
