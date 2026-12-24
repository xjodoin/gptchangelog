"""Regression tests for the Luna-to-Sol commit processing pipeline."""

import json
from contextlib import contextmanager
from datetime import datetime, timezone

import pytest

from gptchangelog import enhanced_openai_utils, openai_client
from gptchangelog.enhanced_git_utils import CommitInfo
from gptchangelog.enhanced_openai_utils import (
    ChangelogValidationError,
    EnhancedChangelogGenerator,
)


def _commit(index):
    return CommitInfo(
        hash=f"commit{index:04d}",
        message=f"Original verbose commit message {index}",
        author="Test User",
        date=datetime.now(timezone.utc),
        files_changed=["src/example.py"],
        insertions=1,
        deletions=0,
        commit_type="feat" if index % 2 else "fix",
        scope="example",
        is_breaking=index == 1,
        issue_refs=[f"#{index}"],
        components={"backend"},
    )


@pytest.mark.parametrize("model", ["gpt-6.2-sol", "custom-release-model"])
def test_167_commits_use_luna_batches_then_selected_model(monkeypatch, model):
    commits = [_commit(index) for index in range(167)]
    original_messages = [commit.message for commit in commits]
    calls = []
    stages = []
    active = []

    @contextmanager
    def progress(description):
        stages.append(description)
        active.append(description)
        yield
        active.pop()

    def respond(**kwargs):
        assert len(active) == 1 and kwargs["model"] in active[0]
        calls.append(kwargs)
        schema = kwargs["json_schema"]
        if kwargs["model"] == "gpt-6-luna":
            assert "reasoning" not in kwargs
            assert schema["additionalProperties"] is False
            return {
                commit_id: f"Condensed {commit_id}" for commit_id in schema["required"]
            }
        assert kwargs["model"] == model
        return {
            "summary": "A useful release.",
            "assignments": {
                commit_id: {
                    "category": assignment["$ref"].rsplit("/", 1)[1],
                    "topic": "topic_1",
                }
                for commit_id, assignment in schema["properties"]["assignments"][
                    "properties"
                ].items()
            },
            "topic_descriptions": {
                category: {
                    topic: (f"Updates {category}" if topic == "topic_1" else "")
                    for topic in topics["required"]
                }
                for category, topics in schema["properties"]["topic_descriptions"][
                    "properties"
                ].items()
            },
        }

    monkeypatch.setattr(openai_client, "create_structured_response", respond)
    result = EnhancedChangelogGenerator(
        model, progress=progress
    ).generate_enhanced_changelog_result(
        commits, "2.0.0", {"current_date": "2026-10-15"}
    )

    assert [len(call["json_schema"]["required"]) for call in calls[:-1]] == [
        40,
        40,
        40,
        40,
        7,
    ]
    assert [call["model"] for call in calls] == ["gpt-6-luna"] * 5 + [model]
    assert stages == [
        "Processing batch 1/5 with gpt-6-luna (commits 1–40 of 167)",
        "Processing batch 2/5 with gpt-6-luna (commits 41–80 of 167)",
        "Processing batch 3/5 with gpt-6-luna (commits 81–120 of 167)",
        "Processing batch 4/5 with gpt-6-luna (commits 121–160 of 167)",
        "Processing batch 5/5 with gpt-6-luna (commits 161–167 of 167)",
        f"Drafting release notes with {model}",
        "Validating release notes",
    ]
    assert active == []
    prompt_data = json.loads(calls[-1]["prompt"].split("\n")[1])
    assert prompt_data["suggested_topic_counts"] == {"fix": 14, "feat": 14}
    assert prompt_data["topic_slot_limits"]["fix"] == 84
    assert (
        len(calls[-1]["json_schema"]["$defs"]["fix"]["properties"]["topic"]["enum"])
        == 84
    )
    processed = [
        record
        for records in prompt_data["category_partitions"].values()
        for record in records
    ]
    assert len(processed) == 167
    for record in processed:
        assert record["message"] == f"Condensed {record['id']}"
        assert record["scope"] == "example"
        assert record["issues"]
        assert record["components"] == ["backend"]
    assert [commit.message for commit in commits] == original_messages
    assert {source for entry in result.entries for source in entry.commit_ids} == {
        commit.hash for commit in commits
    }
    assert result.entries[0].category == "breaking"
    assert result.version == "2.0.0"
    assert result.used_fallback is False


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"unknown": "Invented change"},
        {"commit0000": "Valid change", "unknown": "Invented change"},
        {"commit0000": " "},
        {"commit0000": 123},
        {"commit0000": "x" * 501},
    ],
)
def test_invalid_processing_stops_before_release_generation(monkeypatch, payload):
    calls = []

    def respond(**kwargs):
        calls.append(kwargs)
        return payload

    monkeypatch.setattr(openai_client, "create_structured_response", respond)
    with pytest.raises(ChangelogValidationError, match="Commit processing"):
        EnhancedChangelogGenerator("gpt-6.2-sol").generate_enhanced_changelog_result(
            [_commit(0)], "1.0.1", {}
        )
    assert [call["model"] for call in calls] == ["gpt-6-luna"]


