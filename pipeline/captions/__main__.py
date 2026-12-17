"""Apply the study caption and lettering prompts to merged page figures."""

import argparse
import json
import os
from pathlib import Path

import pymupdf
from PIL import Image
from pipeline.ocr.client import ChatClient

from . import generate_captions as labels
from . import transcribe_figures as letters


def sender(options, folder):
    """Expose only the images selected by the read-only tools to the configured endpoint."""
    folder.mkdir()
    client = ChatClient(options["model"], effort=options.get("reasoning_effort"))

    def send(turn, prompt, images):
        content, metadata = client.send(prompt, images)
        receipt = dict(
            settings=options,
            prompt=prompt,
            images=[labels.checksum(p) for p in images],
            response=content,
            metadata=metadata,
        )
        (folder / f"{turn}.json").write_text(json.dumps(receipt))
        return content

    return send


def process(row, work, area, models, cache):
    if not row["figures"]:
        return row
    image, pdf = (work / row[k] for k in ("image", "pdf"))
    for source in (image, pdf):
        if not source.resolve(strict=True).is_relative_to(work.resolve()):
            raise ValueError("Source outside work directory")
    page = row["page"]
    completed = []
    with pymupdf.open(pdf) as doc, Image.open(image) as raster:
        for i, original in enumerate(row["figures"], 1):
            box = original["box"]
            if not (
                len(box) == 4
                and all(type(x) is int for x in box)
                and 0 <= box[0] < box[2] <= raster.width
                and 0 <= box[1] < box[3] <= raster.height
            ):
                raise ValueError("Figure outside page")
            folder = area / str(i)
            folder.mkdir()
            crop = folder / "crop.png"
            raster.crop(box).convert("RGB").save(crop)
            digest = labels.checksum(crop)
            fig = dict(original, file=str(crop.relative_to(work)), sha256=digest)
            packet = dict(
                document="document.pdf",
                document_sha256=labels.checksum(pdf),
                pages=len(doc),
                page=page,
                page_id=row["id"],
                image_sha256=labels.checksum(image),
                box_px=box,
                crop_sha256=digest,
                caption=fig["caption"],
                figure_on_page=i,
            )
            settings = models["captions"]
            dest = folder / "caption"
            decision = labels.caption(
                packet, pdf, image, crop, dest, sender(settings, dest)
            )
            fig = labels.enriched(fig, decision, packet, settings["model"])
            # Lettering was assessed once per unique crop, independently of caption quality.
            if "figure_transcription" in models:
                settings = models["figure_transcription"]
                if digest not in cache:
                    single = folder / "page.pdf"
                    with pymupdf.open() as out:
                        out.insert_pdf(doc, from_page=page - 1, to_page=page - 1)
                        out.save(single, no_new_id=True)
                    geometry = dict(
                        image_sha256=packet["image_sha256"],
                        crop_sha256=digest,
                        box_px=box,
                        page_size_px=list(raster.size),
                        page_pdf_sha256=labels.checksum(single),
                    )
                    dest = folder / "lettering"
                    cache[digest] = letters.inspect_crop(
                        geometry, single, image, crop, dest, sender(settings, dest)
                    )
                fig = letters.enriched(fig, cache[digest], settings["model"])
                fig["lettering"] = cache[digest]
            completed.append(fig)
    return dict(row, figures=completed)


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument(
        "--models", type=Path, default=Path(__file__).with_name("models.json")
    )
    args = parser.parse_args()
    models = json.loads(args.models.read_text())
    work = args.work
    cache = {}
    area = work / "figures"
    area.mkdir(mode=0o700)
    pending = area / "pending.jsonl"
    if (work / "captions.jsonl").exists():
        raise FileExistsError("captions.jsonl already exists")
    with (
        (work / "merged.jsonl").open(encoding="utf-8") as source,
        pending.open("x") as output,
    ):
        for index, line in enumerate(source):
            dest = area / str(index)
            dest.mkdir()
            print(
                json.dumps(process(json.loads(line), work, dest, models, cache)),
                file=output,
            )
    pending.rename(work / "captions.jsonl")


if __name__ == "__main__":
    main()
