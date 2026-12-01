import json
from types import SimpleNamespace

import git
import pytest

import gptchangelog.cli as cli
from gptchangelog.enhanced_openai_utils import (
    EnhancedGenerationResult,
    NormalizedReleaseEntry,
)
from gptchangelog.openai_client import ProviderSettings


def _repository(tmp_path):
    repo = git.Repo.init(tmp_path)
    with repo.config_writer() as config:
        config.set_value("user", "name", "CLI Test")
        config.set_value("user", "email", "cli@example.com")
    (tmp_path / "feature.txt").write_text("feature", encoding="utf-8")
    repo.index.add(["feature.txt"])
    repo.index.commit("feat: add release output")
    return repo


def _fake_generation(monkeypatch):
    monkeypatch.setattr(
        cli,
        "resolve_provider_configuration",
        lambda args, repo_path: (
            ProviderSettings(provider="codex"),
            "balanced",
            "gpt-6.2-sol",
        ),
    )
    monkeypatch.setattr(
        cli,
        "generate_enhanced_changelog_result",
        lambda *args, **kwargs: EnhancedGenerationResult(
            changelog=(
                "## [0.1.0] - 2026-08-21\n\nA useful release.\n\n"
                "### ✨ Features\n- Adds release output.\n"
            ),
            version="0.1.0",
            summary="A useful release.",
            entries=(
                NormalizedReleaseEntry(
                    category="feat",
                    description="Adds release output.",
                    commit_ids=("abc1234",),
                ),
            ),
            used_fallback=False,
        ),
    )


class _Stream:
    def __init__(self, tty):
        self.tty = tty

    def isatty(self):
        return self.tty


def test_auto_ui_requires_interactive_streams():
    assert (
        cli.determine_ui_mode(
            "auto",
            stdin=_Stream(True),
            output=_Stream(False),
            environ={"TERM": "xterm"},
        )
        == "plain"
    )
    assert (
        cli.determine_ui_mode(
            "auto", stdin=_Stream(True), output=_Stream(True), environ={"TERM": "dumb"}
        )
        == "plain"
    )


def test_explicit_ui_mode_is_respected():
    assert cli.determine_ui_mode("plain") == "plain"
    assert cli.determine_ui_mode("textual") == "textual"


def test_contributors_collapse_case_and_spacing_aliases():
    assert cli.canonicalize_contributors(
        ["olivierneu", " Olivier   Neu ", "OLIVIERNEU", "Jane Doe"]
    ) == ["Jane Doe", "Olivier Neu"]


def test_contributor_order_and_display_are_input_order_independent():
    contributors = ["zoe smith", "alice", "ZoeSmith", "ALICE", "Bob Ray"]

    expected = ["alice", "Bob Ray", "zoe smith"]
    assert cli.canonicalize_contributors(contributors) == expected
    assert cli.canonicalize_contributors(reversed(contributors)) == expected


def test_contributors_keep_distinct_names_and_ignore_empty_values():
    assert cli.canonicalize_contributors(
        ["Alice Stone", "Alice Jones", "  ", None]
    ) == ["Alice Jones", "Alice Stone"]


