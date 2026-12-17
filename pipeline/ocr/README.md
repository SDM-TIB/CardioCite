# Three OCR readers and one page editor

From the repository root, render pages first. Keep the source PDF mount available throughout. Run in a separate Linux x86-64 Python 3.12 environment with a CUDA GPU capable of bfloat16, compatible drivers and a C++ compiler. [requirements.txt](requirements.txt) specifies direct runtime dependencies. [runtime.txt](runtime.txt) records the historical GPU package inventory for comparison.

```sh
python -m pip install -r pipeline/ocr/requirements.txt
python -m pipeline.ocr --work build --stage chandra
python -m pipeline.ocr --work build --stage miner
python -m pipeline.ocr --work build --stage paddle
python -m pipeline.ocr --work build --stage merge
```

Omit the stage argument to execute all four stages in order. [models.json](models.json) holds the three OCR checkpoints, layout detector, exact revisions and page editor settings. The reader names select different preprocessing and output adapters. Replacements must implement the same interfaces. Review checkpoint licenses separately.

1. [engines.py](engines.py) processes each distinct WebP once per reader in a separate process. Chandra uses the pinned package's OCR_LAYOUT_PROMPT. MinerU uses the package's two-step extraction prompts. Paddle uses the detector and task prompts defined in the engine. Raw results are cached by image digest and checked against the configured revision.
2. [blocks.py](blocks.py) converts all three readings into indexed alternatives. [method.py](method.py) reads positioned words directly from the original PDF, applying page rotation. The plain text in pages.jsonl is superseded by these positional records.
3. The editor sees the image, positioned words and all compact blocks. It returns an eight-field edit program, applied deterministically. Figure boxes are exported in pixels alongside the printed captions. The resulting merged.jsonl preserves page IDs and PDF locations. The private ocr/merge directory contains per-turn receipts, uncertainty flags and reconstructed layouts. Use a fresh work directory after changing inputs or methods.

## Editor configuration and differences from the study

Set LLM_BASE_URL to an authorized Chat Completions base URL and LLM_API_KEY if required. The endpoint must support image input and the model configured in models.json. Remove reasoning_effort if unsupported. The merge sends document images and text to this endpoint. Keep all intermediate files private.

The [original instructions](prompt.txt) are accompanied by a [synthetic format example](schema_example.txt) to avoid republishing guideline text. A new endpoint may differ from the study client, including hidden instructions. The session allows seven detail requests, two format repairs and ten turns. PDF crops are available by default. The original optional shell tool requires an explicit --sandbox-bash flag, Linux user namespaces, bubblewrap and a dedicated Python virtual environment. Never enable it on an untrusted host or disable container isolation to accommodate it. With that option each session can inspect a disposable copy of the page, raw OCR and positioned words. No shell command is executed in the default configuration.

## Offline test

Install pillow, pymupdf, markdownify and beautifulsoup4. Run `python -m unittest pipeline.ocr.test_merge` from the repository root. The test uses a synthetic PDF and simulated reader and editor results to exercise the actual page merge, crop, figure coordinates and cache reuse without model downloads.
