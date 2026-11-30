#!/bin/bash

set -euo pipefail

if ! command -v uv >/dev/null; then
    printf '%s\n' 'uv is required to prepare a release.' >&2
    exit 1
fi

cd "$(dirname "${BASH_SOURCE[0]}")"
if [[ -n "$(git status --porcelain)" ]]; then
    printf '%s\n' 'Commit or stash your work before preparing a release.' >&2
    exit 1
fi
branch=$(git symbolic-ref --short HEAD)
head=$(git rev-parse HEAD)
git remote get-url origin >/dev/null
uv sync --locked --extra release

release_dir=$(mktemp -d "${TMPDIR:-/tmp}/gptchangelog-release.XXXXXX")
confirmed=false
pushed=false
cleanup() {
    local status=$?
    if (( status == 0 )) || [[ "$confirmed" == false ]]; then
        rm -rf "$release_dir"
    else
        printf 'Release preparation stopped. The draft and any build artifacts are in %s.\n' "$release_dir" >&2
        if [[ "$pushed" == true ]]; then
            printf 'The commit and tag were pushed. Retry the PyPI upload with ./deploy.sh "%s/dist".\n' "$release_dir" >&2
        else
            printf '%s\n' 'Inspect git status and the local tag before retrying.' >&2
        fi
    fi
}
trap cleanup EXIT

draft="$release_dir/release.json"
if [[ -t 0 && -t 2 ]]; then
    uv run --no-sync gptchangelog generate --to "$head" --interactive --dry-run --format json > "$draft"
else
    uv run --no-sync gptchangelog generate --to "$head" --dry-run --format json > "$draft"
fi
version=$(uv run --no-sync python scripts/release_metadata.py preview "$draft")
if [[ -z "$version" ]]; then
    printf '%s\n' 'No changes to release.'
    exit 0
fi

tag="v$version"
if git show-ref --verify --quiet "refs/tags/$tag"; then
    printf 'Tag %s already exists.\n' "$tag" >&2
    exit 1
fi
printf 'Build, tag, and publish %s from %s? [y/N] ' "$tag" "$branch"
read -r confirmation || exit 0
if [[ "$confirmation" != [yY] && "$confirmation" != [yY][eE][sS] ]]; then
    printf '%s\n' 'Release cancelled.'
    exit 0
fi

if [[ "$(git rev-parse HEAD)" != "$head" || "$(git symbolic-ref --short HEAD)" != "$branch" || -n "$(git status --porcelain)" ]]; then
    printf '%s\n' 'The working tree or branch changed while preparing the draft.' >&2
    exit 1
fi

confirmed=true
uv run --no-sync python scripts/release_metadata.py apply "$draft"
uv build --out-dir "$release_dir/dist"
uv run --no-sync twine check --strict "$release_dir/dist/"*
uv run --no-sync python scripts/release_metadata.py check-dist "$release_dir/dist" "$tag"

git add -- CHANGELOG.md gptchangelog/__init__.py
git commit -m "Release version $version"
git tag -a "$tag" -m "Release version $version"
git push --atomic origin "HEAD:refs/heads/$branch" "refs/tags/$tag:refs/tags/$tag"
pushed=true
./deploy.sh "$release_dir/dist"
printf 'Published %s.\n' "$tag"