@pytest.mark.parametrize("quiet", [False, True])
def test_json_dry_run_keeps_stdout_machine_readable(
    tmp_path, monkeypatch, capsys, quiet
):
    repo = _repository(tmp_path)
    _fake_generation(monkeypatch)
    fake = cli.generate_enhanced_changelog_result

    def generate(*args, progress, **kwargs):
        with progress("Drafting release notes with gpt-6.2-sol"):
            return fake(*args, **kwargs)

    monkeypatch.setattr(cli, "generate_enhanced_changelog_result", generate)

    result = cli.app(
        [
            "generate",
            "--repo",
            str(tmp_path),
            "--dry-run",
            "--format",
            "json",
            "--ui",
            "plain",
        ]
        + (["--quiet"] if quiet else [])
    )

    captured = capsys.readouterr()
    payload = json.loads(captured.out)
    assert result == 0
    assert payload["status"] == "generated"
    assert payload["version"] == "0.1.0"
    assert payload["model"] == "gpt-6.2-sol"
    assert payload["commit_processing_model"] == "gpt-6-luna"
    assert payload["range"] == {
        "from": None,
        "to": "HEAD",
        "from_sha": None,
        "to_sha": repo.head.commit.hexsha,
    }
    assert payload["validation"]["valid"] is True
    assert payload["provenance"] == {
        "covered_commit_count": 1,
        "entries": [
            {
                "category": "feat",
                "commit_ids": ["abc1234"],
                "description": "Adds release output.",
            }
        ],
        "source_commit_count": 1,
        "used_fallback": False,
    }
    if quiet:
        assert captured.err == ""
    else:
        assert "Reading Git history" in captured.err
        assert "Selected 1 commit" in captured.err
        assert "Drafting release notes with gpt-6.2-sol" in captured.err
        assert "Done in " in captured.err
    assert not (tmp_path / "CHANGELOG.md").exists()


@pytest.mark.parametrize("write_file", [False, True])
def test_json_no_changes_returns_an_artifact_without_auth(
    tmp_path, monkeypatch, capsys, write_file
):
    repo = _repository(tmp_path)
    repo.create_tag("v1.0.0")

    def unexpected(*args, **kwargs):
        raise AssertionError("An empty range does not require a model.")

    monkeypatch.setattr(cli, "resolve_provider_configuration", unexpected)
    args = ["generate", "--repo", str(tmp_path), "--format", "json"]
    output = tmp_path / "release.json"
    if write_file:
        args += ["--output", output.name]

    assert cli.app(args) == 0
    captured = capsys.readouterr()
    payload = json.loads(output.read_text() if write_file else captured.out)
    assert payload["status"] == "no_changes"
    assert payload["version"] is None
    assert payload["model"] is None
    assert payload["changelog"] == ""
    assert payload["validation"]["valid"] is True
    assert payload["provenance"]["source_commit_count"] == 0
    assert payload["provenance"]["covered_commit_count"] == 0


@pytest.mark.parametrize("output_format", ["markdown", "json"])
@pytest.mark.parametrize("mode", [[], ["--check"]])
def test_cli_rejects_symlinks_before_generation(tmp_path, capsys, output_format, mode):
    _repository(tmp_path)
    actual = tmp_path / "original.md"
    actual.write_text("# Changelog\n")
    target = tmp_path / "linked.md"
    target.symlink_to(actual)

    args = ["generate", "--repo", str(tmp_path), "--format", output_format]
    assert cli.app(args + ["--output", target.name, *mode]) == 1
    assert "symlink output target" in capsys.readouterr().err
    assert target.is_symlink()
    assert actual.read_text() == "# Changelog\n"


def test_generation_uses_canonical_contributors(tmp_path, monkeypatch, capsys):
    _repository(tmp_path)
    _fake_generation(monkeypatch)
    monkeypatch.setattr(
        cli,
        "get_enhanced_commit_data",
        lambda *args, **kwargs: (
            [
                SimpleNamespace(author="olivierneu"),
                SimpleNamespace(author="Olivier Neu"),
                SimpleNamespace(author="Jane Doe"),
            ],
            {"total_commits": 3},
        ),
    )
    captured_context = {}

    def generate(*args, **kwargs):
        captured_context.update(kwargs["extra_context"])
        return EnhancedGenerationResult(
            changelog=(
                "## [0.1.0] - 2026-08-21\n\nA useful release.\n\n"
                "### ✨ Features\n- Adds release output.\n"
            ),
            version="0.1.0",
            summary="A useful release.",
            entries=(),
            used_fallback=False,
        )

    monkeypatch.setattr(cli, "generate_enhanced_changelog_result", generate)

    result = cli.app(
        ["generate", "--repo", str(tmp_path), "--format", "json", "--quiet"]
    )

    payload = json.loads(capsys.readouterr().out)
    assert result == 0
    assert captured_context["contributors"] == ["Jane Doe", "Olivier Neu"]
    assert payload["contributors"] == ["Jane Doe", "Olivier Neu"]


