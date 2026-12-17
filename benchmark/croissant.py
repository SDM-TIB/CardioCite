"""Write or check the Croissant metadata for the benchmark CSVs.

python3 benchmark/croissant.py          # write benchmark/croissant.json
python3 benchmark/croissant.py --check  # fail if the file is out of date
"""

import csv
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "croissant.json"
REPO = "https://github.com/SDM-TIB/CardioCite"

FIELDS = {
    "number": ("sc:Integer", "Test-only display number. Use question_id for joins."),
    "question_id": ("sc:Text", "Stable question identifier."),
    "seed_id": ("sc:Text", "Pairs the expert and patient formulations of one task."),
    "family_id": ("sc:Text", "Groups related publications. No family occurs in both splits."),
    "source": ("sc:Text", "Construction method."),
    "hops": ("sc:Integer", "Recorded hop count (0, 1 or 2)."),
    "audience": ("sc:Text", "Intended audience: expert or patient."),
    "question": ("sc:Text", "English question."),
    "gold_answer": ("sc:Text", "Formulation-specific reference answer. Evidence gaps use [insufficient evidence]."),
    "answerable": ("sc:Text", "True or False. False marks an evidence gap."),
    "reference_pages": ("sc:Text", "Page IDs separated by ' | ', blank for evidence gaps."),
    "complexity": ("sc:Text", "Test-only complexity proxy: Complex or Non-complex."),
    "label_source": ("sc:Text", "How the complexity label was assigned."),
    "medical_correctness": ("sc:Text", "Test-only physician review mark per formulation."),
    "physician_selection": ("sc:Text", "Selection status for BRINK expert questions."),
    "complex_votes": ("sc:Text", "Positive model votes (0-3), blank for BRINK."),
}

SPLITS = {
    "development": "101 development formulations for tuning.",
    "test": "112 test formulations: 92 answerable questions and 20 evidence gaps.",
}


def columns(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return next(csv.reader(f))


def build():
    distribution, record_sets = [], []
    for split, description in SPLITS.items():
        path = ROOT / f"{split}.csv"
        distribution.append({
            "@type": "cr:FileObject",
            "@id": f"{split}.csv",
            "name": f"{split}.csv",
            "description": description,
            "contentUrl": f"{REPO}/raw/main/benchmark/{split}.csv",
            "encodingFormat": "text/csv",
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        })
        record_sets.append({
            "@type": "cr:RecordSet",
            "@id": split,
            "name": split,
            "description": description,
            "field": [{
                "@type": "cr:Field",
                "@id": f"{split}/{name}",
                "name": name,
                "description": FIELDS[name][1],
                "dataType": FIELDS[name][0],
                "source": {"fileObject": {"@id": f"{split}.csv"}, "extract": {"column": name}},
            } for name in columns(path)],
        })
    return {
        "@context": {
            "@language": "en",
            "@vocab": "https://schema.org/",
            "citeAs": "cr:citeAs",
            "column": "cr:column",
            "conformsTo": "dct:conformsTo",
            "cr": "http://mlcommons.org/croissant/",
            "data": {"@id": "cr:data", "@type": "@json"},
            "dataType": {"@id": "cr:dataType", "@type": "@vocab"},
            "dct": "http://purl.org/dc/terms/",
            "equivalentProperty": "cr:equivalentProperty",
            "examples": {"@id": "cr:examples", "@type": "@json"},
            "extract": "cr:extract",
            "field": "cr:field",
            "fileObject": "cr:fileObject",
            "fileProperty": "cr:fileProperty",
            "fileSet": "cr:fileSet",
            "format": "cr:format",
            "includes": "cr:includes",
            "isLiveDataset": "cr:isLiveDataset",
            "jsonPath": "cr:jsonPath",
            "key": "cr:key",
            "md5": "cr:md5",
            "parentField": "cr:parentField",
            "path": "cr:path",
            "rai": "http://mlcommons.org/croissant/RAI/",
            "recordSet": "cr:recordSet",
            "references": "cr:references",
            "regex": "cr:regex",
            "repeated": "cr:repeated",
            "replace": "cr:replace",
            "samplingRate": "cr:samplingRate",
            "sc": "https://schema.org/",
            "separator": "cr:separator",
            "source": "cr:source",
            "subField": "cr:subField",
            "transform": "cr:transform",
        },
        "@type": "sc:Dataset",
        "conformsTo": "http://mlcommons.org/croissant/1.0",
        "name": "CardioCite",
        "description": (
            "Paired clinician and patient formulations of cardiology questions with "
            "gold answers and reference pages for evaluating evidence retrieval, "
            "citation and answering."
        ),
        "url": REPO,
        "license": "https://creativecommons.org/licenses/by/4.0/",
        "version": "1.0.0",
        "datePublished": "2026-12-17",
        "inLanguage": "en",
        "keywords": ["cardiology", "information retrieval", "question answering", "evidence attribution"],
        "creator": [{"@type": "sc:Person", "name": name} for name in (
            "Disha Purohit", "Yashrajsinh Chudasama", "Steffan Wolter", "Mahsa Forghani",
            "Diya Sudheer", "Batoul Khalil", "Omran Kassier", "Maria-Esther Vidal",
        )],
        "citeAs": f"CardioCite, version 1.0.0. {REPO}",
        "distribution": distribution,
        "recordSet": record_sets,
    }


text = json.dumps(build(), indent=2, ensure_ascii=False) + "\n"
if "--check" in sys.argv:
    if not OUT.exists() or OUT.read_text(encoding="utf-8") != text:
        sys.exit("benchmark/croissant.json is out of date: run python3 benchmark/croissant.py")
    print("Croissant metadata up to date")
else:
    OUT.write_text(text, encoding="utf-8")
