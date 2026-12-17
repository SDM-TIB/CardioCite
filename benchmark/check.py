"""Offline release checks. Run from the repository root with openpyxl installed."""
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import re
import subprocess

from openpyxl import load_workbook


def rows(name):
    with Path("benchmark", name + ".csv").open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def require(ok, message):
    if not ok:
        raise ValueError(message)


def check_benchmark():
    test, dev = rows("test"), rows("development")
    ids = {q["question_id"] for q in test}
    require(len(test) == len(ids) == 112, "Test roster")
    require(len(dev) == len({q["question_id"] for q in dev}) == 101, "Development roster")
    for key in ("question_id", "seed_id", "family_id"):
        require({q[key] for q in dev}.isdisjoint(q[key] for q in test), key)
    require(all(q["gold_answer"] and q["question"] for q in test + dev), "Missing reference")
    require(Counter(q["complexity"] for q in test) == {"Complex": 81, "Non-complex": 31}, "Complexity")
    require(Counter(q["medical_correctness"] for q in test) == {
        "Yes": 54, "No": 3, "Unmarked": 2, "Cannot assess": 3, "Not reviewed": 50
    }, "Physician assessments")
    experts = {q["seed_id"]: q for q in test if q["audience"] == "expert"}
    require(len(experts) == 56 and Counter(q["seed_id"] for q in test) == {s: 2 for s in experts}, "Pairs")
    for q in test:
        if q["source"] == "BRINK":
            complex_case = experts[q["seed_id"]]["physician_selection"] == "Selected"
            require(q["medical_correctness"] != "Not reviewed", "Missing review field")
        else:
            require(q["complex_votes"] in {"0", "1", "2", "3"}, "Votes")
            complex_case = int(q["complex_votes"]) >= 2
        require((q["complexity"] == "Complex") == complex_case, q["question_id"])
    book = load_workbook("benchmark/CardioCite.xlsx", read_only=True)
    for name, data in [("Test", test), ("Development", dev),
                       ("Physician review", [q for q in test if q["source"] == "BRINK"])]:
        sheet = iter(book[name].values)
        fields = next(sheet)
        for q, values in zip(data, sheet, strict=True):
            require([q[k] for k in fields] == [str(v) if v is not None else "" for v in values], name)
    book.close()
    for model in ("astra", "qwen4"):
        answers = [json.loads(line) for line in Path("traces", model + ".jsonl").read_text().splitlines()]
        require(len(answers) == len(ids) and {a["question_id"] for a in answers} == ids, model)
        for a in answers:
            require(set(a) == {"question_id", "model_id", "status", "claims", "experiment", "source_row"}, model)
            require(all(c["text"] or c.get("sha256") for c in a["claims"]), model)
    print("Verified benchmark, workbook, reviews and both answer sets.")


def check_files():
    subprocess.run(["git", "diff", "--quiet"], check=True)
    files = set(subprocess.check_output(["git", "ls-files", "-z"]).decode().strip("\0").split("\0"))
    require({p for p in files if p.endswith(".jsonl")} == {"traces/astra.jsonl", "traces/inkling.jsonl", "traces/lfm3.jsonl", "traces/qwen4.jsonl"}, "Answer files")
    require(not any(("docker" in Path(p).parts or Path(p).name.startswith("Dockerfile")) and not (p.startswith("pipeline/build_docker/") or p in {"app/Dockerfile", "app/Dockerfile.dockerignore"}) for p in files), "Unexpected Docker build file")
    require(not any(p.startswith(("pipeline/input/", "pipeline/work/")) and p != "pipeline/input/.gitignore" for p in files), "Private pipeline inputs or outputs")
    pattern = re.compile(rb"sk-(?:or-|proj-)?[\w-]{28,}|gh[pousr]_\w{20,}|AKIA[A-Z0-9]{16}|-{5}BEGIN [A-Z ]*PRIVATE KEY|\bas-[A-Za-z0-9]{22,}\b|AIza[\w-]{35}")
    example = Path("examples/euae049")
    inventory = {str(example / rel): digest for digest, rel in (
        line.split("  ", 1) for line in (example / "SHA256SUMS").read_text().splitlines())}
    require(inventory.keys() <= files, "Missing example assets")
    for name in files:
        p = Path(name)
        require(not p.is_symlink() and not p.name.startswith(".env") and ".local" not in p.parts, name)
        if p.is_relative_to(example) and p.suffix in {".pdf", ".webp", ".png", ".npy"}:
            require(hashlib.sha256(p.read_bytes()).hexdigest() == inventory.get(name), name)
            continue
        require(p.suffix.lower() not in {".pdf", ".webp", ".key", ".sqlite", ".pem"}, name)
        pinned = {
            "assets/banner.png": "9c18f083ca8e703dded70260f691d705d2877302e95f37f94cba258d6b37cc1a",
            "assets/CardioCite-Luna.mp4": "9abc3b8ac38b2ee0bba9728e20e144c3406f64d1997910486238d7043f0e5245",
        }
        if name in pinned:
            require(hashlib.sha256(p.read_bytes()).hexdigest() == pinned[name], name)
            continue
        if name not in {"visualisation/answer_correctness/AnswerCorrectness.xlsx", "visualisation/expert_evaluation/ExpertEvaluation.xlsx", "benchmark/CardioCite.xlsx"}:
            content = p.read_bytes()
            content.decode("utf-8-sig")
            require(not pattern.search(content), name)
    print(f"Checked {len(files)} tracked files.")


if __name__ == "__main__":
    check_benchmark()
    check_files()
