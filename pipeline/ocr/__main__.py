"""Generate three independent transcriptions, then merge with the positioned PDF words."""

import argparse
import hashlib
import json
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

import pymupdf as fitz
from PIL import Image

from .blocks import blocks, compact, pixels, reconcile
from .client import ChatClient
from .method import (
    FIELDS,
    MAX_REPAIRS,
    MAX_TOOL_CALLS,
    MAX_TURNS,
    extract_words,
    obj,
    packed,
)
from .readers import HERE, MODELS_FILE, READERS, run_reader


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def detail(request, page, folder, turn, sandbox):
    """Render a bounded crop without running shell code. Bash requires explicit opt-in."""
    target = folder / f"detail-{turn}.png"
    if request["tool"] == "crop":
        pixels(request["box"], (3000, 3000))
        w, h = page.rect.width, page.rect.height
        clip = fitz.Rect(
            *(v * scale / 1000 for v, scale in zip(request["box"], (w, h, w, h)))
        )
        z = min(12, 2080 / max(clip.width, clip.height))
        page.get_pixmap(
            matrix=fitz.Matrix(z, z), clip=clip, colorspace=fitz.csRGB, alpha=False
        ).save(target)
        return "Tool exit 0. Output:\n", target
    if sandbox is None:
        return "Bash disabled. Request a crop or return your program.", None
    from .sandbox import Sandbox

    with tempfile.TemporaryDirectory() as tmp:
        ws = Path(tmp) / "workspace"
        shutil.copytree(sandbox, ws)
        box = Sandbox(ws, Path(sys.prefix), max_file_bytes=1 << 25)
        result = box.run(request["command"], 25, 12000)
        note = f"Tool exit {result.exit_code}. Output:\n" + result.output
        file = box.resolve_inside("view.png")
        if (
            file
            and file.is_file()
            and not file.is_symlink()
            and file.stat().st_size <= 24000000
        ):
            with Image.open(file) as im:
                if im.width * im.height >= 18000000:
                    raise ValueError("large display")
                pic = im.convert("RGB")
                pic.thumbnail((2160, 2160))
                pic.save(target)
                return note, target
        return note, None


def session(client, model, image, page, choices, size, native, folder, sandbox):
    """Keep the original prompt, edit program, turn limits and format repair protocol."""
    prompt = (
        (HERE / "prompt.txt").read_text()
        + "\n\n"
        + (HERE / "schema_example.txt").read_text()
    )
    prompt += "\n\n[PAGE DATA]\nImage 1 = page.webp."
    if sandbox:
        prompt += " The original page.pdf is available in your tool workspace."
    else:
        prompt += " Only the PDF crop tool is enabled. Bash and direct file access are unavailable."
    prompt += "\nPDF words with positions (full precision and line/block indices in words.json):\n"
    prompt += packed([[*(round(a) for a in w[:4]), w[4]] for w in native])
    prompt += "\nOCR alternatives:\n" + packed(compact(choices))
    prompt += "\n[END PAGE DATA]\nReturn the eight-field program or request a tool."
    images = [image]
    calls = repairs = 0
    for i in range(MAX_TURNS):
        final_only = calls >= MAX_TOOL_CALLS or repairs >= 1
        q = prompt + (
            "\nReturn the complete final JSON program now." if final_only else ""
        )
        start = time.monotonic()
        raw, usage = client.send(q, images, max_tokens=model.get("max_tokens"))
        receipt = {
            "model": model,
            "prompt": q,
            "images": [sha(p) for p in images],
            "response": raw,
            "usage": usage,
            "seconds": time.monotonic() - start,
        }
        (folder / f"turn-{i}.json").write_text(packed(receipt))
        try:
            d = obj(raw)
            if d.get("tool") in ("crop", "bash") and not final_only:
                calls += 1
                try:
                    note, fp = detail(d, page, folder, i, sandbox)
                except (ValueError, TypeError, KeyError, OSError) as exc:
                    note, fp = "Tool failed: " + type(exc).__name__, None
                if fp:
                    images.append(fp)
                    note += f"\nImage {len(images)} is the requested detail."
                prompt += (
                    "\n[YOUR TOOL REQUEST]\n"
                    + raw
                    + "\n[TOOL DATA]\n"
                    + note
                    + "\n[END TOOL DATA]\n"
                )
                continue
            if (
                set(d) != FIELDS
                or not isinstance(d["blank"], bool)
                or not isinstance(d["order"], list)
            ):
                raise ValueError("program fields")
            output = reconcile(d, choices, size)
            output.update(
                uncertainties=d["uncertainties"], tool_calls=calls, repairs=repairs
            )
            return output
        except (ValueError, TypeError, KeyError, AttributeError) as e:
            if repairs >= MAX_REPAIRS:
                raise
            repairs += 1
            prompt += (
                "\n[YOUR RESPONSE]\n"
                + raw
                + "\n[FORMAT ERROR] "
                + str(e)[:160]
                + "\nCorrect the JSON program. Keep control of every transcription decision. Return the complete program."
            )
    raise ValueError("incomplete turn")


