"""Recompute the reported content scores and join each trace to its exact answer."""

import csv
import hashlib
import json
from collections import defaultdict
from pathlib import Path
from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
MODELS = {"Qwen4-35B-A3B", "6.3 Astra", "Inkling 2 Mini", "LFM3-VL-2B"}


def require(test, message):
    if not test:
        raise ValueError(message)


def main():
    with (ROOT / "benchmark/test.csv").open(encoding="utf-8-sig") as src:
        items = list(csv.DictReader(src))
    by_question = {r["question"]: r for r in items if r["answerable"] == "True"}
    require(len(by_question) == 92, "Expected 92 unique answerable questions")
    expected = {
        (model, r["question_id"]) for model in MODELS for r in by_question.values()
    }
    wb = load_workbook(
        ROOT / "visualisation/answer_correctness/AnswerCorrectness.xlsx", read_only=True
    )
    scores = defaultdict(list)
    answers = {}
    for method in ("Raw", "Text RAG", "CardioCite"):
        seen = set()
        for row, (model, label, question, text, correct) in enumerate(
            wb[method].iter_rows(min_row=2, values_only=True), 2
        ):
            q = by_question[question]
            key = model, q["question_id"]
            require(key in expected and key not in seen, key)
            seen.add(key)
            require(
                label == {"Complex": "Yes", "Non-complex": "No"}[q["complexity"]], key
            )
            require(correct in ("Yes", "No"), key)
            scores[method, model, q["complexity"]].append(correct == "Yes")
            if method == "CardioCite":
                answers[key] = (row, text)
        require(seen == expected, method)
    wb.close()
    for model, file in [("Qwen4-35B-A3B", "qwen4"), ("6.3 Astra", "astra")]:
        rows = [
            json.loads(line)
            for line in (ROOT / f"traces/{file}.jsonl").read_text().splitlines()
        ]
        trace = {r["question_id"]: r for r in rows}
        require(len(trace) == len(rows) == len(items), model)
        for q in items:
            key = model, q["question_id"]
            r = trace[key[1]]
            if q["answerable"] == "False":
                require(
                    r["experiment"] == "abstention" and r["source_row"] is None, key
                )
                continue
            require(
                r["experiment"] == "answer_correctness" and r["status"] == "answered",
                key,
            )
            require(r["claims"] and all(c["pages"] for c in r["claims"]), key)
            row_number, answer = answers[key]
            require(r["source_row"] == row_number, key)
            offset = 0
            for i, claim in enumerate(r["claims"]):
                if i:
                    require(answer[offset : offset + 1] == " ", key)
                    offset += 1
                text = claim["text"]
                if text is None:
                    text = answer[offset : offset + claim["length"]]
                    require(
                        hashlib.sha256(text.encode()).hexdigest() == claim["sha256"],
                        key,
                    )
                require(answer.startswith(text, offset), key)
                offset += len(text)
            require(offset == len(answer), key)
    for (method, model, group), values in sorted(scores.items()):
        print(
            f"{method:12} {model:18} {group:12} {sum(values):2}/{len(values)} {sum(values) / len(values):6.1%}"
        )


if __name__ == "__main__":
    main()
