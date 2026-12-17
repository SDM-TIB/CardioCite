"""Recount paired retrieval and the separate worksheet of physician ratings."""
from collections import Counter, defaultdict
from pathlib import Path
import csv
import sys
from statistics import mean
from math import isclose

import openpyxl

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from retrieval import replay


def development_recall():
    """Reconstruct the original selection score from query-level hit counts."""
    with (ROOT / "benchmark/development.csv").open(encoding="utf-8-sig") as src:
        expected = {(q["seed_id"], q["audience"]) for q in csv.DictReader(src)
                    if q["answerable"] == "True"}
    expected.add(("FIG-0074", "patient"))
    scores = {}
    with (ROOT / "retrieval/development_top10.csv").open() as src:
        for row in csv.DictReader(src):
            key = row["seed_id"], row["audience"]
            hits, total = int(row["found_at_10"]), int(row["reference_images"])
            if key in scores or total < 1 or not 0 <= hits <= min(total, 10):
                raise ValueError(f"Invalid development counts for {key}")
            scores[key] = hits / total
    if len(scores) != 82 or scores.keys() != expected or not isclose(mean(scores.values()), 76 / 82):
        raise ValueError("Check original development retrieval results")
    return mean(scores.values())


def main():
    _, questions = replay.inputs()
    by_id = {q["question_id"]: q for q in questions}
    pairs = defaultdict(dict)
    results = replay.evaluate(ROOT / "retrieval/rankings.tsv")
    print(f"Development R@10 (original n=82) {development_recall():.4f}")
    print(f"Test R@10 (n={len(results)}) {mean(row[5] for row in results):.4f}")
    for qid, _, ranks, _, _, recall, _ in results:
        q = by_id[qid]
        pairs[q["seed_id"]][q["audience"]] = recall == 1
        if q["seed_id"] == "BRINK-3017":
            print(q["audience"], "reference rank", ranks)
    coverage = Counter((p["expert"], p["patient"]) for p in pairs.values())
    if coverage != {(True, True): 42, (True, False): 3, (False, False): 1}:
        raise ValueError("Check paired retrieval counts")
    print("All references at 10 (expert, patient)", dict(coverage))
    with (ROOT / "benchmark/selection/selection.csv").open(encoding="utf-8-sig") as src:
        selected = {by_id[r["expert_question_id"]]["question"] for r in csv.DictReader(src)
                    if r["physician_selection"] == "Selected"}
    book = openpyxl.load_workbook(ROOT / "visualisation/expert_evaluation/ExpertEvaluation.xlsx",
                                  read_only=True, data_only=True)
    header, *rows = book.active.values
    book.close()

    def normalize(s):
        return " ".join(s.split())

    if len(rows) != 20 or {normalize(r[0]) for r in rows} != {normalize(q) for q in selected}:
        raise ValueError("Check the physician subset against the selection file")
    expected = {
        "CardioCite": (20, 0, 0),
        "Qwen4-35B-A3B": (6, 5, 9),
        "gpt-oss-20b": (6, 4, 10),
        "Kimi-K3.1-Pro": (12, 2, 6),
    }
    for col in (3, 5, 7, 9):
        counts = Counter(r[col].strip().lower() for r in rows)
        system = header[col - 1]
        if tuple(counts[k] for k in ("correct", "partially correct", "not correct")) != expected.pop(system):
            raise ValueError(f"Check physician ratings for {system}")
        print(system, dict(counts))


if __name__ == "__main__":
    main()
