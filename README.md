[![CardioCite – Ask Luna about cardiology guidelines](assets/banner.png)](https://cardiocite-492516556185.europe-west3.run.app/)

# CardioCite

**Knowledge-Guided Retrieval-Augmented Generation for Evidence-Grounded Question Answering in Cardiology**

How does a change in wording affect the evidence a model finds and cites? CardioCite pairs clinician and patient questions with gold answers and source pages. Luna lets readers follow each cited claim back to the original page.

[**Try Luna**](https://cardiocite-492516556185.europe-west3.run.app/) · [**Open the notebook**](notebooks/CardioCite.ipynb) · [**Download the benchmark**](benchmark/CardioCite.xlsx?raw=true) · [**Read the dataset card**](DATASET_CARD.md)

[**Reproduce the paper results**](#verify-the-release) · [**Authors and affiliations**](CITATION.cff)

https://github.com/user-attachments/assets/c0ce1399-4102-4088-bc28-f12360940c27

[Download the film](assets/CardioCite-Luna.mp4) · [Subtitles](assets/CardioCite-Luna.en.srt) · [Credits](assets/CardioCite-Luna-CREDITS.md)

## Start with one open PDF

CardioCite searches complete page images with late interaction. Start Luna together with the search service:

```sh
git clone https://github.com/SDM-TIB/CardioCite.git
cd CardioCite
docker compose up --build
```

The first start downloads the [pinned 9B encoder](MODELS.md). The service needs an NVIDIA GPU with Container Toolkit. To encode queries on the CPU instead, run `docker compose -f compose.yaml -f compose.cpu-search.yaml up --build` (see [late-interaction search](app/README.md#late-interaction-search)). Luna does not start without the search service.

Open [Luna on localhost](http://127.0.0.1:8080), start the session and search for **Graphical abstract**. Open the first result to inspect [PDF page 2](examples/euae049/pages/p0002.webp). To generate cited answers as well, [connect a local model, Vertex AI or OpenRouter](app/README.md).

The example contains **one open consensus statement**. Startup replays 108 recorded OCR readings and 36 page-editing programs, verifies nine figure crops and assembles the SQLite corpus. Compare the [editor’s decision](examples/euae049/merge/p0002/program.json) with the [caption review](examples/euae049/figures/) and the [56,412 image vectors](examples/euae049/embeddings/). The [late-interaction service](app/README.md#late-interaction-search) encodes new questions and scores these saved page vectors.

## Rebuild the study collection

[**Source titles and DOI links**](notebooks/sources.md) · [**Model IDs and revisions**](MODELS.md) · [**Pipeline instructions**](pipeline/README.md)

The catalog identifies 204 original PDFs. After deduplication, 197 specific files supply 230 works and 2,415 pages. Obtain authorized copies, place them in `pipeline/input/` and check the file hashes before starting inference.

```sh
python3 notebooks/catalog.py --check pipeline/input --require-study
```

On a configured Linux GPU host, `./pipeline/start.sh study` runs the following stages and starts Luna. Read the [setup and cost notes](pipeline/README.md) first. The [notebook](notebooks/CardioCite.ipynb) walks through the same stages with the open example.

| Stage | What to inspect |
|---|---|
| 1. Identify and render | [File boundaries and page hashes](pipeline/pages/mapping.csv) connect every page to an edition. |
| 2. Read each page three times | [Chandra, MinerU and PaddleOCR](pipeline/ocr/) produce independent readings. |
| 3. Reconcile the readings | The [vision-language editor](pipeline/ocr/prompt.txt) uses the image, positioned PDF words and OCR blocks to specify edits. |
| 4. Recover figures | [Caption review and lettering](pipeline/captions/) preserve crops, page locations and uncertainty. |
| 5. Build the corpus and index | [SQLite](pipeline/corpus.py) stores page data. [Late interaction](pipeline/embeddings/) embeds the original page images. |
| 6. Search and answer | [Luna](app/) connects the index to the [harness](harness/), its tools and writing skills. |

## Local use and hardware

Researchers may need to keep questions and licensed material inside their institution. CardioCite can run retrieval and answer generation locally. Once the images and weights are available, use local endpoints and enforce outbound restrictions on the host. A remote editor, captioner or answer model receives material from the corresponding stage. This research setup is unsuitable for identifiable patient data.

**Local use runs the same late-interaction search as the study.** For local answers with quantized Qwen4-35B-A3B and GPU image search together, start with a 32 GB GPU and 64 GB of RAM, or separate GPUs. Encoding queries on the CPU keeps the GPU free for Qwen and needs a CPU with efficient BF16 support and sufficient RAM. These are planning estimates. See [model sizes, trade-offs and local commands](app/README.md#local-qwen4) before choosing hardware. The full OCR build has separate requirements.

## Repository guide

| Directory | Contents |
|---|---|
| [app](app/) | Self-hosted Luna chat, page viewer and local model setup |
| [notebooks](notebooks/) | Executable pipeline walkthrough, file catalog and late-interaction query example |
| [benchmark](benchmark/) | 101 development questions and 112 test questions, gold answers, reference pages, exploratory complexity labels and physician assessments for the BRINK subset |
| [pipeline](pipeline/) | Build a private corpus from PDFs in [the document catalog](pipeline/pages/documents.csv) with three OCR readers, a vision-language editor, figure captions and full-page embeddings |
| [construction](construction/) | Question generation, filtering stages, split assignment and replay of the recorded complexity votes |
| [provenance](provenance/) | Bibliographic records, source digests, PDF page mapping and rights notices for cited documents |
| [retrieval](retrieval/) | Page image retrieval, stored test rankings and offline recall and reciprocal rank calculations |
| [evaluation](evaluation/) | Recompute the published correctness tables and verify the link between model answers and spreadsheet rows |
| [harness](harness/) | Command-line runner, [agent instructions](harness/AGENTS.md), [retrieval tools](harness/agent/tools/) and [writing skills](harness/.agents/skills/) |
| [traces](traces/) | Final responses from [Qwen4](traces/qwen4.jsonl), [Astra](traces/astra.jsonl), [Inkling 2 Mini](traces/inkling.jsonl) and [LFM3-VL-2B](traces/lfm3.jsonl), linked to the test set by `question_id` |
| [visualisation](visualisation/) | Data and plotting scripts for [answer correctness](visualisation/answer_correctness/) and [expert evaluation](visualisation/expert_evaluation/) |

## Verify the release

| Analysis | Sample | Reproduction files |
|---|---|---|
| Page retrieval | 82 original development formulations and 92 answerable test formulations | [Recall@10 by split](retrieval/#development-and-test-recall) |
| Search method comparison | 82 answerable development formulations, 25 methods | [Per-question ranks and means](retrieval/development/) |
| Answer correctness (Figure 3a) | 92 answerable test formulations, four models, three conditions | [Workbook and heatmaps](visualisation/answer_correctness/) |
| Physician assessment (Figure 3b) | 20 selected clinician questions, four systems, 80 ratings | [Workbook and chart](visualisation/expert_evaluation/) |

From a clean checkout with Python 3.12, run

```sh
python3 -m pip install -r requirements-replay.txt
make check-release
```

This replays the split, complexity assignments, retrieval metrics and answer scores offline. It needs no API keys or GPU. The 92 answerable questions and 20 evidence gaps come from separate evaluation runs. See [trace provenance](traces/README.md) before comparing scores.

The command-line harness requires the late-interaction search service and its socket (`--socket`), as described in the [image search instructions](retrieval/). New inference requires an authorized corpus. The hosted demo uses its own model configuration.

## Responsible use and citation

**Manuscript authors**

Disha Purohit, Yashrajsinh Chudasama, Steffan Wolter, Mahsa Forghani, Diya Sudheer, Batoul Khalil, Omran Kassier and Maria-Esther Vidal.

The [citation file](CITATION.cff) records the manuscript authors and affiliations under `preferred-citation`. The top-level authors describe the software. Include the commit identifier when citing a specific analysis.

```bibtex
@misc{cardiocite2026,
  title  = {{CardioCite}: Knowledge-Guided Retrieval-Augmented Generation for Evidence-Grounded Question Answering in Cardiology},
  author = {Purohit, Disha and Chudasama, Yashrajsinh and Wolter, Steffan and Forghani, Mahsa and Sudheer, Diya and Khalil, Batoul and Kassier, Omran and Vidal, Maria-Esther},
  year   = {2026},
  url    = {https://github.com/SDM-TIB/CardioCite},
  note   = {Version 1.0.0}
}
```

[Dataset card](DATASET_CARD.md) · [Croissant metadata](benchmark/croissant.json) · [Ethics and limitations](ETHICS.md) · [Maintenance and corrections](MAINTENANCE.md) · [Contributing](CONTRIBUTING.md) · [Citation metadata](CITATION.cff)

## Licensing

The project software uses Apache 2.0. The contributors’ original [benchmark data](benchmark/) are available under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The [data notice](LICENSE-DATA) explains the scope and the exclusions for third-party material. The [open example](examples/euae049/) has separate article and model-output terms. See [third-party licenses](THIRD_PARTY.md) before reuse. All other source PDFs, page images and full OCR are excluded.

For research use only. Check clinical statements against the original guidelines.

[Software license](LICENSE) · [Data and attribution](LICENSE-DATA) · [Citation](CITATION.cff)
