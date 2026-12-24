# Architecture

GPTChangelog separates deterministic release mechanics from model-assisted writing.

```mermaid
flowchart LR
    CLI[CLI request] --> Config[Validated configuration]
    Config --> Git[Validated Git range]
    Git --> Version[Deterministic SemVer]
    Git --> Draft[One structured model request]
    Version --> Render[Localized renderer]
    Draft --> Validate[Source and schema validation]
    Validate --> Render
    Render --> Artifact[Markdown or JSON]
    Artifact --> Writer[Atomic changelog writer]
```

## Invariants

The model never controls:

- Git reference resolution
- whether the root commit is included
- the semantic-version increment
- Markdown headings or insertion position
- file replacement and duplicate handling

Model output is accepted only when it satisfies the structured schema and every release-note item refers to commits in the analyzed range.

## Git analysis

The Git layer resolves `--to` and finds a release baseline when `--since` is omitted.
A newer tag on a separate release merge is eligible if a reachable parent has the
same tree and contains all the other parent commits. Invalid refs and Git command
failures propagate to the CLI.

Commit analysis produces typed records containing source SHA, message, author, timestamp, changed files, statistics, classification, breaking-change state, issue references, and components. Noise filtering records what was skipped instead of disguising an invalid range as an empty release.

## Version policy

Semantic versioning is deterministic:

- explicit Conventional Commit `!` or a blank-line-separated breaking footer: major
- feature: minor
- fixes and maintenance: patch

The parser validates the current version and preserves an existing `v` prefix. A model response cannot downgrade or otherwise replace the calculated result.

## Generation

The generation path first condenses commit messages with GPT-6 Luna in batches of
up to 40, using the model's default reasoning effort. A strict per-ID schema and
local validation reject omitted or unknown IDs and invalid descriptions. Only
message text changes; original metadata, categories, and version decisions are
retained. The selected release model then receives the processed messages.

Commit data is delimited as untrusted source content at every stage. Each draft
schema contains a summary, one required assignment property per input ID,
and topic descriptions.
The release model groups commits by outcome across all batches within a
category. Each topic produces one sentence and retains its source IDs in JSON.
For every section with at least 24 records, the prompt suggests
roughly one topic per six commits. This is a writing guideline. The schema
still allows a separate topic for every commit, so unrelated changes and
required actions can remain distinct.

Git analysis assigns non-breaking fixes with an explicit CI scope to CI/CD.
It also recognizes fixes confined to pipeline files, CI scripts and their
tests, allowing accompanying documentation. A change to application code
alongside a workflow file stays in Bug Fixes unless explicitly scoped to CI.

Both providers use GPT-6.2 Sol for the balanced profile and GPT-6.2 Astra for
the quality profile. The OpenAI provider uses
the Responses API with Structured Outputs. The Codex provider delegates
authentication and execution to the supported Codex client instead of parsing
cached credentials, and ignores personal Codex configuration to retain model defaults.

Each preprocessing request is bounded separately. Only condensed messages
are measured against the draft budget. Requests over 100,000 characters or
1,000 enum values split at record boundaries. Each partial draft is validated
before its topics become inputs to the next pass. A topic uses its first ID
as a representative and keeps the full mapping to source commits locally.
The final assignments expand back into the original IDs. If a record cannot
fit or a pass reduces neither the record count nor the request count, the
command fails before writing output.

## Rendering and validation

The renderer owns localized section labels, ordering, headings, links, contributors, and Markdown escaping. Supported locales are English, French, and Spanish.

Validation rejects:

- unresolved template placeholders
- Markdown code fences around the artifact
- malformed or repeated release headings
- unknown source commit IDs
- omitted, repeated, or cross-category source commit IDs
- invalid semantic versions
- empty structured drafts

The old heuristic quality score is not a release gate; actionable validation results are.

## File writing

The writer reads UTF-8, validates the existing document, rejects an existing target version unless forced, preserves `[Unreleased]`, writes a temporary sibling file, flushes it, and atomically replaces the target. Failures propagate and leave the original intact.

## CLI and UI

Diagnostics use stderr. Raw Markdown or JSON uses stdout only for `--dry-run` or `--output -`. Textual is optional and auto-selected only when both input and output are interactive terminals.

The CLI passes repository paths through APIs rather than changing the process-wide working directory.

## Testing strategy

Unit and integration tests cover Git range edge cases, deterministic versions,
provider failures, structured response parsing, localization, writer atomicity,
duplicate releases, output stream separation, non-TTY UI behavior, rendered
Markdown and JSON contracts, and configuration precedence.
