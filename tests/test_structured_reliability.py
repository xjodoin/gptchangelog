"""Regression coverage for complete structured changelog source assignments."""

from datetime import datetime, timezone

import pytest

from gptchangelog import enhanced_openai_utils, openai_client
from gptchangelog.enhanced_git_utils import CommitInfo
from gptchangelog.enhanced_openai_utils import (
    ChangelogValidationError,
    EnhancedChangelogGenerator,
    generate_enhanced_changelog_and_version,
    generate_enhanced_changelog_result,
)


def _commit(commit_id: str, message: str, commit_type: str) -> CommitInfo:
    return CommitInfo(
        hash=commit_id,
        message=message,
        author="Test User",
        date=datetime.now(timezone.utc),
        files_changed=["src/example.py"],
        insertions=1,
        deletions=0,
        commit_type=commit_type,
        scope=None,
        is_breaking=False,
        issue_refs=[],
        components={"backend"},
    )


def _stats(commits):
    return {
        "by_type": {commit.commit_type: 1 for commit in commits},
        "breaking_changes": 0,
        "total_files_changed": len(commits),
        "total_insertions": len(commits),
        "total_deletions": 0,
        "most_changed_components": [("backend", len(commits))],
        "date_range": (commits[-1].date, commits[0].date),
    }


def _assignment_payload(assignments, topic_descriptions):
    return {
        "summary": "A concise release summary.",
        "assignments": assignments,
        "topic_descriptions": topic_descriptions,
    }


def _two_assignments():
    return {
        "feat001": {"category": "feat", "topic": "topic_1"},
        "fix0001": {"category": "fix", "topic": "topic_1"},
    }


def _two_topic_descriptions():
    return {
        "feat": {"topic_1": "Adds a useful feature"},
        "fix": {"topic_1": "Fixes an edge case"},
    }


def test_schema_requires_an_assignment_property_for_every_source_id():
    commits = [
        _commit("feat001", "feat: add capability", "feat"),
        _commit("fix0001", "fix: repair edge case", "fix"),
    ]
    schema = enhanced_openai_utils._release_schema(commits)
    assignments = schema["properties"]["assignments"]

    assert schema["required"] == ["summary", "assignments", "topic_descriptions"]
    assert assignments["additionalProperties"] is False
    assert assignments["required"] == ["feat001", "fix0001"]
    assert set(assignments["properties"]) == {"feat001", "fix0001"}
    assert assignments["properties"] == {
        "feat001": {"$ref": "#/$defs/feat"},
        "fix0001": {"$ref": "#/$defs/fix"},
    }
    assert schema["$defs"]["feat"]["properties"]["category"]["enum"] == ["feat"]
    assert schema["$defs"]["fix"]["properties"]["category"]["enum"] == ["fix"]
    # Slots are required structurally, but unused slots may have empty strings.
    description_schema = schema["properties"]["topic_descriptions"]["properties"][
        "feat"
    ]["properties"]["topic_1"]
    assert description_schema["type"] == "string"
    assert "minLength" not in description_schema


@pytest.mark.parametrize("category", ["feat", "fix", "ci"])
def test_schema_allows_separate_topics_for_unrelated_changes(category):
    commits = [
        _commit(f"id{index:03d}", f"Change {index}", category) for index in range(25)
    ]

    schema = enhanced_openai_utils._release_schema(commits)
    assignments = schema["properties"]["assignments"]
    topic_schema = schema["$defs"][category]["properties"]["topic"]
    slots = [f"topic_{index}" for index in range(1, 26)]
    descriptions = {
        slot: f"Adds capability {index}" for index, slot in enumerate(slots)
    }
    assert topic_schema["enum"] == slots
    assert assignments["required"] == [commit.hash for commit in commits]
    assert all(
        ref == {"$ref": f"#/$defs/{category}"}
        for ref in assignments["properties"].values()
    )

    payload = _assignment_payload(
        {
            commit.hash: {"category": category, "topic": slot}
            for commit, slot in zip(commits, slots)
        },
        {category: descriptions},
    )
    _, entries = enhanced_openai_utils._validated_payload(payload, commits)
    assert [entry["commit_ids"] for entry in entries] == [
        [commit.hash] for commit in commits
    ]


