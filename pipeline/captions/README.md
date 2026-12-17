# Figure captions and lettering

Run from the repository root with an authorized Chat Completions endpoint configured via `LLM_BASE_URL` and optional `LLM_API_KEY`. The endpoint receives page and figure images, the supplied caption and any additional pages or zooms requested by the model. Check data transfer permissions first. Keep the work directory private.

```sh
python -m pip install -r pipeline/captions/requirements.txt
python -m pipeline.captions --work /private/work
```

[Model settings](models.json) are configurable with `--models path.json`. Both tasks use the shared OCR client at temperature zero. The [caption prompt](caption_prompt.txt) and [lettering prompt](figure_transcription_prompt.txt) are the original study instructions. The runner adapts the study's database workflow to local JSONL files.

1. Read `merged.jsonl` in page order. Use the original one-based PDF page index and the pixel box from each merged figure. Crop the page raster without rescaling.
2. Show the page and crop. The caption model can request other pages or details within the same input PDF. Validate every decision against viewed pages. Keep the supplied caption, transcribe a printed caption or generate a description. The output preserves the earlier caption, source page, origin and crop status.
3. For each distinct crop digest, separately read lettering with a PDF enlargement, page context and optional zooms. Store the recognized regions and uncertainty flags. Remove the `figure_transcription` entry in a copy of the configuration to skip this step.

The final `captions.jsonl` retains one record per page and enriches its figures. `figures/` holds private crops, page PDFs, prompts, model output and usage receipts. Start in a fresh work directory for each run. Generated descriptions are retrieval aids. The selected full-page encoder does not consume them.

Run `python -m unittest pipeline.captions.test_pipeline` with NumPy and the image dependencies for an offline synthetic test of both stages using model doubles.