def test_duplicate_ids_are_rejected_before_processing(monkeypatch):
    def unexpected(**kwargs):
        pytest.fail("Duplicate source IDs must be rejected before calling a provider")

    monkeypatch.setattr(openai_client, "create_structured_response", unexpected)
    with pytest.raises(ChangelogValidationError, match="duplicate commit ID"):
        EnhancedChangelogGenerator().generate_enhanced_changelog_result(
            [_commit(0), _commit(0)], "1.0.1", {}
        )


def test_empty_release_does_not_call_either_model(monkeypatch):
    def unexpected(**kwargs):
        pytest.fail("Empty releases must not call a provider")

    monkeypatch.setattr(openai_client, "create_structured_response", unexpected)
    result = EnhancedChangelogGenerator().generate_enhanced_changelog_result(
        [], "1.0.0", {}
    )
    assert result.entries == ()
    assert result.version == "1.0.0"


def test_processing_preserves_literal_source_details_and_metadata(monkeypatch):
    commit = _commit(0)
    monkeypatch.setattr(
        openai_client,
        "create_structured_response",
        lambda **kwargs: {commit.hash: "  Document  `$TOKEN`\nconfiguration.  "},
    )
    processed = EnhancedChangelogGenerator()._process_commits([commit])
    assert processed == [commit._replace(message="Document `$TOKEN` configuration.")]


def test_release_provider_failure_after_processing_is_propagated(monkeypatch):
    calls = []

    def respond(**kwargs):
        calls.append(kwargs["model"])
        if kwargs["model"] == "gpt-6-luna":
            return {"commit0000": "Fixes a defect"}
        raise openai_client.ProviderError("Sol timed out")

    monkeypatch.setattr(openai_client, "create_structured_response", respond)
    with pytest.raises(openai_client.ProviderError, match="Sol timed out"):
        EnhancedChangelogGenerator("gpt-6.2-sol").generate_enhanced_changelog_result(
            [_commit(0)], "1.0.1", {}
        )
    assert calls == ["gpt-6-luna", "gpt-6.2-sol"]


def test_grouping_guidance_keeps_all_topics_available_for_unrelated_fixes():
    generator = EnhancedChangelogGenerator()
    commits = [
        _commit(i)._replace(commit_type=kind, is_breaking=False)
        for i, kind in enumerate(
            ["fix"] * 100 + ["ci"] * 27 + ["feat"] * 30 + ["chore"] * 83 + ["test"] * 25
        )
    ]
    data = json.loads(generator._model_prompt(commits, {}).splitlines()[1])
    assert data["suggested_topic_counts"] == {
        "fix": 17,
        "ci": 5,
        "feat": 5,
        "chore": 14,
        "test": 5,
    }
    assert data["topic_slot_limits"]["fix"] == 100
    assert data["topic_slot_limits"]["ci"] == 27

    small = json.loads(generator._model_prompt(commits[:3], {}).splitlines()[1])
    assert small["suggested_topic_counts"] == {}


def _group_by_category(schema):
    categories = schema["properties"]["topic_descriptions"]["properties"]
    return {
        "summary": "Grouped release.",
        "assignments": {
            key: {"category": ref["$ref"].split("/")[-1], "topic": "topic_1"}
            for key, ref in schema["properties"]["assignments"]["properties"].items()
        },
        "topic_descriptions": {
            kind: {
                slot: f"Grouped {kind}." if slot == "topic_1" else ""
                for slot in slots["required"]
            }
            for kind, slots in categories.items()
        },
    }


