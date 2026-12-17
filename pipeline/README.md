# Rebuild the CardioCite study and start Luna

The [PDF catalog](../notebooks/sources.md) identifies 204 inputs by title and hash. Files containing several works must match as a whole. Obtain the 197 canonical PDFs from authorized sources and place them in `pipeline/input/`. Only the [open example](../examples/euae049/) is distributed. You can try it independently with `docker compose up --build` at the repository root.

## Complete study workflow

Use Linux with Python 3.12, Docker Compose v2, NVIDIA Container Toolkit, GPU capacity for the [checkpoints](../MODELS.md), and storage for the models and intermediate files. Check the [third-party conditions](../THIRD_PARTY.md) before processing or distributing results. Run the file check before allocating a GPU.

```sh
python3 notebooks/catalog.py --check pipeline/input --require-study
```

Set `LLM_BASE_URL` to an authorized Chat Completions endpoint with image and tool support. Supply `LLM_API_KEY` through the shell if needed. Confirm access to the models in [OCR settings](ocr/models.json) and [caption settings](captions/models.json). Set the [answer provider](../app/README.md) independently or leave `CC_MODEL` unset for retrieval only. Replacing the study editor or checkpoints creates a new configuration.

**The next command runs inference across the entire collection.** A remote editor and caption service receive source material and can incur substantial charges. For a restricted deployment use an approved internal endpoint and provision weights in advance.

```sh
./pipeline/start.sh study
```

The [launcher](start.sh) checks inputs and calls the [container build](build_docker/build.sh) in order. The three OCR readers run separately. The editor combines their blocks with positioned PDF words and the page image. Figure review and lettering precede the database build. The embedding stage indexes complete pages. The search service verifies the index against the corpus and loads the query encoder from the same model cache. Luna connects over a private Unix socket. Open [localhost:8080](http://127.0.0.1:8080) after startup.

Use `./pipeline/start.sh serve` to serve an existing completed build without rerunning inference. For local Qwen on a Linux host, [start the model](../app/README.md#local-qwen4) and set `CC_LOCAL_QWEN=1` before invoking the launcher. Allow VRAM for both processes. For Vertex, set `CC_PROVIDER=vertex` and the credential file described in the [deployment guide](../app/README.md). To stop services, use `docker compose -f compose.yaml -f compose.study.yaml down`. Keep the model cache if you plan to restart offline.

## Individual stages

Place authorized PDF files under `pipeline/input/`. Filenames are arbitrary. Keep that folder and `pipeline/work/` private. The work directory holds PDF copies, page images, OCR, tool responses, crops, a SQLite database and an embedding index. Neither directory is included in container builds.

## Choose a collection

* **Study** uses the frozen split and duplicate decisions. [Sources](pages/sources.csv) lists 342 segments from 204 PDFs, including duplicate sources. [Documents](pages/documents.csv) lists 230 retained works and their canonical input digests. The build needs those 197 distinct PDFs. [Page mapping](pages/mapping.csv) identifies 2,415 occurrences by source page and digest. A different edition or PDF encoding can change its digest.
* **Custom** accepts a different collection. Each distinct file becomes one document, with one-based PDF page numbers. Supply guideline PDFs only. This mode does not recreate the benchmark split.

## Docker build

Use Linux with Docker Compose, NVIDIA container support and sufficient GPU memory for the checkpoints. Set `LLM_BASE_URL` to an authorized Chat Completions endpoint and supply `LLM_API_KEY` if needed. The merge and caption steps send source content to that endpoint and can incur charges. Check model access and data permissions first. From the repository root run one command for the chosen collection.

```sh
./pipeline/build_docker/build.sh study
# For a different collection in a fresh workspace
./pipeline/build_docker/build.sh custom
```

[Compose](build_docker/compose.yaml) isolates the OCR and embedding dependencies. This builds the corpus only. For a CPU-only check with a sample PDF, without inference, run

```sh
docker compose -f pipeline/build_docker/compose.yaml run --build --rm pages pages --mode custom
```

Use a new work directory for each run. Move the previous work directory aside before starting a full Docker build.

## Python entry point

Install each stage's requirements in its own Python 3.12 environment. The pages environment can also run captions and corpus. Set `PIPELINE_OCR_PYTHON` and `PIPELINE_EMBEDDINGS_PYTHON` to absolute interpreter paths for the two GPU environments. Install torch and torchvision for the embedding GPU. From the root run `python -m pipeline.run all --mode study`. Replace `all` with a stage below for a single step. All stages accept `--work DIR`.

| Stage | Method | Output |
|---|---|---|
| pages | Identify PDFs by SHA-256, apply the page map, render at 1,100 pixels wide and extract native text | pages.jsonl, render.json |
| [ocr](ocr/) | Three independent readers, then merge page image, OCR and positioned PDF words with the [editor prompt](ocr/prompt.txt) | merged.jsonl |
| [captions](captions/) | Crop figures, check captions and transcribe lettering | captions.jsonl, figures/ |
| corpus | Assemble four linked tables for the [harness](../harness/) | corpus.sqlite |
| [embeddings](embeddings/) | Encode full page images as token vectors for late interaction | index/ |

Model identifiers and settings live in [OCR](ocr/models.json), [caption](captions/models.json) and [embedding](embeddings/models.json) JSON files. See [local search](embeddings/README.md) to connect the index to the harness.

## Reproduction limits

Study mode checks raw RGB pixels against the reference renders. Original search images used separate lossy WebP encoding. By default this builder saves lossless renders. For identical search inputs, authorized holders may supply original WebPs as `pipeline/input/rasters/<image_sha256>.webp`. Check that `file_matches` equals 2415 before comparing to the frozen image index. Fresh inference can differ from stored outputs. Use [offline replay](../README.md) to check reported results without model calls.
