"""Recompute the development retrieval means from the per-question ranks.

Run from the repository root with Python 3.12 and no additional packages:

    python3 retrieval/development/replay.py
"""

from __future__ import annotations

import csv
from collections import defaultdict
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = ROOT / "retrieval/development"
SAMPLE = {"text": 78, "figure": 16, "all": 82}
SINGLE_CHANNELS = 19
EXCLUDED = ("FIG-0074", "patient")  # wording absent from benchmark/development.csv


def read(path: Path, delimiter: str = "\t") -> list[dict]:
    with path.open(newline="", encoding="utf-8-sig") as handle:
        return list(csv.DictReader(handle, delimiter=delimiter))


def ranks(row: dict) -> list[int | None]:
    values = [None if token == "-" else int(token) for token in row["reference_ranks"].split()]
    found = [value for value in values if value is not None]
    assert len(values) == int(row["reference_images"]) > 0, row
    assert len(set(found)) == len(found), row
    assert all(1 <= value <= int(row["images_ranked"]) for value in found), row
    return values


def mean(values: list[Fraction]) -> str:
    """Exact mean, written with the 12 significant digits of the recorded tables."""
    return f"{float(sum(values, Fraction(0)) / len(values)):.12g}"


def main() -> None:
    methods = {row["method"]: row for row in read(HERE / "methods.tsv")}
    summary = read(HERE / "summary.tsv")
    rows = read(HERE / "per_question.tsv")
    development = {row["question_id"]: row for row in read(ROOT / "benchmark/development.csv", ",")}
    assert not any((row["seed_id"], row["audience"]) == EXCLUDED for row in development.values())

    groups: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for row in rows:
        key = (row["seed_id"], row["audience"])
        if row["question_id"]:
            source = development[row["question_id"]]
            assert source["answerable"] == "True", row["question_id"]
            assert key == (source["seed_id"], source["audience"]), row["question_id"]
            assert row["family_id"] == source["family_id"], row["question_id"]
        else:
            assert key == EXCLUDED, row
        groups[row["targets"], row["method"]].append(row)

    assert {(row["targets"], row["method"]) for row in summary} == set(groups), "summary and rows differ"
    formulations: dict[str, set] = {}
    for recorded in summary:
        targets, method = recorded["targets"], recorded["method"]
        meta = methods[method]
        for column in ("model_type", "scoring", "search_unit"):
            assert recorded[column] == meta[column], (method, column)
        group = groups[targets, method]
        questions = {(row["question_id"], row["seed_id"], row["audience"]) for row in group}
        assert len(questions) == len(group) == SAMPLE[targets], (targets, method)
        assert formulations.setdefault(targets, questions) == questions, (targets, method)

        recall = {k: [] for k in (1, 3, 10)}
        reciprocal = []
        for row in group:
            values = ranks(row)
            found = [value for value in values if value is not None]
            for k in recall:
                recall[k].append(Fraction(sum(value <= k for value in found), len(values)))
            reciprocal.append(Fraction(1, min(found)) if found else Fraction(0))
        computed = {
            "n": str(len(group)),
            "families": str(len({row["family_id"] for row in group})),
            "recall_1": mean(recall[1]),
            "recall_3": mean(recall[3]),
            "recall_10": mean(recall[10]),
            "mrr": mean(reciprocal),
        }
        changed = [column for column, value in computed.items() if recorded[column] != value]
        assert not changed, f"{targets}/{method}: {changed} differ from summary.tsv"

    single = [row for row in summary if row["targets"] == "all" and row["scoring"] != "rrf"]
    assert len(single) == SINGLE_CHANNELS
    best = max(single, key=lambda row: Fraction(row["recall_10"]))
    assert best["method"] == "late_image"
    assert sum(Fraction(row["recall_10"]) == Fraction(best["recall_10"]) for row in single) == 1

    # The page-image counts in development_top10.csv come from the same ranking.
    top10 = {(row["seed_id"], row["audience"]): row for row in read(ROOT / "retrieval/development_top10.csv", ",")}
    selected = groups["all", "late_image"]
    assert len(top10) == len(selected)
    for row in selected:
        counts = top10[row["seed_id"], row["audience"]]
        found = sum(value is not None and value <= 10 for value in ranks(row))
        assert counts["reference_images"] == row["reference_images"], row
        assert int(counts["found_at_10"]) == found, row

    print(f"{len(summary)} development means match {len(rows)} per-question rows")
    print(f"late_image Recall@10 on {SAMPLE['all']} formulations: {best['recall_10']}")


if __name__ == "__main__":
    main()
