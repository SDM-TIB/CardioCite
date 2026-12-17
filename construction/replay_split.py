"""Reproduce the original family assignment using only pre-allocation counts."""
import csv
from pathlib import Path
from step1.s6_question_set.stage6_split.split import allocate_vectors

HERE = Path(__file__).resolve().parent


def main():
    with (HERE / "family_counts.csv").open() as f:
        rows = csv.reader(f)
        next(rows)
        vectors = {family: (*map(int, counts), 1) for family, *counts in rows}
    assignment = allocate_vectors(vectors)
    for name, split in [("development", "dev"), ("test", "test")]:
        with (HERE.parent / "benchmark" / (name + ".csv")).open(encoding="utf-8-sig") as f:
            questions = list(csv.DictReader(f))
        for row in questions:
            if assignment[row["family_id"]] != split:
                raise ValueError(f"Unexpected split for {row['question_id']}")
        print(f"{name}: reproduced family assignment for {len(questions)} questions")


if __name__ == "__main__":
    main()
