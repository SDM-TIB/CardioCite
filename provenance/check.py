"""Verify document keys and PDF page bounds without reading or downloading PDFs."""
import csv
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]


def rows(name):
    with (ROOT / name).open(encoding="utf-8-sig", newline="") as stream:
        yield from csv.DictReader(stream)


def check():
    documents = {}
    for row in rows("provenance/documents.csv"):
        key = row["doc_id"]
        for digest in (key, row["source_sha256"]):
            if not re.fullmatch("[0-9a-f]{64}", digest):
                raise ValueError(f"Invalid digest {digest}")
        start, end = int(row["source_page_start"]), int(row["source_page_end"])
        if key in documents or start < 1 or end < start or end - start + 1 != int(row["page_count"]):
            raise ValueError(f"Duplicate document or inconsistent page range for {key}")
        documents[key] = row

    used = set()

    def verify(page):
        key, _, suffix = page.partition("_p")
        if key not in documents or not re.fullmatch("[0-9]{4}", suffix):
            raise ValueError(f"Unresolved reference {page}")
        if not 1 <= int(suffix) <= int(documents[key]["page_count"]):
            raise ValueError(f"Page outside document bounds {page}")
        used.add(key)

    for split in ("development", "test"):
        for row in rows(f"benchmark/{split}.csv"):
            if row["reference_pages"]:
                for page in row["reference_pages"].split(" | "):
                    verify(page)
    for model in ("astra", "qwen4"):
        with (ROOT / "traces" / f"{model}.jsonl").open(encoding="utf-8") as stream:
            for answer in map(json.loads, stream):
                for claim in answer["claims"]:
                    for page in claim["pages"]:
                        verify(page)
    if documents.keys() != used:
        raise ValueError(f"Unreferenced document records {documents.keys() - used}")
    print(f"Verified the page identifiers for {len(used)} cited documents.")


if __name__ == "__main__":
    check()
