#!/bin/bash

set -euo pipefail

if ! command -v uv >/dev/null; then
    printf '%s\n' 'uv is required to deploy the package.' >&2
    exit 1
fi

if (( $# > 1 )); then
    printf '%s\n' 'Usage is ./deploy.sh [distribution-directory].' >&2
    exit 2
fi

uv sync --locked --extra release
if (( $# == 1 )); then
    dist_dir=$1
else
    dist_dir=$(mktemp -d "${TMPDIR:-/tmp}/gptchangelog-dist.XXXXXX")
    printf 'Building distributions in %s.\n' "$dist_dir"
    uv build --out-dir "$dist_dir"
fi

artifacts=("$dist_dir/"*.whl "$dist_dir/"*.tar.gz)
uv run --no-sync twine check --strict "${artifacts[@]}"
uv run --no-sync twine upload --skip-existing "${artifacts[@]}"
