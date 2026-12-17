"""Run one text query against a local index built by pipeline.embeddings."""

import argparse
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from retrieval import search


def query(index, text):
    settings = json.loads((index / "models.json").read_bytes())
    revision, rows = json.loads((index / "manifest.json").read_bytes())
    if not rows or len(dict(rows)) != len(rows) or revision != settings["revision"]:
        raise ValueError("Check index manifest and encoder revision")
    model = search.encoder(**settings)
    vector, = search.encode(model, [text], queries=True)
    scores = []
    for start in range(0, len(rows), 24):
        docs = [
            np.load(index / f"{i}.npy", allow_pickle=False)
            for i in range(start, min(start + 24, len(rows)))
        ]
        scores.extend(search.maxsim([vector], docs)[0])
    order = search.rank(np.asarray(scores), dict(rows))
    return [{"page_id": rows[i][0], "score": float(scores[i])} for i in order[:10]]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("index", type=Path)
    parser.add_argument("question")
    args = parser.parse_args()
    print(json.dumps(query(args.index, args.question), indent=2))
