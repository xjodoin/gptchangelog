import io
import json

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
    monkeypatch.setattr(updates, "upgrade_hint", lambda: "Upgrade via your installer.")
    calls = []

    def check(*, timeout):
        calls.append(timeout)
        if offline:
            raise updates.UpdateCheckError("PyPI unavailable")
        return Version("0.11.0")

    monkeypatch.setattr(updates, "latest_version", check)
    notice = updates.automatic_update_notice("0.10.1")
    if offline:
        assert notice is None
    else:
        assert notice and "0.11.0 is available" in notice
    assert updates.automatic_update_notice("0.10.1") is None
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
    monkeypatch.setattr(
        cli, "automatic_update_notice", lambda installed: "Update available."
    )

    assert cli.app(["generate", *flags]) == 0
    assert ("Update available." in cli.sys.stderr.getvalue()) == expected
    assert cli.sys.stdout.getvalue() == ""
