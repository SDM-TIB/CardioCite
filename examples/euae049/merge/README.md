# Replaying the page merge

[Lenarczyk et al., Europace 26 (2024), euae049](https://doi.org/10.1093/europace/euae049). © The Author(s) 2024, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). CardioCite extracted PDF words, combined three OCR readings and generated page layouts and Markdown. These transcriptions can contain errors.

## Follow one page

[Page 2](p0002/) includes the graphical abstract. The model chose the reading order, specified edits and located the image. Compare the empty original caption with the description added during the [subsequent caption pass](../figures/).

| File | Recorded data |
|---|---|
| [words.json](p0002/words.json) | Native PDF word records in extraction order. Each array holds the four box edges, word, block index, line index and word index. |
| [request.json](p0002/request.json) | Page ID, model, effort, image digest, dimensions and OCR alternatives. C, M and P identify Chandra, MinerU and PaddleOCR. Input boxes and PDF words use a 0–1000 scale per axis from the upper left. |
| [program.json](p0002/program.json) | The model's JSON decision. An empty order retains all blocks of the selected base. Changes can replace individual fields or introduce new blocks. |
| [output.json](p0002/output.json) | Merge result before caption review. Layout and figure boxes use image pixels. Crop links point to the exported PNGs. |

[Instructions](instructions.txt) give the shared transcription task. The first turn included rounded PDF word boxes and OCR alternatives alongside the page image. The original prompt digest includes a format example omitted from this export. The input file digests identify the original records before repackaging. The model returned a valid program on its first turn on all 36 pages.

## Offline verification

Run from the repository root in a Python 3.12 environment.

```sh
python -m pip install beautifulsoup4==4.15.0 markdownify==1.2.4 pillow==13.0.0
python examples/euae049/merge/replay.py
```

The script rebuilds the alternative blocks from all 108 [reader records](../readers/), applies the 36 recorded programs with the [merge implementation](../../../pipeline/ocr/blocks.py), and checks each result including the crop digests. It needs no model access. The programs specify 167 changes. The merge produced 752 layout blocks from 36 pages with 30,461 PDF word records. The caption pass produced the 753 blocks in the [final corpus records](../figures/pages.json).
