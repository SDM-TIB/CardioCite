"""Reconstruct the original requests and replay majority voting without inference."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONFIG = json.loads((HERE / "models.json").read_text())
PROMPT = (HERE / "prompt.txt").read_text()
MODELS = CONFIG["models"]


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def examples(rows):
    order = (HERE / "example_order.txt").read_text().splitlines()
    expert = {r["seed_id"]: r for r in rows if r["source"] == "BRINK" and r["audience"] == "expert"}
    require(len(order) == len(expert) == 31 and set(order) == expert.keys(), "Example roster")
    return [{"question": expert[key]["question"],
             "label": "complex" if expert[key]["physician_selection"] == "Selected" else "simple"}
            for key in order]


def request(row, model, shots):
    require(row["source"] != "BRINK", "BRINK is reserved for examples and pair transfer")
    payload = {"examples": shots, "target": row["question"]}
    body = {
        "model": model,
        "messages": [
            {"role": "system", "content": PROMPT},
            {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
        ],
        "max_tokens": CONFIG["max_tokens"],
        "response_format": {"type": "json_object"},
        "provider": {"require_parameters": True},
    }
    if model in CONFIG["temperature_unsupported"]:
        body["max_tokens"] = CONFIG["haiku_tokens"]
    else:
        body["temperature"] = CONFIG["temperature"]
    return body


def digest(body):
    return hashlib.sha256(json.dumps(body, ensure_ascii=False, sort_keys=True,
                                     separators=(",", ":")).encode()).hexdigest()


def replay(export=None):
    rows = read(HERE.parents[1] / "benchmark/test.csv")
    shots = examples(rows)
    votes = read(HERE / "votes.csv")
    saved = {(r["question_id"], r["model"]): r for r in votes}
    require(len(saved) == len(votes) == 150, "Vote roster")
    selected = {r["seed_id"] for r in rows if r["audience"] == "expert"
                and r["physician_selection"] == "Selected"}
    result = {}
    requests = []
    for row in rows:
        key = row["question_id"]
        if row["source"] == "BRINK":
            complex_case = row["seed_id"] in selected
        else:
            count = 0
            for model in MODELS:
                vote = saved[key, model]
                body = request(row, model, shots)
                require(vote["label"] in ("simple", "complex"), key)
                require(digest(body) == vote["request_sha256"], key)
                requests.append(body)
                count += vote["label"] == "complex"
            require(str(count) == row["complex_votes"], key)
            complex_case = count >= 2
        require(key not in result, "Duplicate question")
        result[key] = "Complex" if complex_case else "Non-complex"
        require(result[key] == row["complexity"], key)
    require(len(result) == 112 and len(requests) == 150, "Incomplete replay")
    if export:
        export.mkdir(exist_ok=False, parents=True)
        for i, body in enumerate(requests):
            (export / f"{i:03}.json").write_text(json.dumps(body, ensure_ascii=False), encoding="utf-8")
    print("Replayed 150 recorded votes and reproduced all 112 published labels.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--requests", type=Path, help="Write request bodies to a new directory")
    replay(parser.parse_args().requests)