def test_large_raw_history_is_condensed_before_size_check(monkeypatch):
    commits = [
        _commit(i)._replace(
            commit_type="chore",
            is_breaking=False,
            message="TK-2684 "
            + "Long explanation. " * 25
            + "\n\nCo-Authored-By: Example <test@example.com>",
        )
        for i in range(344)
    ]
    generator = EnhancedChangelogGenerator()
    assert len(generator._model_prompt(commits, {})) > 100_000
    batches = []
    drafts = []

    def respond(**kwargs):
        prompt = kwargs["prompt"]
        assert len(prompt) <= 100_000
        assert "Co-Authored-By" not in prompt
        schema = kwargs["json_schema"]
        if schema["title"] == "gptchangelog_commit_messages":
            batches.append(len(schema["required"]))
            return {key: "Condensed." for key in schema["required"]}
        drafts.append(json.loads(prompt.splitlines()[1]))
        return _group_by_category(schema)

    monkeypatch.setattr(openai_client, "create_structured_response", respond)
    result = generator.generate_enhanced_changelog_result(commits, "1.0.1", {})
    assert batches == [40] * 8 + [24]
    assert len(drafts) == 1
    assert drafts[0]["suggested_topic_counts"] == {"chore": 58}
    assert not result.used_fallback
    assert len(result.entries) == 1
    assert result.entries[0].commit_ids == tuple(c.hash for c in commits)
    assert "Long explanation" not in result.changelog


@pytest.mark.parametrize("limit", ["chars", "enums"])
def test_multilevel_drafting_preserves_sources_and_categories(monkeypatch, limit):
    commits = [
        _commit(i)._replace(is_breaking=False, message="Long body " * 120)
        for i in range(32)
    ]
    # Exercise both the initial character limit and the strict topic schema.
    if limit == "chars":
        monkeypatch.setattr(enhanced_openai_utils, "MAX_MODEL_INPUT_CHARS", 2600)
    else:
        monkeypatch.setattr(enhanced_openai_utils, "MAX_STRUCTURED_ENUM_VALUES", 6)
    draft_sizes = []
    batch_sizes = []

    def respond(**kwargs):
        assert len(kwargs["prompt"]) <= enhanced_openai_utils.MAX_MODEL_INPUT_CHARS
        schema = kwargs["json_schema"]
        if schema["title"] == "gptchangelog_commit_messages":
            batch_sizes.append(len(schema["required"]))
            return {key: "Description " * 30 for key in schema["required"]}
        count = len(schema["properties"]["assignments"]["required"])
        assert (
            count + len(schema["$defs"])
            <= enhanced_openai_utils.MAX_STRUCTURED_ENUM_VALUES
        )
        draft_sizes.append(count)
        return _group_by_category(schema)

    monkeypatch.setattr(openai_client, "create_structured_response", respond)
    result = EnhancedChangelogGenerator().generate_enhanced_changelog_result(
        commits, "1.1.0", {}
    )
    assert not result.used_fallback
    assert sum(batch_sizes) == len(commits)
    if limit == "chars":
        assert max(batch_sizes) < len(commits)
    else:
        assert draft_sizes == [4] * 15
    assert len(draft_sizes) > 2
    assert len(result.entries) == 2
    for entry in result.entries:
        assert entry.commit_ids == tuple(
            c.hash for c in commits if c.commit_type == entry.category
        )


def test_invalid_partial_draft_never_reaches_the_next_pass(monkeypatch):
    monkeypatch.setattr(enhanced_openai_utils, "MAX_STRUCTURED_ENUM_VALUES", 4)
    commits = [_commit(i)._replace(is_breaking=False) for i in range(4)]
    drafts = []

    def respond(**kwargs):
        schema = kwargs["json_schema"]
        if schema["title"] == "gptchangelog_commit_messages":
            return {c.hash: c.message for c in commits}
        drafts.append(schema)
        payload = _group_by_category(schema)
        del payload["assignments"][commits[0].hash]
        return payload

    monkeypatch.setattr(openai_client, "create_structured_response", respond)
    with pytest.raises(ChangelogValidationError, match="omitted commit IDs"):
        EnhancedChangelogGenerator().generate_enhanced_changelog_result(
            commits, "1.1.0", {}
        )
    assert len(drafts) == 1


def test_explicit_legacy_fallback_omits_bodies_and_trailers():
    commit = _commit(0)._replace(
        message="Fix the import\n\nReview history\n\nCo-Authored-By: Name <user@example.com>"
    )
    notes = EnhancedChangelogGenerator()._generate_fallback_changelog(
        [commit], "1.0.1", {}
    )
    assert notes.endswith("- Fix the import\n")
