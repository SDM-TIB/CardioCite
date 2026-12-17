"""Reapply the recorded JSON edit programs without a model or network access."""

import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from pipeline.ocr.blocks import blocks, compact, reconcile


def load(path):
    return json.loads(path.read_bytes())


def check(page, readers):
    request = load(page / "request.json")
    program = load(page / "program.json")
    expected = load(page / "output.json")
    words = page / "words.json"
    if hashlib.sha256(words.read_bytes()).hexdigest() != expected["words_sha256"]:
        raise ValueError(f"{page.name}: PDF word digest mismatch")
    if request["images"] != [expected["image_sha256"]]:
        raise ValueError(f"{page.name}: page image digest mismatch")

    rows = {name: data[request["page_id"]] for name, data in readers.items()}
    source, warnings = blocks(rows, tuple(request["size"]))
    if compact(source) != request["blocks"] or warnings != expected["source_warnings"]:
        raise ValueError(f"{page.name}: OCR alternatives differ")
    result = reconcile(program, source, tuple(request["size"]))
    links = []
    for index, figure in enumerate(result["figures"], 1):
        path = f"../../figures/{page.name}-{index:02}.png"
        digest = hashlib.sha256((page / path).read_bytes()).hexdigest()
        figure.update(file=path, sha256=digest)
        links.append(f"![Figure {index}]({path})")
    if links:
        result["content_md"] = (result["content_md"] + "\n\n" + "\n".join(links)).strip()
    for field, value in result.items():
        if expected[field] != value:
            raise ValueError(f"{page.name}: mismatch in {field}")
    return len(result["layout_json"])


if __name__ == "__main__":
    root = Path(__file__).parent
    readers = {}
    for name in ("chandra", "miner", "paddle"):
        files = (root.parent / "readers" / name).glob("p*.json")
        readers[name] = {r["page_id"]: r for r in map(load, files)}
    count = sum(check(root / f"p{i:04}", readers) for i in range(1, 37))
    print(f"Verified the merge for 36 pages and {count} layout blocks.")
