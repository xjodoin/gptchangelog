import json
from pathlib import Path

import pytest

from gptchangelog.enhanced_git_utils import EnhancedCommitAnalyzer
from gptchangelog.enhanced_openai_utils import (
    EnhancedChangelogGenerator,
    _commit_category,
)


@pytest.fixture
def analyzer(tmp_path):
    import git

    git.Repo.init(tmp_path)
    return EnhancedCommitAnalyzer(str(tmp_path))


def test_unreleased_alert_rule_cleanup_is_not_breaking(analyzer):
    message = """fix(alert-rules): restrict questionnaire score to sum-scored questionnaires (TK-2578)

The score_path value kind is removed. The score JSON only ever holds a value
for SUM questionnaires, so the speculative API option had no reachable use
case. Migration 0033 is regenerated rather than superseded, as it has not been
applied anywhere.
"""
    files = [
        "alert_system/docs/ALERT_RULE_API.md",
        "alert_system/migrations/0033_historicalquestionnairescoredatasource.py",
        "alert_system/models.py",
        "alert_system/serializers.py",
    ]

    assert analyzer._detect_breaking_changes(message, files) is False


@pytest.mark.parametrize(
    "message",
    [
        "breaking change: remove legacy behavior",
        "Remove support for an unreleased API option",
        "Drop an unused schema field",
        "docs: explain a non-breaking API change",
        "This is not a breaking change",
        "refactor: make a backward incompatible-looking internal cleanup",
    ],
)
def test_natural_language_and_file_names_do_not_imply_breaking(analyzer, message):
    assert (
        analyzer._detect_breaking_changes(
            message, ["api/schema.py", "contracts/interface.py"]
        )
        is False
    )


@pytest.mark.parametrize(
    "message",
    [
        "feat!: remove the legacy API",
        "feat(auth)!: reject legacy tokens",
        "skip-test - feat(api)!: replace the endpoint",
        "feat: replace authentication\n\nBREAKING CHANGE: old tokens are rejected",
        "fix: replace authentication\n\nBREAKING-CHANGE: old tokens are rejected",
    ],
)
def test_explicit_conventional_breaking_markers_are_honored(analyzer, message):
    assert analyzer._detect_breaking_changes(message, []) is True


def test_breaking_commit_bodies_reach_preprocessing(analyzer, monkeypatch):
    messages = [
        "feat!: change settings\n\nRun the migration before restarting.\n\n"
        "BREAKING CHANGE: rename API_HOST to API_URL",
        "update\n\nBREAKING-CHANGE: the old settings format is unsupported",
    ]
    with analyzer.repo.config_writer() as config:
        config.set_value("user", "name", "Test")
        config.set_value("user", "email", "test@example.invalid")
    for message in messages:
        analyzer.repo.index.commit(message)

    commits = analyzer.get_enhanced_commits(None)
    assert len(commits) == 2
    assert all(commit.is_breaking for commit in commits)

    def process(**kwargs):
        records = json.loads(kwargs["prompt"].split("\n", 1)[1].rsplit("\n", 1)[0])
        assert [record["message"] for record in records] == [
            messages[1],
            messages[0].removeprefix("feat!: "),
        ]
        assert all(record["category"] == "breaking" for record in records)
        return {record["id"]: "Summarized migration details" for record in records}

    monkeypatch.setattr(
        "gptchangelog.openai_client.create_structured_response", process
    )
    EnhancedChangelogGenerator()._process_commits(commits)


@pytest.mark.parametrize(
    ("message", "expected_type", "expected_scope", "expected_subject"),
    [
        (
            "skip-test - fix(migrations): resolve pending triggers before index creation",
            "fix",
            "migrations",
            "resolve pending triggers before index creation",
        ),
        (
            "[skip ci] docs(dexcom): harden the integration spec",
            "docs",
            "dexcom",
            "harden the integration spec",
        ),
        (
            "CI-SKIP: FEAT(api): expose report status",
            "feat",
            "api",
            "expose report status",
        ),
    ],
)
def test_ci_prefixes_are_removed_before_conventional_parsing(
    analyzer, message, expected_type, expected_scope, expected_subject
):
    commit_type, scope, subject, is_breaking = analyzer._parse_conventional_commit(
        message
    )

    assert commit_type == expected_type
    assert scope == expected_scope
    assert subject == expected_subject
    assert is_breaking is False