def test_relative_output_is_written_inside_target_repository(tmp_path, monkeypatch):
    _repository(tmp_path)
    _fake_generation(monkeypatch)

    result = cli.app(
        [
            "generate",
            "--repo",
            str(tmp_path),
            "--output",
            "docs/CHANGELOG.md",
            "--ui",
            "plain",
            "--quiet",
        ]
    )

    output = tmp_path / "docs" / "CHANGELOG.md"
    assert result == 0
    assert output.exists()
    assert "## [Unreleased]" in output.read_text(encoding="utf-8")
    assert "## [0.1.0]" in output.read_text(encoding="utf-8")


def test_check_does_not_create_output(tmp_path, monkeypatch):
    _repository(tmp_path)
    _fake_generation(monkeypatch)

    result = cli.app(["generate", "--repo", str(tmp_path), "--check", "--quiet"])

    assert result == 0
    assert not (tmp_path / "CHANGELOG.md").exists()


def _interactive_prompts(monkeypatch, answers):
    prompts = []
    remaining = iter(answers)

    def answer(prompt, *, console, default):
        assert default is False
        prompts.append(str(prompt))
        return next(remaining)

    monkeypatch.setattr(cli, "_has_prompt_terminal", lambda: True)
    monkeypatch.setattr(cli.Confirm, "ask", staticmethod(answer))
    return prompts


@pytest.mark.parametrize(
    "git_answers",
    [[False], [True, False], [True, True, False], [True, True, True]],
)
@pytest.mark.parametrize("tracked", [False, True])
def test_interactive_release_only_performs_confirmed_git_actions(
    tmp_path, monkeypatch, git_answers, tracked
):
    project = tmp_path / "project"
    project.mkdir()
    repo = _repository(project)
    repo.git.config("commit.gpgsign", "false")
    repo.git.config("push.followTags", "true")
    remote = git.Repo.init(tmp_path / "remote.git", bare=True)
    repo.create_remote("origin", str(remote.git_dir))
    if tracked:
        (project / "CHANGELOG.md").write_text("# Changelog\n", encoding="utf-8")
        repo.index.add(["CHANGELOG.md"])
        repo.index.commit("docs: establish changelog")
    head = repo.head.commit.hexsha
    current_branch = repo.active_branch.name
    repo.create_tag("internal-tag", message="Keep the tag local")
    (project / "feature.txt").write_text("unrelated staged work\n", encoding="utf-8")
    repo.index.add(["feature.txt"])
    _fake_generation(monkeypatch)
    prompts = _interactive_prompts(monkeypatch, [False, *git_answers])

    assert cli.app(["generate", "--repo", str(project), "--interactive"]) == 0

    assert prompts[0] == "Edit this changelog?"
    assert prompts[1] == f"Commit CHANGELOG.md on {current_branch}?"
    assert len(prompts) == 1 + len(git_answers)
    assert repo.active_branch.name == current_branch
    assert repo.git.diff("--cached", "--name-only") == "feature.txt"
    assert "## [0.1.0]" in (project / "CHANGELOG.md").read_text(encoding="utf-8")
    if git_answers[0]:
        assert repo.head.commit.parents[0].hexsha == head
        assert repo.git.diff("HEAD^", "HEAD", "--name-only") == "CHANGELOG.md"
        assert prompts[2].startswith("Create release/0.1.0 at ")
    else:
        assert repo.head.commit.hexsha == head
    if len(git_answers) >= 3:
        assert repo.heads["release/0.1.0"].commit == repo.head.commit
        assert prompts[3] == "Push release/0.1.0 to origin?"
    else:
        assert "release/0.1.0" not in repo.heads
    assert [branch.name for branch in remote.heads] == (
        ["release/0.1.0"] if git_answers == [True, True, True] else []
    )
    assert not remote.tags