def test_irreducible_schema_stops_instead_of_dumping_commit_messages(monkeypatch):
    commits = [
        _commit("feat001", "Add reports", "feat"),
        _commit("feat002", "Add scheduling", "feat"),
    ]
    monkeypatch.setattr(enhanced_openai_utils, "MAX_STRUCTURED_ENUM_VALUES", 2)
    calls = []

    def respond(**kwargs):
        schema = kwargs["json_schema"]
        calls.append(schema["title"])
        if schema["title"] == "gptchangelog_commit_messages":
            return {c.hash: c.message for c in commits}
        (key,) = schema["properties"]["assignments"]["required"]
        return _assignment_payload(
            {key: {"category": "feat", "topic": "topic_1"}},
            {"feat": {"topic_1": "Independent feature " + key}},
        )

    monkeypatch.setattr(openai_client, "create_structured_response", respond)
    with pytest.raises(ChangelogValidationError, match="smaller release range"):
        EnhancedChangelogGenerator().generate_enhanced_changelog_result(
            commits, "1.3.0", {}
        )
    assert calls == ["gptchangelog_commit_messages"] + ["gptchangelog_release"] * 2


def test_assignment_contract_rejects_terra_like_cross_category_output():
    commits = [
        _commit("feat001", "feat: add capability", "feat"),
        _commit("fix0001", "fix: repair edge case", "fix"),
    ]
    assignments = _two_assignments()
    assignments["fix0001"]["category"] = "feat"

    with pytest.raises(ChangelogValidationError, match="expected 'fix'"):
        enhanced_openai_utils._validated_payload(
            _assignment_payload(assignments, _two_topic_descriptions()), commits
        )


@pytest.mark.parametrize(
    ("assignments", "message"),
    [
        (
            {
                "feat001": {"category": "feat", "topic": "topic_1"},
                "unknown": {"category": "fix", "topic": "topic_1"},
            },
            "unknown commit IDs",
        ),
        ({"feat001": {"category": "feat", "topic": "topic_1"}}, "omitted commit IDs"),
    ],
)
def test_assignment_contract_rejects_unknown_and_missing_source_ids(
    assignments, message
):
    commits = [
        _commit("feat001", "feat: add capability", "feat"),
        _commit("fix0001", "fix: repair edge case", "fix"),
    ]

    with pytest.raises(ChangelogValidationError, match=message):
        enhanced_openai_utils._validated_payload(
            _assignment_payload(assignments, _two_topic_descriptions()), commits
        )


def test_assignments_group_same_category_topic_with_one_shared_description():
    commits = [
        _commit("feat001", "feat: add capability", "feat"),
        _commit("feat002", "feat: improve capability", "feat"),
        _commit("fix0001", "fix: repair edge case", "fix"),
    ]
    assignments = _two_assignments()
    assignments["feat002"] = {"category": "feat", "topic": "topic_1"}

    descriptions = _two_topic_descriptions()
    descriptions["feat"]["topic_2"] = ""
    _summary, entries = enhanced_openai_utils._validated_payload(
        _assignment_payload(assignments, descriptions), commits
    )

    assert entries[0] == {
        "category": "feat",
        "description": "Adds a useful feature",
        "commit_ids": ["feat001", "feat002"],
    }
    assert entries[1]["commit_ids"] == ["fix0001"]


def _consolidated_docs_payload():
    commits = [
        _commit(f"docs{index:03d}", f"docs: update guide {index}", "docs")
        for index in range(11)
    ]
    payload = _assignment_payload(
        {commit.hash: {"category": "docs", "topic": "topic_1"} for commit in commits},
        {"docs": {f"topic_{index}": "" for index in range(1, 12)}},
    )
    payload["topic_descriptions"]["docs"]["topic_1"] = "Updates the guides"
    return commits, payload


