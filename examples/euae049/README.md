# From one PDF to a searchable corpus

Explore a complete 36-page consensus statement from the CardioCite study. The files are recorded results. You can reconstruct the layouts and build a SQLite database on a CPU without API keys or model downloads.

[Original PDF](euae049.pdf) · [Browse all 36 pages](pages/README.md) · [Article at the publisher](https://doi.org/10.1093/europace/euae049)

## Follow the graphical abstract on page 2

<table><tr><td width="43%"><a href="pages/p0002.webp"><img src="pages/p0002.webp" alt="Full second page"></a></td><td><a href="figures/p0002-01.png"><img src="figures/p0002-01.png" alt="Extracted graphical abstract"></a></td></tr></table>

1. **Read the source.** Compare the [page image](pages/p0002.webp) with the [positioned PDF words](merge/p0002/words.json). The word boxes use a normalized 0–1000 scale.
2. **Compare readers.** [Chandra OCR 2](readers/chandra/p0002.json), [MinerU 2.5 Pro](readers/miner/p0002.json) and [PaddleOCR-VL 1.6](readers/paddle/p0002.json) read the same image independently. Their native results retain distinct coordinate systems. See the [checkpoint revisions](../../pipeline/ocr/models.json).
3. **Inspect the edit.** The [editor instructions](merge/instructions.txt) and [normalized alternatives](merge/p0002/request.json) show how the model received the task. Its [JSON program](merge/p0002/program.json) controls reading order, corrections and crop selection. The [first merged layout](merge/p0002/output.json) precedes caption review.
4. **Check the figure.** The graphical abstract had no descriptive caption in the initial extraction. Compare the [crop](figures/p0002-01.png) with the [caption decisions](figures/captions.json) and [lettering](figures/lettering.json). The model generated this description. Seven other captions came from print and one was reconstructed. See the [caption prompt](../../pipeline/captions/caption_prompt.txt).
5. **Use the final records.** [Final Markdown and layouts](figures/pages.json) contain 753 blocks after caption review. The [page vectors](embeddings/) come directly from the full WebP images, independently of the OCR and caption pipeline.

## Run offline

From the repository root with Python 3.12, run the following command to verify the checksums and create a fresh database. Omit the output option for a temporary verification build.

```sh
python examples/euae049/example.py --out build/euae049
```

Search the resulting database with SQLite.

```sql
SELECT page_num, printed_page, section_path
FROM pages JOIN page_ocr USING (page_id)
WHERE content_md LIKE '%electrical storm%'
ORDER BY page_num;
```

The example keeps the article type `statement`. A tool restricted to formal guidelines may filter it out. The [merge replay](merge/) separately reconstructs all 752 initial blocks from the reader results and edit programs. [Full pipeline instructions](../../pipeline/) describe fresh model inference. This single article is outside the eight test reference works.

## Corpus data structure

[pipeline/corpus.py](../../pipeline/corpus.py) builds `corpus.sqlite` with four tables. Each family has one or more documents. Each document has one or more pages. Each page has exactly one OCR record.

```text
families 1:n documents 1:n pages 1:1 page_ocr
```

SQLite stores all identifiers and digests as `TEXT`. The columns `section_path`, `layout_json` and `figures` hold JSON strings. Document metadata comes from [pipeline/pages/documents.csv](../../pipeline/pages/documents.csv).

**families**

| Field | Type | Meaning |
|---|---|---|
| `family_id` | TEXT, primary key | Group of related publications. The question split keeps each family on one side. |
| `label` | TEXT | Same value as `family_id`. |

**documents** (one row per work)

| Field | Type | Meaning |
|---|---|---|
| `doc_id` | TEXT, primary key | SHA-256 digest that identifies the work. It equals `source_sha256` for 193 of the 230 study works. |
| `family_id` | TEXT → `families` | Family of the work. |
| `title`, `issuer`, `doi` | TEXT | Bibliographic data. `doi` may be empty. |
| `year` | INTEGER | Publication year. May be empty. |
| `lang` | TEXT | `en` or `de`. |
| `type` | TEXT | `guideline`, `statement`, `article`, `patient` or `other`. |

**pages**

| Field | Type | Meaning |
|---|---|---|
| `page_id` | TEXT, primary key | `doc_id` + `_p` + four-digit page index. |
| `doc_id` | TEXT → `documents` | Work that contains the page. |
| `page_num` | INTEGER | Page index within the work, from 1. Unique per `doc_id`. |
| `printed_page` | TEXT | Page number printed on the page, as text. NULL when none was read, as on page 1 here. |
| `image_sha256`, `image_path` | TEXT | Digest and relative path of the WebP page image. |
| `source_sha256` | TEXT | Digest of the PDF file that supplied the page. It identifies the edition and encoding. |
| `source_page_num` | INTEGER | Page index in that PDF, from 1. It differs from `page_num` when a combined PDF was split into works. |

**page_ocr**

| Field | Type | Meaning |
|---|---|---|
| `page_id` | TEXT, primary key → `pages` | Page of this record. |
| `content_md` | TEXT | Full page in reading order as Markdown. Figures appear as image links. |
| `section_path` | TEXT (JSON array) | Section headings on the page, in reading order. |
| `layout_json` | TEXT (JSON array) | Blocks with `id`, `type`, `box` and `text`. Figure blocks add `figure_index` and `file`. |
| `figures` | TEXT (JSON array) | Figure crops with `box`, `file`, `sha256`, `kind`, `caption` and `caption_origin`, among other fields. |

Keep the positions apart. `page_num` and `source_page_num` count PDF pages. `printed_page` is the label on the page. Boxes in `layout_json` and `figures` give left, top, right and bottom pixels on the page image, here 1100 × 1466. The [PDF words](merge/p0002/words.json) and [reader alternatives](merge/p0002/request.json) instead use a 0–1000 scale. [sources.csv](../../pipeline/pages/sources.csv) records a page region for four split segments. The database does not store regions. Figure lettering stays in [lettering.json](figures/lettering.json) and is not part of the database.

### Page 2 in the database

The rows below come from the database built by `example.py`. Long values are shortened with `…`.

| Table | Values |
|---|---|
| families | `va-scd-guidelines` |
| documents | `cbed9800…`, `va-scd-guidelines`, 2024, `en`, `statement`, `10.1093/europace/euae049` |
| pages | `cbed9800…_p0002`, `page_num` 2, `printed_page` `"2"`, `image_path` `pages/p0002.webp`, `image_sha256` `497008c2…`, `source_page_num` 2 |

`page_ocr.section_path`:

```json
["Abstract", "Graphical Abstract", "Keywords", "Table of contents"]
```

`page_ocr.content_md`, around the figure:

```markdown
## Graphical Abstract

![Illustration](p0002-01.png)

## Keywords

Electrical storm • Arrhythmia • Ventricular tachycardia • …
```

`page_ocr.layout_json`, three of 14 blocks:

```json
[{"id": "C7", "type": "section_header", "box": [62, 496, 235, 519], "text": "## Graphical Abstract"},
 {"id": "F1", "type": "figure", "box": [144, 537, 945, 861], "figure_index": 0, "file": "p0002-01.png", "text": "![Illustration](p0002-01.png)"},
 {"id": "C9", "type": "section_header", "box": [62, 877, 157, 899], "text": "## Keywords"}]
```

`page_ocr.figures`, shortened:

```json
[{"figure_index": 0, "box": [144, 537, 945, 861], "file": "p0002-01.png", "kind": "diagram",
  "caption_origin": "generated", "caption": "Graphical abstract of electrical storm organized into five sections: …",
  "sha256": "823d6940…"}]
```

The figure box matches the [crop](figures/p0002-01.png). The [final page records](figures/pages.json) and [figure records](figures/captions.json) hold the full values.

### Study corpus counts

[documents.csv](../../pipeline/pages/documents.csv) lists 230 works in 40 families. They come from 197 distinct PDF files. 37 works have a `doc_id` that differs from their source digest. Their languages are 164 English and 66 German. [mapping.csv](../../pipeline/pages/mapping.csv) lists 2,415 pages with 2,392 distinct `image_sha256` values. A study build therefore has 40 families, 230 documents and 2,415 rows in `pages` and `page_ocr`. This example has one family, one document and 36 pages with nine figures.

## Attribution and changes

Radosław Lenarczyk, Katja Zeppenfeld, Jacob Tfelt-Hansen et al. [Management of patients with an electrical storm or clustered ventricular arrhythmias](https://doi.org/10.1093/europace/euae049). *Europace* 26(4), 2024, euae049. © The Author(s) 2024. Published by Oxford University Press on behalf of the European Society of Cardiology. [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/).

The PDF is unchanged. CardioCite rendered pages, extracted words, ran OCR, combined readings, cropped figures, reviewed captions, transcribed lettering and encoded page images. The original article retains its CC BY 4.0 terms. The [Chandra OCR 2](https://huggingface.co/datalab-to/chandra-ocr-2) readings and derivatives of those outputs are supplied under Datalab’s [Modified AI Pubs Open RAIL-M license](../../THIRD_PARTY.md#chandra-license-copy), including its use restrictions and share-alike terms. See [third-party notices](../../THIRD_PARTY.md) for the other components. Respect any separate credits. The authors and publisher have not verified the machine outputs. For research use, check transcriptions against the original. The [checksums](SHA256SUMS) identify the distributed records.
