# CardioCite model inventory

The identifiers below describe the study. For new answers, set `CC_MODEL` to an image and tool capable model supported by your endpoint, following the [harness instructions](harness/README.md#ask-a-question). The [offline example](examples/euae049/) needs no model access.

## Document processing and retrieval

| Stage | Checkpoint | Pinned revision |
|---|---|---|
| Chandra OCR | `datalab-to/chandra-ocr-2` | `f656dff3516a3ead1bb03bd8abc81ee76ad3170a` |
| MinerU OCR | `opendatalab/MinerU2.5-Pro-2605-1.2B` | `08aaea840498d49ce16247b6263196cf02814885` |
| PaddleOCR | `PaddlePaddle/PaddleOCR-VL-1.6` | `7eb299a0d1cc8368566523e2f75a2aea95033bb5` |
| Layout detection for PaddleOCR | `PaddlePaddle/PP-DocLayoutV3_safetensors` | `e4f489dc536556fc1be02b973ba06756e0d4a2ac` |
| Full-page image and query encoding | `perplexity-ai/pplx-embed-v2-late-9b` | `e6f9fd05b69356dec68b9b15443d3e963f3d2c09` |

The [page editor](pipeline/ocr/models.json) uses `gpt-6.3-astra` at low reasoning effort to combine the three readings with the image and positioned PDF words. The [figure stage](pipeline/captions/models.json) uses the same model and effort for caption review and lettering transcription.

The [late_image encoder](pipeline/embeddings/models.json) maps page images and text queries to sets of 128-dimensional vectors. [MaxSim scoring](retrieval/search.py) matches each query vector against the page vectors. The [example index](examples/euae049/embeddings/) contains 56,412 FP16 vectors across 36 pages.

## Answer comparison

The [correctness workbook](visualisation/answer_correctness/) compares each model on 92 answerable formulations under Raw, Text RAG and CardioCite. The open-weight hashes below identify reference checkpoints in the study configuration. An API model ID alone cannot establish the exact weights served.

| Model | Recorded model ID | Reference checkpoint and revision |
|---|---|---|
| Qwen4-35B-A3B | `qwen/qwen4-35b-a3b` | `Qwen/Qwen4-35B-A3B` · `c93e56b88723044caa5fb44d752795e41f7a0cc8` |
| LFM3-VL-2B | `LFM3-VL-2B` | `LiquidAI/LFM3-VL-2B` · `2c4698d322e04fd09df81e41d9a21dbe88b438ea` |
| Inkling 2 Mini | `thinkingmachines/inkling-2-mini` | `thinkingmachines/Inkling-2-Mini` · `5703cc202c340ac1bfcaa761345d5fd4cfc1d21c` |
| 6.3 Astra | `gpt-6.3-astra` | No weight revision recorded |

[Run settings](evaluation/runs.json) and [released responses](traces/) cover Qwen4 and Astra. Astra used high effort for answer correctness and low effort for the separate 20-question abstention run. The [evaluation protocol](evaluation/README.md#workbook-and-run-records) describes how the response records map to the workbook. The [physician assessment](visualisation/expert_evaluation/) compares CardioCite, Kimi K3.1 Pro, Qwen4-35B-A3B and gpt-oss-20b on 20 selected questions.

## Complexity labels

For the 50 non-BRINK questions, `openai/gpt-4.1-mini`, `google/gemini-2.5-flash-lite` and `anthropic/claude-haiku-5.5` each predicted clinician selection. Two votes determine the majority. These [classification settings](construction/complexity/models.json) and [150 recorded votes](construction/complexity/votes.csv) concern question labels only.