@pytest.mark.parametrize("unused_description", ["", " \n\t", "An unused description"])
def test_unused_topic_descriptions_do_not_prevent_consolidation(unused_description):
    commits, payload = _consolidated_docs_payload()
    payload["topic_descriptions"]["docs"]["topic_6"] = unused_description

    _summary, entries = enhanced_openai_utils._validated_payload(payload, commits)

    assert entries == [
        {
            "category": "docs",
            "description": "Updates the guides",
            "commit_ids": [commit.hash for commit in commits],
        }
    ]


@pytest.mark.parametrize("description", ["", " \n\t"])
def test_used_topic_requires_nonempty_description(description):
    commits, payload = _consolidated_docs_payload()
    payload["assignments"][commits[-1].hash]["topic"] = "topic_6"
    payload["topic_descriptions"]["docs"]["topic_6"] = description

    with pytest.raises(ChangelogValidationError, match="docs/topic_6 is empty"):
        enhanced_openai_utils._validated_payload(payload, commits)


@pytest.mark.parametrize("description", [None, 123])
def test_unused_topic_description_must_still_be_a_string(description):
    commits, payload = _consolidated_docs_payload()
    payload["topic_descriptions"]["docs"]["topic_6"] = description

    with pytest.raises(ChangelogValidationError, match="docs/topic_6"):
        enhanced_openai_utils._validated_payload(payload, commits)


def test_structured_request_and_rich_result_preserve_provenance(monkeypatch):
    commits = [
        _commit("feat001", "feat: add capability", "feat"),
        _commit("fix0001", "fix: repair edge case", "fix"),
    ]
    calls = []

    def structured_response(**kwargs):
        calls.append(kwargs)
        if kwargs["model"] == "gpt-6-luna":
            return {commit.hash: commit.message for commit in commits}
        return _assignment_payload(_two_assignments(), _two_topic_descriptions())

    monkeypatch.setattr(
        openai_client, "create_structured_response", structured_response
    )

    result = generate_enhanced_changelog_result(
        commits,
        "1.2.3",
        "example",
        _stats(commits),
        extra_context={"current_date": "2026-08-21"},
    )

    assert len(calls) == 2
    assignments = calls[1]["json_schema"]["properties"]["assignments"]
    assert assignments["required"] == ["feat001", "fix0001"]
    assert '"category_partitions"' in calls[1]["prompt"]
    assert '"topic_slot_limits"' in calls[1]["prompt"]
    assert result.version == "1.3.0"
    assert result.summary == "A concise release summary."
    assert result.used_fallback is False
    assert result.entries[0].commit_ids == ("feat001",)
    assert result.entries[0].as_dict()["commit_ids"] == ["feat001"]


def test_tuple_api_remains_compatible_with_legacy_entry_payload(monkeypatch):
    commits = [_commit("feat001", "feat: add capability", "feat")]
    monkeypatch.setattr(
        openai_client,
        "create_structured_response",
        lambda **kwargs: (
            {commit.hash: commit.message for commit in commits}
            if kwargs["model"] == "gpt-6-luna"
            else {
                "summary": "A concise release summary.",
                "entries": [
                    {"description": "Adds a useful feature", "commit_ids": ["feat001"]}
                ],
            }
        ),
    )

    changelog, version = generate_enhanced_changelog_and_version(
        commits, "1.2.3", "example", _stats(commits)
    )

    assert version == "1.3.0"
    assert "Adds a useful feature" in changelog


def test_provider_error_remains_fail_closed(monkeypatch):
    commits = [_commit("feat001", "feat: add capability", "feat")]
    monkeypatch.setattr(
        openai_client,
        "create_structured_response",
        lambda **_kwargs: (_ for _ in ()).throw(RuntimeError("provider unavailable")),
    )

    with pytest.raises(RuntimeError, match="provider unavailable"):
        EnhancedChangelogGenerator().generate_enhanced_changelog_result(
            commits, "1.3.0", {"current_date": "2026-08-21"}
        )
