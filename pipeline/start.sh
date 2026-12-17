#!/bin/sh
# Build the original study collection once, then serve the same corpus and image index.
set -eu
cd "$(dirname "$0")/.."
case "${1:-study}" in
  example) exec docker compose up --build ;;
  study)
    python3 notebooks/catalog.py --check pipeline/input --require-study
    if [ -e pipeline/work/corpus.sqlite ] || [ -e pipeline/work/pages.jsonl ]; then
      echo "Existing build detected. Use 'pipeline/start.sh serve' for a complete build or move the work directory before rebuilding." >&2
      exit 1
    fi
    : "${LLM_BASE_URL:?Configure the authorized OCR editor and caption endpoint}"
    ./pipeline/build_docker/build.sh study
    ;;
  serve) ;;
  *) echo "Usage: pipeline/start.sh [study|serve|example]" >&2; exit 2 ;;
esac
test -f pipeline/work/corpus.sqlite || { echo "Missing pipeline/work/corpus.sqlite" >&2; exit 1; }
set -- -f compose.yaml -f compose.study.yaml
if [ "${CC_LOCAL_QWEN:-0}" = 1 ]; then
  set -- "$@" -f compose.local.yaml
elif [ "${CC_PROVIDER:-}" = vertex ]; then
  set -- "$@" -f compose.vertex.yaml
fi
exec docker compose "$@" up --build
