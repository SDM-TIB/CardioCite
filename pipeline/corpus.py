"""Build the local harness database from captioned pages using only Python's standard library."""

import argparse
from contextlib import closing
import csv
import hashlib
import json
from pathlib import Path
import sqlite3
import tempfile

SCHEMA = """
PRAGMA foreign_keys=ON;
CREATE TABLE families(family_id TEXT PRIMARY KEY, label TEXT);
CREATE TABLE documents(doc_id TEXT PRIMARY KEY, family_id TEXT REFERENCES families,
    title TEXT, issuer TEXT, year INTEGER, lang TEXT, type TEXT, doi TEXT);
CREATE TABLE pages(page_id TEXT PRIMARY KEY, doc_id TEXT REFERENCES documents,
    page_num INTEGER, printed_page TEXT, image_sha256 TEXT, image_path TEXT,
    source_sha256 TEXT, source_page_num INTEGER, UNIQUE(doc_id,page_num));
CREATE TABLE page_ocr(page_id TEXT PRIMARY KEY REFERENCES pages,
    content_md TEXT, section_path TEXT, layout_json TEXT, figures TEXT);
"""


def asset(folder, relative, digest):
    path = (folder / relative).resolve(strict=True)
    name = path.relative_to(folder)
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
            raise ValueError(f"Changed asset: {name}")
    return name.as_posix()


def build(work):
    work = work.resolve()
    target = work / "corpus.sqlite"
    if target.exists():
        raise FileExistsError(target)
    with Path(__file__).with_name("pages").joinpath("documents.csv").open(encoding="utf-8") as file:
        metadata = {r["doc_id"]: r for r in csv.DictReader(file)}

    seen = set()
    with tempfile.TemporaryDirectory(dir=work) as temp:
        path = Path(temp) / target.name
        with closing(sqlite3.connect(path)) as db, db:
            db.executescript(SCHEMA)
            with (work / "captions.jsonl").open(encoding="utf-8") as stream:
                for line in stream:
                    row = json.loads(line)
                    pid = row["id"]
                    # Document numbering restarts after splitting a combined PDF.
                    doc, number = pid.rsplit("_p", 1)
                    if doc not in seen:
                        meta = metadata.get(doc, {})
                        family = meta.get("family_id") or doc
                        db.execute("INSERT OR IGNORE INTO families VALUES (?,?)", (family, family))
                        # The harness searches guideline records. Custom input is assumed to be guidelines.
                        db.execute("INSERT INTO documents VALUES (?,?,?,?,?,?,?,?)", (
                            doc, family, meta.get("title"), meta.get("issuer"), meta.get("year") or None,
                            meta.get("lang"), meta.get("type", "guideline"), meta.get("doi")))
                        seen.add(doc)
                    image = asset(work, row["image"], row["image_sha256"])
                    db.execute("INSERT INTO pages VALUES (?,?,?,?,?,?,?,?)", (
                        pid, doc, int(number), row["printed_page"], row["image_sha256"], image,
                        row["source_sha256"], row["page"]))
                    for fig in row["figures"]:
                        crop = Path(fig["file"]).relative_to("figures")
                        fig["file"] = asset(work / "figures", crop, fig["sha256"])
                    db.execute("INSERT INTO page_ocr VALUES (?,?,?,?,?)", (
                        pid, row["text"], json.dumps(row["section_path"]),
                        json.dumps(row["layout_json"]), json.dumps(row["figures"])))
            if not seen:
                raise ValueError("No pages")
        path.replace(target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    build(parser.parse_args().work)