@pytest.mark.parametrize(
    ("subject", "files", "expected"),
    [
        (
            "Add comprehensive ONCO report question key documentation",
            ["doc/onco_report_question_keys.md", "questionnaire/tests/test_onco.py"],
            "docs",
        ),
        (
            "Add DSQ interoperability documentation outlining detailed tasks",
            ["doc/dsq/01-comprendre-le-dsq.md", "doc/dsq/02-plan.md"],
            "docs",
        ),
        (
            "Add tests for legacy non-mapping input handling and improve serializer input validation",
            ["decision_tree/serializers.py", "decision_tree/tests/test_workflow.py"],
            "test",
        ),
        (
            "Add tests for legacy message handling with media attachments",
            ["assistant/services/chat.py", "assistant/tests/test_chat.py"],
            "test",
        ),
        (
            "Add questionnaire schema validation and integration tests",
            ["questionnaire/schema.py", "questionnaire/tests/test_schema.py"],
            "feat",
        ),
        (
            "Support online meeting cancellations and enhance documentation",
            ["calendar/views.py", "calendar/tests/test_cancellation.py"],
            "feat",
        ),
        (
            "Enhance Mermaid workflow generation and add comprehensive tests",
            ["questionnaire/mermaid.py", "questionnaire/tests/test_mermaid.py"],
            "feat",
        ),
    ],
)
def test_greybox_subjects_use_documented_or_tested_artifact_as_primary_signal(
    analyzer, subject, files, expected
):
    assert analyzer._infer_commit_type(subject, files) == expected


def test_file_evidence_requires_all_files_to_match(analyzer):
    assert analyzer._infer_commit_type("Revise prose", ["docs/guide.md"]) == "docs"
    assert analyzer._infer_commit_type("Exercise edge case", ["tests/test_api.py"]) == (
        "test"
    )
    assert (
        analyzer._infer_commit_type(
            "Enable schema workflow",
            ["schema/workflow.py", "tests/test_workflow.py"],
        )
        == "feat"
    )


@pytest.mark.parametrize(
    "subject, paths, expected",
    [
        ("fix(CI): repair runner", ["tools/runner.sh"], "ci"),
        ("fix: retry builds", [".github/workflows/build.yml"], "ci"),
        (
            "fix: retry reviews",
            ["scripts/ci_review.py", "scripts/test_ci_review.py", "docs/reviews.md"],
            "ci",
        ),
        ("fix: retry jobs", [".gitlab-ci.yml", "test/ci/jobs.py"], "ci"),
        ("fix: align SDK and CI", [".gitlab-ci.yml", "app/build.gradle"], "fix"),
        ("fix: repair CI instructions", ["README.md"], "fix"),
        ("fix: restore feature", [], "fix"),
        ("feat: add checks", [".gitlab-ci.yml"], "feat"),
        ("fix(ci)!: require newer runners", [".gitlab-ci.yml"], "breaking"),
    ],
)
def test_ci_fix_classification_before_drafting(analyzer, subject, paths, expected):
    repo = analyzer.repo
    with repo.config_writer() as config:
        config.set_value("user", "name", "Test")
        config.set_value("user", "email", "test@example.invalid")
    for relative in paths:
        path = Path(repo.working_dir) / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("test", encoding="utf-8")
    if paths:
        repo.index.add(paths)
    commit = analyzer.analyze_commit(repo.index.commit(subject))
    assert _commit_category(commit) == expected
    if expected != "breaking":
        assert analyzer.get_commit_statistics([commit])["by_type"] == {expected: 1}


@pytest.mark.parametrize(
    ("subject", "expected"),
    [
        ("TK-2684 Visual tests: read-only permissions", "test"),
        ("[PRJ-19] Update questionnaire visual references", "test"),
        ("TK-2781 Refresh retained form rows after overlapping read failures", "fix"),
        ("TK-2781 Refresh stale clinic forms after signing", "fix"),
        ("TK-2684 Gate access on permissions", "fix"),
        ("TK-2684 Prevent edits after sign-out", "fix"),
        ("TK-2781: Add failure reports", "feat"),
        ("[TK-34] Update the setup guide", "docs"),
        ("TK-60 - Rotate development credentials", "chore"),
    ],
)
def test_ticket_prefix_keeps_subject_classification(analyzer, subject, expected):
    assert analyzer._infer_commit_type(subject, ["src/app.ts"]) == expected


def test_ticket_conventional_scope_and_trailers(analyzer):
    message = (
        "[skip ci] TK-123: fix(api)!: retire old route\n\n"
        "Switch clients before deploying.\n\n"
        "Co-Authored-By: User <person@example.com>\n"
        "BREAKING CHANGE: clients must switch to v2\n"
        "Refs: #12\nSigned-off-by: Reviewer <review@example.com>"
    )
    with analyzer.repo.config_writer() as config:
        config.set_value("user", "name", "Test")
        config.set_value("user", "email", "test@example.invalid")
    commit = analyzer.analyze_commit(analyzer.repo.index.commit(message))
    assert commit.commit_type == "fix"
    assert commit.scope == "api"
    assert commit.is_breaking
    assert commit.issue_refs == ["TK-123", "#12"]
    assert commit.message == (
        "retire old route\n\nSwitch clients before deploying.\n\n"
        "BREAKING CHANGE: clients must switch to v2\nRefs: #12"
    )


def test_issue_references_ignore_similarly_named_terms_in_prose(analyzer):
    assert analyzer._extract_issue_references(
        "Use the ICD-10 expansion (TK-42)\n\nRefs: TK-41"
    ) == ["TK-42", "TK-41"]
