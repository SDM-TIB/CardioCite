"""Serve a private collection to the harness over a local Unix socket."""

import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import signal
import sqlite3

import numpy as np

from retrieval import search


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def validate(vector, i):
    if (
        vector.ndim != 2
        or not len(vector)
        or vector.shape[1] != 128
        or vector.dtype != np.float16
        or not np.isfinite(vector).all()
    ):
        raise ValueError(f"Invalid vectors at row {i}")


def load_example(folder):
    """Use the released article vectors directly, without rebuilding a page index."""
    index = folder / "embeddings"
    mapping = json.loads((index / "mapping.json").read_bytes())
    settings = dict(search.CONFIG)
    if (
        mapping["hf_repo_id"] != settings["model_id"]
        or mapping["hf_revision"] != settings["revision"]
        or mapping["similarity_fn"] != "maxsim"
        or digest(index / "tokens.npy") != mapping["tokens_sha256"]
    ):
        raise ValueError("Example vectors and query encoder do not match")
    tokens = np.load(index / "tokens.npy", allow_pickle=False)
    doc = digest(folder / "euae049.pdf")
    positions, vectors = {}, []
    offset = 0
    for i, record in enumerate(mapping["pages"], 1):
        pid = f"{doc}_p{i:04d}"
        image = digest(folder / "pages" / f"p{i:04d}.webp")
        stop = record["stop"]
        if (
            record["page_id"] != pid
            or record["image_sha256"] != image
            or record["start"] != offset
            or not offset < stop <= len(tokens)
        ):
            raise ValueError(f"Example page mismatch at {i}")
        vector = tokens[offset:stop]
        validate(vector, i)
        if hashlib.sha256(vector.tobytes()).hexdigest() != record["sha256"]:
            raise ValueError(f"Changed vectors at page {i}")
        positions[pid] = image
        vectors.append(vector)
        offset = stop
    if len(positions) != 36 or offset != len(tokens):
        raise ValueError("Incomplete example index")
    return settings, vectors, positions


def load(work):
    """Check page identity against the actual corpus before loading a query encoder."""
    index = work / "index"
    revision, rows = json.loads((index / "manifest.json").read_text())
    settings = json.loads((index / "models.json").read_text())
    if not revision or revision != settings["revision"] or not settings["model_id"]:
        raise ValueError("Invalid encoder revision or model")
    uri = (work / "corpus.sqlite").resolve(strict=True).as_uri() + "?mode=ro"
    pages = {}
    with closing(sqlite3.connect(uri, uri=True)) as db:
        for pid, expected, image in db.execute(
            "SELECT page_id, image_sha256, image_path FROM pages ORDER BY page_id"
        ):
            path = (work / image).resolve(strict=True)
            if not path.is_relative_to(work.resolve()):
                raise ValueError("Image outside work directory")
            if digest(path) != expected:
                raise ValueError(f"Image changed for {pid}")
            pages[pid] = expected
    if not pages or rows != [list(item) for item in pages.items()]:
        raise ValueError("Index and corpus have different pages or image hashes")
    docs = []
    for i in range(len(pages)):
        vector = np.load(index / f"{i}.npy", allow_pickle=False)
        validate(vector, i)
        docs.append(vector)
    return settings, docs, pages


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--work", type=Path, help="Local folder with corpus.sqlite and index/")
    source.add_argument("--example", type=Path, help="Path to examples/euae049")
    parser.add_argument("--socket", type=Path, required=True)
    parser.add_argument("--device", help="Override the query encoder device, e.g. cpu or cuda:0")
    parser.add_argument("--socket-owner", type=int, help="Assign local socket access to this UID")
    args = parser.parse_args()
    if args.socket_owner is not None and not 0 <= args.socket_owner < 2**32 - 1:
        parser.error("Provide a nonnegative socket owner UID below 4294967295")
    if args.socket.exists() or args.socket.is_symlink():
        parser.error("Choose an unused socket path")
    os.umask(0o077)
    settings, docs, pages = load_example(args.example) if args.example else load(args.work)
    if args.device:
        settings["device"] = args.device
    # Hub configuration is read when search.encoder first imports the model libraries.
    os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
    if args.work:
        os.environ.setdefault("HF_HUB_OFFLINE", "1")
    # Let the server remove its socket on an ordinary container stop.
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        search.serve(args.socket, search.encoder(**settings), docs, pages,
                     socket_owner=args.socket_owner)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
