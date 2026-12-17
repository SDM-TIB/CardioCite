"""Generate the PDF catalog or compare locally acquired PDFs with the release."""

import argparse
from collections import defaultdict
import csv
import hashlib
from pathlib import Path
from urllib.parse import quote

HERE = Path(__file__).resolve().parent


def read(name):
    with (HERE.parent / "pipeline/pages" / name).open(encoding="utf-8-sig", newline="") as src:
        return list(csv.DictReader(src))


def inventories():
    sources = defaultdict(list)
    for row in read("sources.csv"):
        sources[row["source_sha256"]].append(row)
    docs = defaultdict(dict)
    for row in read("documents.csv"):
        key = (row["source_page_start"], row["source_page_end"])
        docs[row["source_sha256"]][key] = row
    if set(docs) != {row["source_sha256"] for row in read("mapping.csv")}:
        raise ValueError("Canonical source and page inventories disagree")
    return sources, docs


def catalog():
    sources, docs = inventories()
    segments = sum(map(len, sources.values()))
    combined = sum(len(parts) > 1 for parts in sources.values())
    works = [d for parts in docs.values() for d in parts.values()]
    links = [d for d in works if d["doi"]]
    linked_pdfs = len({d["source_sha256"] for d in links})
    yield "# Original PDF catalog"
    yield ""
    yield ("[Open the notebook](CardioCite.ipynb) · [Full file hashes and segments]"
           "(../pipeline/pages/sources.csv) · [Retained editions](../pipeline/pages/documents.csv)"
           " · [Page mapping](../pipeline/pages/mapping.csv)")
    yield ""
    yield (f"Each row identifies one of {len(sources)} original PDF files. "
           f"The catalog records {segments} titled segments because {combined} files contain "
           "multiple items. The titles describe the content. Original filenames are not required. "
           f"The study uses {len(docs)} canonical files to assemble {len(works)} retained documents. "
           f"The remaining {len(sources) - len(docs)} files are included for provenance only.")
    yield ""
    yield "## Obtain and verify files"
    yield ""
    yield (f"1. Use the title, publisher or issuing body and year where recorded. "
           f"{len(links)} retained documents across {linked_pdfs} files have recorded DOIs "
           f"({len({d['doi'] for d in links})} distinct identifiers). A DOI links to a publication. "
           "It does not identify a particular PDF encoding or grant permission to redistribute. "
           "For other items, locate an authorized copy through the issuing organization or library.")
    yield ("2. Save authorized PDFs under `pipeline/input/`. Filenames and subdirectories are arbitrary. "
           "For a file containing multiple items, the hash applies to the whole PDF. "
           "The page ranges below count from the first PDF page, independently of printed page labels. "
           "Some segments share a boundary page.")
    yield ("3. From the repository root, compare the complete SHA-256 digests locally with Python 3.12. "
           "These checks read files only. They make no network requests and require no model or Docker installation.")
    yield ""
    yield "```sh"
    yield "python notebooks/catalog.py --check examples/euae049"
    yield "python notebooks/catalog.py --check pipeline/input --require-study"
    yield "```"
    yield ""
    yield ("The first command demonstrates a single match with the bundled article. The second exits "
           "unsuccessfully if any required digest is absent. The display abbreviates each digest to "
           "12 characters. Compare full hashes in the linked CSVs. A file with a different digest can "
           "still be the same publication in a different edition, encoding or download copy.")
    yield ""
    yield ("Use [study mode](../pipeline/README.md) only with all canonical files. "
           "For a subset, alternate editions or your own collection, use `./pipeline/build_docker/build.sh custom` "
           "after checking the hardware, endpoint, permissions and costs. Custom mode treats each distinct "
           "PDF as one document. It does not apply the study segmentation. Keep inputs and build outputs private.")
    yield ""
    yield "Regenerate this catalog with `python notebooks/catalog.py`."
    if len({sha[:12] for sha in sources}) != len(sources):
        raise ValueError("Display prefixes collide")
    for canonical, title in [(True, "Canonical inputs"), (False, "Additional originals outside the build")]:
        yield ""
        yield f"## {title}"
        yield ""
        yield "| SHA-256 prefix | PDF pages and segment titles · retained edition details |"
        yield "|---|---|"
        for sha, parts in sorted(sources.items()):
            if (sha in docs) != canonical:
                continue
            titles = []
            for part in sorted(parts, key=lambda x: int(x["page_start"])):
                start, end = part["page_start"], part["page_end"]
                pages = f"{start}–{end}" if start != end else start
                title = part["title"].replace("|", "&#124;").replace("\n", " ")
                doc = docs.get(sha, {}).get((start, end))
                details = [f"**{pages}** {title}"]
                if doc:
                    details.extend(doc[k].replace("|", "&#124;") for k in ("issuer", "year") if doc[k])
                    if doc["doi"]:
                        details.append(f'[DOI](https://doi.org/{quote(doc["doi"], safe="/")})')
                else:
                    details.append("*outside the retained set*")
                titles.append(" · ".join(details))
            yield f'| `{sha[:12]}` | {"<br>".join(titles)} |'


def check(folder, require_study):
    sources, docs = inventories()
    seen = set()
    for path in sorted(folder.rglob("*")):
        if path.is_symlink() or not path.is_file() or path.suffix.lower() != ".pdf":
            continue
        with path.open("rb") as stream:
            sha = hashlib.file_digest(stream, "sha256").hexdigest()
        status = "canonical" if sha in docs else "additional" if sha in sources else "unmatched"
        suffix = " (duplicate)" if sha in seen else ""
        print(f"{sha[:12]}  {status:<10}  {path.relative_to(folder)}{suffix}")
        seen.add(sha)
    missing = sorted(docs.keys() - seen)
    print(f"{len(seen)} distinct PDFs. {len(docs)-len(missing)}/{len(docs)} study inputs present.")
    if not seen:
        raise SystemExit("No regular PDF files found.")
    if require_study and missing:
        for sha in missing:
            print("Missing", sha[:12], sources[sha][0]["title"])
        raise SystemExit(f"Missing {len(missing)} study inputs.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", type=Path, metavar="FOLDER", help="Compare local PDFs without writing files")
    parser.add_argument("--require-study", action="store_true", help="Fail if any canonical PDF is missing")
    args = parser.parse_args()
    if args.check is not None:
        if not args.check.is_dir():
            parser.error("Provide a directory containing authorized PDFs")
        check(args.check, args.require_study)
    elif args.require_study:
        parser.error("--require-study needs --check FOLDER")
    else:
        (HERE / "sources.md").write_text("\n".join(catalog()) + "\n", encoding="utf-8")
