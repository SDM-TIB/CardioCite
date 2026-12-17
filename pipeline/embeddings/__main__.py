"""Build the late-interaction full-page index for an authorized collection."""

import argparse
import hashlib
import io
import json
from pathlib import Path

import numpy as np
from PIL import Image

from retrieval import search


def build(work, settings):
    sources = {}
    with (work / "merged.jsonl").open(encoding="utf-8") as source:
        for line in source:
            page = json.loads(line)
            pid = page["id"]
            path = (work / page["image"]).resolve(strict=True)
            if pid in sources or not path.is_relative_to(work.resolve()):
                raise ValueError("Duplicate page ID or non-local image")
            sources[pid] = path
    if not sources:
        raise ValueError("Empty corpus")
    index = work / "index"
    index.mkdir(mode=0o700)
    keys = sorted(sources)
    manifest = []
    model = search.encoder(**settings)
    for start in range(0, len(keys), 2):
        rgb = []
        for pid in keys[start : start + 2]:
            data = sources[pid].read_bytes()
            manifest.append([pid, hashlib.sha256(data).hexdigest()])
            with Image.open(io.BytesIO(data)) as image:
                rgb.append(image.convert("RGB"))
        for i, vector in enumerate(search.encode(model, rgb), start):
            np.save(index / f"{i}.npy", vector, allow_pickle=False)
    (index / "models.json").write_text(json.dumps(settings))
    (index / "manifest.json").write_text(json.dumps([settings["revision"], manifest]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument(
        "--models", type=Path, default=Path(__file__).with_name("models.json")
    )
    args = parser.parse_args()
    build(args.work, json.loads(args.models.read_text()))


if __name__ == "__main__":
    main()