@pytest.mark.parametrize(
    "mode", [["--dry-run"], ["--check"], ["--format", "json"], ["--output", "-"]]
)
def test_interactive_preview_never_offers_git_actions(tmp_path, monkeypatch, mode):
    repo = _repository(tmp_path)
    head = repo.head.commit.hexsha
    _fake_generation(monkeypatch)
    prompts = _interactive_prompts(monkeypatch, [False])

    assert cli.app(["generate", "--repo", str(tmp_path), "--interactive", *mode]) == 0
    assert prompts == ["Edit this changelog?"]
    assert repo.head.commit.hexsha == head
    assert not (tmp_path / "CHANGELOG.md").exists()


def test_interactive_write_preserves_preexisting_changelog_staging(
    tmp_path, monkeypatch, capsys
):
    repo = _repository(tmp_path)
    changelog = tmp_path / "CHANGELOG.md"
    changelog.write_text("# Changelog\n", encoding="utf-8")
    repo.index.add(["CHANGELOG.md"])
    repo.index.commit("docs: track changelog")
    changelog.write_text("# Changelog\n\nExisting edit.\n", encoding="utf-8")
    repo.index.add(["CHANGELOG.md"])
    staged = repo.git.show(":CHANGELOG.md")
    _fake_generation(monkeypatch)
    prompts = _interactive_prompts(monkeypatch, [False])

    assert cli.app(["generate", "--repo", str(tmp_path), "--interactive"]) == 0
    assert prompts == ["Edit this changelog?"]
    assert repo.git.show(":CHANGELOG.md") == staged
    text = changelog.read_text(encoding="utf-8")
    assert "Existing edit." in text and "## [0.1.0]" in text
    assert "already has local changes" in " ".join(capsys.readouterr().err.split())


def test_interactive_commit_failure_leaves_new_changelog_untracked(
    tmp_path, monkeypatch
):
    repo = _repository(tmp_path)
    head = repo.head.commit.hexsha
    hook = tmp_path / "reject-commit" / "pre-commit"
    hook.parent.mkdir()
    hook.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
    hook.chmod(0o755)
    repo.git.config("core.hooksPath", str(hook.parent))
    _fake_generation(monkeypatch)
    prompts = _interactive_prompts(monkeypatch, [False, True])

    assert cli.app(["generate", "--repo", str(tmp_path), "--interactive"]) == 1
    assert len(prompts) == 2
    assert repo.head.commit.hexsha == head
    assert repo.git.status("--porcelain=v1", "--", "CHANGELOG.md") == "?? CHANGELOG.md"


def test_interactive_push_failure_preserves_the_release_branch(
    tmp_path, monkeypatch, capsys
):
    project = tmp_path / "project"
    project.mkdir()
    repo = _repository(project)
    repo.git.config("commit.gpgsign", "false")
    remote = git.Repo.init(tmp_path / "remote.git", bare=True)
    repo.create_remote("origin", str(remote.git_dir))
    hook = tmp_path / "reject-push" / "pre-receive"
    hook.parent.mkdir()
    hook.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
    hook.chmod(0o755)
    remote.git.config("core.hooksPath", str(hook.parent))
    _fake_generation(monkeypatch)
    prompts = _interactive_prompts(monkeypatch, [False, True, True, True])

    assert cli.app(["generate", "--repo", str(project), "--interactive"]) == 1
    assert prompts[-1] == "Push release/0.1.0 to origin?"
    assert repo.heads["release/0.1.0"].commit == repo.head.commit
    assert not remote.heads
    assert "Could not push release/0.1.0" in capsys.readouterr().err


