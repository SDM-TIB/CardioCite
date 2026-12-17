# CardioCite page retrieval

The channel selected on development data was `late_image`. It compares the question against complete page images. This directory supports two distinct workflows.

## Development and test recall

| Evaluation | Answerable formulations | Mean Recall@10 |
|---|---:|---:|
| Original development run for method selection | 82 | 0.9268 |
| Test run with the selected method | 92 | 0.9565 |

The reported 0.93 is the rounded development result for page-image retrieval. Recall measures the fraction of reference images found, averaged over formulations. It does not measure answer correctness.

[Development counts](development_top10.csv) record the number of distinct reference images and the number retrieved in the top ten for each query. The original 41 pairs include the patient wording of FIG-0074. The released development split retains only its clinician wording, leaving 81 answerable formulations. The counts preserve the original denominator without distributing the excluded question text. These counts support recomputing recall at ten only. Test rankings support the full set of metrics below.

Run `python3 evaluation/paper.py` from the repository root with the [replay dependencies](../requirements-replay.txt) installed to check both means against the archived results.

The [development comparison of search methods](development/) reports all compared methods side by side, with per-question reference ranks and a script that recomputes their means.

## Replay the test results

From the repository root, with Python 3.12 and no additional packages:

```sh
python retrieval/replay.py
python retrieval/replay.py --output per_question.csv
```

[pages.tsv](pages.tsv) lists 2,415 page IDs and SHA-256 digests of the corresponding rendered images. Each line in [rankings.tsv](rankings.tsv) begins with a test question ID followed by the **zero-based row numbers** of the pages in descending score order. Both files omit headers. Each ranking covers 2,392 distinct images. Identical images count once. The first ten page IDs in each ranking match the stored top-ten inputs to the answer comparison.

The script joins [test.csv](../benchmark/test.csv) by question ID. For each question it computes the fraction of distinct reference images in the first 1, 3 and 10 results, and the reciprocal rank of the first reference in the complete list. Results are means over question formulations. The 20 evidence gaps have rankings but no reference images and are excluded from these means.

| Answerable questions | n | R@1 | R@3 | R@10 | MRR |
|---|---:|---:|---:|---:|---:|
| All | 92 | .5109 | .8424 | .9565 | .7134 |
| Complex | 65 | .4769 | .8154 | .9462 | .6964 |
| Non-complex | 27 | .5926 | .9074 | .9815 | .7543 |

## Rebuild with authorized images

[search.py](search.py) is a standalone implementation of the selected study channel. A rebuild requires legal access to the exact WebP renders named `<page_id>.webp` in one directory. The script checks their hashes. No renders, OCR, document embeddings or weights are distributed here. Store the inputs, index and socket outside the checkout in a private directory.

Use a separate Python 3.12 environment. The study used an RTX 6000D, CUDA 13.2, PyTorch 2.15.0+cu132 and torchvision 0.29.2. Install compatible GPU builds of PyTorch and torchvision first. The first encoding run downloads the [pinned 9B checkpoint](https://huggingface.co/perplexity-ai/pplx-embed-v2-late-9b/tree/e6f9fd05b69356dec68b9b15443d3e963f3d2c09) unless already cached. These commands require substantial GPU resources.

```sh
python -m pip install -r retrieval/requirements.txt
python retrieval/search.py --images /private/pages --index /private/index
python retrieval/search.py --index /private/index --output /private/rebuilt.tsv
python retrieval/replay.py --rankings /private/rebuilt.tsv
```

Both sides use the same encoder with native query and document prompts, SDPA, BF16 inference and 128-dimensional FP16 stored vectors. Batch sizes are one query and two RGB pages. The original image index also contained figure crops, excluded before scoring. This rebuild encodes pages alone. Hardware, batching and floating-point differences can affect close scores.

For each query token, take its largest dot product over the page's patches. Sum these maxima in FP32. Keep the highest score per image hash, breaking ties by page ID. Order equal image scores by image hash.

## Connect the command-line harness

Start the local Unix socket service in the GPU environment and leave it running only during use:

```sh
python retrieval/search.py --index /private/index --socket /private/search.sock
```

In another terminal, with the [harness dependencies](../harness/README.md) and a matching authorized corpus:

```sh
python harness/run.py --socket /private/search.sock --corpus /private/corpus.sqlite --search-only 'What does a Class I recommendation mean?'
```

The service handles one client at a time. Stop it with Ctrl+C. Without the socket the harness uses its local text baseline.