def merge(work, key, image, row, config, client, allow_bash):
    with Image.open(image) as im:
        size = im.size
    readings = {}
    for reader in READERS:
        rec = json.loads((work / "ocr" / reader / (key + ".json")).read_bytes())
        if (
            rec["image_sha256"] != key
            or rec["model"] != reader
            or tuple(rec["size"]) != size
            or rec["revision"] != config["ocr_readers"][reader]["revision"]
        ):
            raise ValueError("OCR record identity mismatch")
        readings[reader] = rec
    choices, warnings = blocks(readings, size)
    with fitz.open(work / row["pdf"]) as doc:
        if not 1 <= row["page"] <= len(doc):
            raise ValueError("invalid PDF page")
        page = doc[row["page"] - 1]
        native = extract_words(page)
        # Bind the cache to all evidence and merge settings. Identical images can differ in PDF text.
        fingerprint = hashlib.sha256(
            packed(
                [
                    key,
                    row.get("source_sha256"),
                    native,
                    readings,
                    config,
                    allow_bash,
                    sha(HERE / "prompt.txt"),
                    sha(HERE / "schema_example.txt"),
                ]
            ).encode()
        ).hexdigest()
        folder = work / "ocr" / "merge" / fingerprint
        result = folder / "result.json"
        if result.exists():
            return json.loads(result.read_bytes())
        folder.mkdir(parents=True, exist_ok=True)
        attempt = Path(tempfile.mkdtemp(dir=folder, prefix="session-"))
        ws = None
        if allow_bash:
            ws = attempt / "inputs"
            ws.mkdir()
            shutil.copyfile(image, ws / "page.webp")
            for name, value in dict(readings, words=native, blocks=choices).items():
                (ws / (name + ".json")).write_text(packed(value))
            with fitz.open() as single:
                single.insert_pdf(doc, from_page=page.number, to_page=page.number)
                single.save(ws / "page.pdf")
        output = session(
            client, config["vlm_merge"], image, page, choices, size, native, attempt, ws
        )
        output["source_warnings"] = warnings
        output["text"] = output.pop("content_md")
        staged = attempt / "result.json"
        staged.write_text(packed(output))
        os.link(staged, result)
        return output


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--stage", choices=("all", *READERS, "merge"), default="all")
    parser.add_argument(
        "--sandbox-bash", action="store_true", help="Allow the original bubblewrap tool"
    )
    args = parser.parse_args()
    work = args.work.resolve(strict=True)
    config = json.loads(MODELS_FILE.read_bytes())
    rows = [
        json.loads(s)
        for s in (work / "pages.jsonl").read_text().splitlines()
        if s.strip()
    ]
    if not rows or len({r["id"] for r in rows}) != len(rows):
        raise ValueError("Expected nonempty pages with distinct IDs")
    images, keys = {}, []
    for row in rows:
        path = work / row["image"]
        key = sha(path)
        if row.get("image_sha256", key) != key:
            raise ValueError("Page image changed since rendering")
        keys.append(key)
        images[key] = path
    for reader in READERS:
        if args.stage in ("all", reader):
            run_reader(work, reader, images)
    if args.stage in ("all", "merge"):
        model = config["vlm_merge"]
        client = ChatClient(model["model"], effort=model.get("reasoning_effort"))
        with tempfile.TemporaryDirectory(dir=work) as tmp:
            out = Path(tmp) / "merged.jsonl"
            with out.open("w") as stream:
                for key, row in zip(keys, rows, strict=True):
                    result = merge(
                        work, key, images[key], row, config, client, args.sandbox_bash
                    )
                    print(packed({**row, **result}), file=stream)
            out.replace(work / "merged.jsonl")


if __name__ == "__main__":
    main()