def test_invalid_ref_fails_before_provider_resolution(tmp_path, monkeypatch):
    _repository(tmp_path)

    def unexpected(*args, **kwargs):
        raise AssertionError("provider resolution must not run for an invalid range")

    monkeypatch.setattr(cli, "resolve_provider_configuration", unexpected)

    assert (
        cli.app(
            [
                "generate",
                "--repo",
                str(tmp_path),
                "--since",
                "missing-ref",
                "--quiet",
            ]
        )
        == 1
    )


def test_provider_override_does_not_reuse_other_provider_model(tmp_path, monkeypatch):
    config_dir = tmp_path / ".gptchangelog"
    config_dir.mkdir()
    (config_dir / "config.ini").write_text(
        "[openai]\nprovider = codex\nprofile = balanced\nmodel = codex-only\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("GPTCHANGELOG_PROVIDER", "openai")
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    args = SimpleNamespace(
        provider=None,
        profile=None,
        model=None,
        timeout=10.0,
        max_retries=0,
    )

    settings, profile, model = cli.resolve_provider_configuration(args, tmp_path)

    assert settings.provider == "openai"
    assert profile == "balanced"
    assert model == "gpt-6.2-sol"


def test_cli_profile_overrides_config_model(tmp_path, monkeypatch):
    config_dir = tmp_path / ".gptchangelog"
    config_dir.mkdir()
    (config_dir / "config.ini").write_text(
        "[openai]\nprovider = openai\nprofile = quality\nmodel = custom-quality-model\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    args = SimpleNamespace(
        provider=None,
        profile="balanced",
        model=None,
        timeout=10.0,
        max_retries=0,
    )

    _settings, profile, model = cli.resolve_provider_configuration(args, tmp_path)

    assert profile == "balanced"
    assert model == "gpt-6.2-sol"


def test_app_does_not_mutate_process_arguments(monkeypatch):
    monkeypatch.setattr(cli.sys, "argv", ["gptchangelog", "--help"])
    monkeypatch.setattr(cli, "_has_prompt_terminal", lambda: False)
    original = list(cli.sys.argv)
    assert cli._normalized_argv([]) == ["generate"]
    assert cli.sys.argv == original


@pytest.mark.parametrize(
    "tty,ci,interactive",
    [(True, False, True), (False, False, False), (True, True, False)],
)
def test_bare_cli_defaults_to_interactive_in_a_terminal(
    monkeypatch, tty, ci, interactive
):
    for stream in ("stdin", "stdout", "stderr"):
        monkeypatch.setattr(cli.sys, stream, _Stream(tty))
    monkeypatch.delenv("CI", raising=False)
    if ci:
        monkeypatch.setenv("CI", "true")
    expected = ["generate", "--interactive"] if interactive else ["generate"]
    assert cli._normalized_argv([]) == expected
    assert cli._normalized_argv(["generate"]) == ["generate"]


@pytest.mark.parametrize("api_key", [None, "test-key"])
@pytest.mark.parametrize("config_provider", [None, "codex", "openai"])
def test_default_provider_is_codex_unless_selected(
    tmp_path, monkeypatch, api_key, config_provider
):
    for name in (
        "GPTCHANGELOG_PROVIDER",
        "GPTCHANGELOG_PROFILE",
        "GPTCHANGELOG_MODEL",
        "OPENAI_API_KEY",
    ):
        monkeypatch.delenv(name, raising=False)
    if api_key or config_provider == "openai":
        monkeypatch.setenv("OPENAI_API_KEY", api_key or "test-key")
    monkeypatch.setattr(
        cli, "_load_config", lambda *args, **kwargs: {"provider": config_provider}
    )
    monkeypatch.setattr(cli, "has_codex_auth", lambda: True)
    args = SimpleNamespace(
        provider=None, profile=None, model=None, timeout=10.0, max_retries=0
    )

    settings, profile, model = cli.resolve_provider_configuration(args, tmp_path)

    assert settings.provider == (config_provider or "codex")
    assert profile == "balanced"
    assert model == "gpt-6.2-sol"
