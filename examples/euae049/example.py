"""Verify the released study records and optionally assemble a local search corpus."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parents[1]))
from pipeline.corpus import build

DOC = "cbed980053d149349ef9ddc5219c97148442615cb0a07dfe6cb4571bf22fad4e"


def read(name):
    return json.loads((ROOT / name).read_bytes())


def digest(name):
    return hashlib.sha256((ROOT / name).read_bytes()).hexdigest()


def records():
    if digest("euae049.pdf") != DOC:
        raise ValueError("Unexpected source edition")
    for line in (ROOT / "SHA256SUMS").read_text().splitlines():
        expected, name = line.split("  ", 1)
        if digest(name) != expected:
            raise ValueError(name)
    index = read("embeddings/mapping.json")
    pages = read("figures/pages.json")
    crops = read("figures/captions.json")
    if len(pages) != 36 or len(crops) != 9 or digest("embeddings/tokens.npy") != index["tokens_sha256"]:
        raise ValueError("Unexpected page, crop or embedding inventory")
    for i, (row, vector) in enumerate(zip(pages, index["pages"], strict=True), 1):
        key = f"p{i:04d}"
        pid = DOC + "_" + key
        image = f"pages/{key}.webp"
        sha = digest(image)
        request = read(f"merge/{key}/request.json")
        merged = read(f"merge/{key}/output.json")
        if (row["page_id"] != pid or request["page_id"] != pid or vector["page_id"] != pid
                or vector["image_sha256"] != sha or merged["image_sha256"] != sha):
            raise ValueError(pid)
        for reader in ("chandra", "miner", "paddle"):
            raw = read(f"readers/{reader}/{key}.json")
            if raw["page_id"] != pid or raw["image_sha256"] != sha or not raw["result"]:
                raise ValueError((reader, pid))
        figures = [f for f in crops if f["page_id"] == pid]
        for fig in figures:
            fig["file"] = "figures/" + fig["file"]
        yield dict(id=pid, image=image, image_sha256=sha, source_sha256=DOC, page=i,
                   printed_page=merged["printed_page"], text=row["content_md"],
                   section_path=row["section_path"], layout_json=row["layout"], figures=figures)


def assemble(work):
    rows = list(records())
    work.mkdir(parents=True, exist_ok=False)
    for folder, pattern in [("pages", "*.webp"), ("figures", "*.png")]:
        (work / folder).mkdir()
        for asset in (ROOT / folder).glob(pattern):
            shutil.copyfile(asset, work / folder / asset.name)
    with (work / "captions.jsonl").open("w", encoding="utf-8") as out:
        for row in rows:
            print(json.dumps(row, ensure_ascii=False), file=out)
    build(work)
    print("Verified 36 pages, 108 reader outputs, 9 crops and the page index. Built corpus.sqlite.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, help="Keep the corpus in a new directory")
    args = parser.parse_args()
    if args.out:
        assemble(args.out)
    else:
        with tempfile.TemporaryDirectory() as temp:
            assemble(Path(temp) / "corpus")
