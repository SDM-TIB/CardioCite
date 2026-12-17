"""Render authorized PDFs using the frozen page map, or process a new collection."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import struct
import shutil

from PIL import Image
import pymupdf as pdf

HERE = Path(__file__).parent


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def render(page, dest):
    scale = min(1100 / page.rect.width, 16383 / page.rect.height)
    pix = page.get_pixmap(matrix=pdf.Matrix(scale, scale), colorspace=pdf.csRGB,
                          alpha=False, annots=True)
    size = pix.width, pix.height
    pixels = pix.samples
    rgb = hashlib.sha256(struct.pack('>II', *size) + pixels).hexdigest()
    with Image.frombytes('RGB', size, pixels) as image:
        image.save(dest, format='WEBP', lossless=True, method=4)
    return rgb, digest(dest)


def prepare(root, work, mode):
    files = {digest(p): p for p in sorted(root.rglob('*'))
             if p.is_file() and p.suffix.lower() == '.pdf' and not p.is_symlink()}
    if not files:
        raise SystemExit('No PDF files found in input.')
    with (HERE / 'mapping.csv').open() as f:
        mapping = list(csv.DictReader(f))
    required = {r['source_sha256'] for r in mapping}
    if mode == 'study' and required - files.keys():
        raise SystemExit(f'Missing {len(required - files.keys())} canonical PDFs. See documents.csv or use --mode custom.')
    work.mkdir(parents=True, exist_ok=True)
    if (work / 'pages.jsonl').exists():
        raise SystemExit('Use a new work directory for a new run.')
    images = work / 'images'
    images.mkdir(exist_ok=True)
    (work / "pdfs").mkdir(exist_ok=True)
    counts = dict(pages=0, pixel_matches=0, file_matches=0)
    # Source page numbers refer to the original collection PDF before splitting.
    tmp = work / 'pages.partial'
    with tmp.open('w') as out:
        for sha in sorted(required if mode == 'study' else files):
            path = work / "pdfs" / (sha + ".pdf")
            shutil.copyfile(files[sha], path)
            if digest(path) != sha:
                raise ValueError("Source changed during copy")
            with pdf.open(path) as doc:
                rows = ([r for r in mapping if r['source_sha256'] == sha] if mode == 'study'
                        else [dict(page_id=f'{sha}_p{i:04}', source_page_num=i)
                              for i in range(1, len(doc)+1)])
                for row in rows:
                    number = int(row['source_page_num'])
                    page = doc[number - 1]
                    dest = images / (row['page_id'] + '.webp')
                    rgb, webp = render(page, dest)
                    if mode == 'study':
                        if rgb != row['rendered_sha256']:
                            raise ValueError(f"Unexpected reference pixels for {row['page_id']}")
                        # Original retrieval rasters were separately encoded, lossy files.
                        original = root / 'rasters' / (row['image_sha256'] + '.webp')
                        if original.is_file():
                            if digest(original) != row['image_sha256']:
                                raise ValueError('Invalid study raster')
                            shutil.copyfile(original, dest)
                            webp = digest(dest)
                    counts['pages'] += 1
                    counts['pixel_matches'] += int(rgb == row.get('rendered_sha256'))
                    counts['file_matches'] += int(webp == row.get('image_sha256'))
                    item = dict(id=row['page_id'], pdf=os.path.relpath(path, work), page=number,
                                source_sha256=sha, image=str(dest.relative_to(work)),
                                image_sha256=webp, rendered_sha256=rgb, text=page.get_text('text'))
                    print(json.dumps(item, ensure_ascii=False), file=out)
    report = dict(mode=mode, **counts)
    (work / 'render.json').write_text(json.dumps(report, indent=2))
    print(report)
    tmp.replace(work / 'pages.jsonl')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--mode', choices=['study', 'custom'], default='study')
    args = parser.parse_args()
    prepare(args.input.resolve(), args.work.resolve(), args.mode)
