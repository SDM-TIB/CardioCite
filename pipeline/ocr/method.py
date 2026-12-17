"""Original packet coordinates, response parsing and session limits."""

import json
import re

import pymupdf as fitz


def extract_words(page):
    """Keep the input stream order. Display coordinates use the actual PDF page rotation."""
    rect = page.rect
    rotation = page.rotation_matrix
    size = [rect.width, rect.height] * 2
    records = []
    for w in page.get_text("words", sort=False):
        box = fitz.Rect(*w[:4]) * rotation
        norm = [round(x * 1000 / u, 2) for x, u in zip(tuple(box), size, strict=True)]
        records.append([*norm, w[4], *w[5:]])
    return records


def obj(s):
    s = s.strip()
    if s.startswith("```"):
        s = re.sub(r"\A```(?:json)?\s*|\s*```\Z", "", s, flags=re.IGNORECASE)
    result = json.loads(s)
    if not isinstance(result, dict):
        raise TypeError("expected one object")
    return result


FIELDS = {
    "base",
    "order",
    "changes",
    "section_path",
    "printed_page",
    "figures",
    "blank",
    "uncertainties",
}
MAX_TOOL_CALLS = 7
MAX_REPAIRS = 2
MAX_TURNS = 10
TOOL_FILES = {
    "page.pdf",
    "page.webp",
    "words.json",
    "blocks.json",
    "chandra.json",
    "miner.json",
    "paddle.json",
}


def packed(data):
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"))
