"""Align a verified passage to a page image, without storing a private OCR index."""
import re
import subprocess
from functools import lru_cache

from PIL import Image


def words(text):
    return re.findall(r"\w+|[<>≤≥±%]", text.casefold())


@lru_cache(maxsize=32)
def read_page(path, digest):
    # The digest makes a new corpus edition invalidate the cached coordinates.
    with Image.open(path) as image:
        width, height = image.size
    result = subprocess.run(["tesseract", str(path), "stdout", "-l", "eng", "tsv"],
                            capture_output=True, timeout=9, check=True)
    tokens = []
    for line in result.stdout.decode().splitlines()[1:]:
        cols = line.split("\t", 11)
        if len(cols) != 12 or cols[0] != "5":
            continue
        x, y, w, h = map(int, cols[6:10])
        for token in words(cols[11]):
            tokens.append((token, tuple(cols[2:5]), x/width, y/height, (x+w)/width, (y+h)/height))
    return tokens


def marks(page, quote):
    target = words(quote)
    if not 5 <= len(target) <= 90:
        return []
    try:
        tokens = read_page(page.image_path, page.image_sha256)
    except (OSError, ValueError, subprocess.SubprocessError):
        return []
    text = [t[0] for t in tokens]
    hits = [i for i, t in enumerate(text) if t == target[0] and text[i:i+len(target)] == target]
    if len(hits) != 1:
        return []
    match = tokens[hits[0]:hits[0]+len(target)]
    if len({t[1][:-1] for t in match}) != 1:
        return []
    lines = {}
    for _, line, x, y, right, bottom in match:
        box = lines.setdefault(line, [x, y, right, bottom])
        box[:] = min(box[0], x), min(box[1], y), max(box[2], right), max(box[3], bottom)
    return [[x, y, right-x, bottom-y] for x, y, right, bottom in lines.values()]


def focus_spec(page, quote):
    with Image.open(page.image_path) as image:
        width, height = image.size
    regions = []
    for block in page.layout:
        kind = block.get("type")
        if kind not in {"figure", "table"} or len(block.get("box") or []) != 4:
            continue
        x, y, right, bottom = block["box"]
        if 0 <= x < right <= width and 0 <= y < bottom <= height:
            number = 1 + sum(r["kind"] == kind for r in regions)
            regions.append(dict(kind=kind, label=f"{kind.title()} on page ({number})",
                                box=[x/width, y/height, (right-x)/width, (bottom-y)/height], columns=[]))
    return dict(marks=marks(page, quote), regions=regions, selected=None, column=None)
