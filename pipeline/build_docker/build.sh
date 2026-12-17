#!/bin/sh
set -eu
cd "$(dirname "$0")"
docker compose build
docker compose run --rm pages pages --mode "${1:-study}"
docker compose run --rm ocr
docker compose run --rm captions
docker compose run --rm pages corpus
docker compose run --rm embeddings
