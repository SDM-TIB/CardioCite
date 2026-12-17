# Final page structure and figure captions

[Lenarczyk et al., Europace 26 (2024), euae049](https://doi.org/10.1093/europace/euae049). © The Author(s) 2024, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). CardioCite rendered and cropped the pages, processed the text and reviewed the captions with a model. The generated description is not part of the article.

[pages.json](pages.json) exports 36 final page records from the corpus database. Each record includes the section path, Markdown, model and OCR identifiers, and a list of layout blocks. The 753 blocks preserve their page-local IDs. Image links have been rewritten to use the adjacent files. Page numbers start at 1.

[captions.json](captions.json) contains the nine figure records. Join by `page_id` and zero-based `figure_index`. Each `box` gives left, top, right and bottom pixel coordinates on the 1100 × 1466 WebP page, with the origin at top left and the right and bottom edges excluded. All nine PNG files match their stored SHA-256 digests and the RGB pixels of the corresponding page crops.

| Page | Crop | Caption origin |
|---|---|---|
| 2 | [Graphical abstract](p0002-01.png) | Generated |
| 5 | [Figure 1](p0005-01.png) | Printed |
| 9 | [Figure 2](p0009-01.png) | Printed |
| 12 | [Figure 3](p0012-01.png) | Recovered |
| 13 | [Flowchart 1](p0013-01.png) | Printed |
| 14 | [Flowchart 2](p0014-01.png) | Printed |
| 14 | [Figure 4](p0014-02.png) | Printed |
| 20 | [Figure 5](p0020-01.png) | Printed |
| 22 | [Figure 6](p0022-01.png) | Printed |

Compare `caption_before` with `caption` and `caption_note`. On page 2 the model supplied a description for the uncaptioned graphical abstract. On page 12 the model restored a missing hyphen in the printed caption. Seven captions were retained from the page. These are stored processing results and may contain errors.

## Text inside the figures

[lettering.json](lettering.json) links the nine crops by `crop_sha256` to the visual transcriptions and the indexed `search_text`. These readings support retrieval only. Of 314 regions, 56 are marked uncertain. Four crops have partial readings. The page-level `box_px` is in pixels. Each region uses `[left, top, right, bottom, text, uncertain]` on a **crop-relative** 0–1000 scale. Divide the horizontal coordinates by 1000, multiply by crop width and add its left offset to locate the region on the page. Apply the same calculation vertically using height and top offset.
