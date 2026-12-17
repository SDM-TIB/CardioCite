"""Reproduce the comment-free selection table from the two private study files."""

import argparse
import csv
import hashlib
import io
import re
from pathlib import Path

import openpyxl
import pymupdf

HERE = Path(__file__).resolve().parent
PDF_HASH = "6be2eed04b9c7bfba4d8d4545381465260a91a3149ca549ac060d8f332fc9e15"
XLSX_HASH = "59ac29eb42abb7a1f676e4ebfe2e74bc88a31dff1753680d02d70963282d6113"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def key(text):
    return re.sub(r"[^a-z0-9]", "", text.lower())


def marks(page):
    # This flattened form stores the checked radio buttons as small filled
    # circles. Coordinates are in PDF points and specific to the hashed form.
    values = ["Unmarked", "Unmarked"]
    for drawing in page.get_drawings():
        box = drawing["rect"]
        if not 4 < box.width < 6:
            continue
        i = int(box.y0 > 450)
        require(values[i] == "Unmarked", "Multiple marks on one formulation")
        values[i] = {48: "Yes", 125: "No", 198: "Cannot assess"}[round(box.x0)]
    return values


def export(pdf, workbook):
    for path, digest in [(pdf, PDF_HASH), (workbook, XLSX_HASH)]:
        require(hashlib.sha256(path.read_bytes()).hexdigest() == digest, "Unexpected input edition")
    with (HERE.parent / "test.csv").open(encoding="utf-8-sig") as file:
        rows = [r for r in csv.DictReader(file) if r["source"] == "BRINK"]
    questions = {key(r["question"]): r for r in rows}
    require(len(questions) == len(rows) == 62, "Ambiguous question mapping")

    # Only the list of expert questions in the workbook determines selection.
    sheet = openpyxl.load_workbook(workbook)["Sheet2"]
    chosen = {key(row[0]) for row in sheet.iter_rows(min_row=2, values_only=True)}
    require(len(chosen) == 20 and chosen <= questions.keys(), "Unmatched selection")
    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(["review_page", "seed_id", "expert_question_id", "patient_question_id",
                     "expert_correctness", "patient_correctness", "physician_selection", "complexity"])
    seen = set()
    with pymupdf.open(pdf) as document:
        for page in document:
            texts = re.findall(r"View source\n(.+?)\nAnswer\n", page.get_text(), re.S)
            expert, patient = [questions[key(q)] for q in texts]
            require([expert["audience"], patient["audience"]] == ["expert", "patient"], "Order")
            seed = expert["seed_id"]
            require(seed == patient["seed_id"] and seed not in seen, "Pair mapping")
            seen.add(seed)
            values = marks(page)
            selected = key(expert["question"]) in chosen
            selection = "Selected" if selected else "Not selected"
            label = "Complex" if selected else "Non-complex"
            require(values == [expert["medical_correctness"], patient["medical_correctness"]],
                    f"Review mismatch on page {page.number + 1}")
            require(expert["physician_selection"] == selection and
                    expert["complexity"] == patient["complexity"] == label, "Selection mismatch")
            writer.writerow([page.number + 1, seed, expert["question_id"], patient["question_id"],
                             *values, selection, label])
    require(len(seen) == 31, "Incomplete review")
    return output.getvalue()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("workbook", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    result = export(args.pdf, args.workbook)
    if args.out:
        with args.out.open("x", encoding="utf-8", newline="") as out:
            out.write(result)
    else:
        require(result == (HERE / "selection.csv").read_text(encoding="utf-8"), "CSV mismatch")
        print("Verified 31 pairs, 62 review fields and 20 selected questions.")
