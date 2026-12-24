---
title: Advanced Usage
description: CI, JSON output, large ranges, validation, and troubleshooting.
---

# Advanced Usage

## CI-friendly output

```bash
gptchangelog generate \
  --provider openai \
  --since "$PREVIOUS_TAG" \
  --to "$GITHUB_SHA" \
  --dry-run --format json > release.json
```

Supply `OPENAI_API_KEY` through the CI environment. Creating a `.env` file does not export the variable and is not required by GPTChangelog.

## JSON artifact

```bash
gptchangelog generate --dry-run --format json > release.json
jq -r '.changelog' release.json > release.md
jq -r '.version' release.json
```

The JSON object includes repository metadata, range labels and commit SHAs, version, changelog,
contributors, statistics, validation results, both model IDs, and a
`provenance` object. Provenance contains normalized entries with source commit
IDs and source and covered commit counts. The legacy `used_fallback` field
remains `false` for grouped drafts. An empty or fully filtered range returns `status: no_changes`,
a null version, and zero commit counts without contacting a provider.

```bash
jq '.provenance | {source_commit_count, covered_commit_count, entries}' release.json
```

## Validate without writing

```bash
gptchangelog generate --check --ui plain
```

Validation checks:

- Git references and range resolution
- semantic-version release tags and baseline ancestry
- monotonic semantic version
- structured model response schema
- source commit coverage
- allowed localized sections
- duplicate headings and release versions
- unresolved placeholders and Markdown fences
- safe insertion into the target changelog

## Large ranges

GPTChangelog condenses up to 40 commits per request. If the resulting
draft prompt exceeds 100,000 characters or the schema exceeds 1,000 enum
values, it groups smaller sets of changes first. This can require additional
model calls. Every final entry lists its original commit IDs in JSON.

If a single record is too large or the topics cannot be combined within
the limits, generation stops without writing a changelog. The error identifies
the oversized record or suggests choosing a smaller release range.

```bash
gptchangelog generate --since v3.0.0 --to v3.1.0
```

## Request timeouts

Codex has 120 seconds per commit batch and 600 seconds per release
drafting request. OpenAI requests default to 120 seconds. To override
the limit for every request, pass a positive number of seconds.

```bash
gptchangelog generate --interactive --timeout 900
```

When the local time limit expires, GPTChangelog stops the Codex process and
reports the timeout. Transient service errors still use `--max-retries`
(two retries by default).

## Custom rendering

Use JSON when you need HTML, Slack, or another presentation:

```bash
gptchangelog generate --dry-run --format json \
  | jq -r '.changelog' \
  | pandoc -f markdown -t html > release.html
```

## Troubleshooting

Enable diagnostic logging:

```bash
GPTCHANGELOG_DEBUG=1 gptchangelog generate --check
```

Check configuration and authentication without a model request:

```bash
gptchangelog config validate
codex login status
```

Errors are reported on stderr and return nonzero. GPTChangelog does not silently convert Git, provider, validation, or file-write failures into successful runs.
