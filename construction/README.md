# How the benchmark was constructed

The [released questions](../benchmark/) are fixed. The following commands replay recorded decisions locally, without credentials or access to the guidelines. Use Python 3.12 from this directory.

```sh
python3 complexity/replay.py
python3 -m unittest step1.s6_question_set.tests.test_construct
python3 -m pip install -r requirements.txt
python3 replay_split.py
```

The first command reconstructs all 150 judge requests from the [prompt](complexity/prompt.txt), [model settings](complexity/models.json), [example order](complexity/example_order.txt) and question text. It checks each request against its recorded SHA-256 digest in [votes.csv](complexity/votes.csv) and reproduces all 112 labels. Add `--requests build/requests` to export the individual JSON bodies locally. The script makes no API calls.

The 31 BRINK expert examples reflect selection by a clinician. Their paired patient wordings inherit the corresponding label. For the other 50 questions, at least two of three judges must predict selection for the label to be Complex. These labels are an [exploratory proxy](../benchmark/validation.md). Replaying them establishes their provenance.

The last command applies the original greedy [allocation rule](step1/s6_question_set/stage6_split/split.py) to [pre-allocation pair counts](family_counts.csv). Counts for figures and multiple statements overlap the answerable count. The algorithm keeps each family together, balances four counts and family totals, and uses seeded tie breaking. The replay compares family assignments with all 101 released development questions and 112 test questions. The original allocation precedes final question exclusions.

## Generation with authorized inputs

Start with the [BRINK anchoring adapter](step1/s6_question_set/stage1_sources/source1_brink/step1_anchor.py) and the study's cleaned table and GuideLineKG archive. Place them in `data/val_cleaned_final_with_complexity.tsv` and `data/guidelinekg/GuideLineKG_step5.zip`. These inputs require separate access. The following offline command checks the study digests and resolves 188 of 299 BRINK records.

```sh
python3 -m step1.s6_question_set.stage1_sources.source1_brink.step1_anchor --out build/brink --study
```

The [text pipeline](step1/s6_question_set/run_text_questions.py) audits graph links, chooses tasks, constructs two-statement and gap seeds, and produces paired clinician and patient wordings. The [figure pipeline](step1/s6_question_set/stage1_sources/source4_figures/build_figure_questions.py) selects further candidates from graph statements associated with figures. Both use the same [wording prompts](step1/s6_question_set/stage2_wording/wording.py), [source leakage checks](step1/s6_question_set/stage3_source_filter/source_filter.py) and [closed-book screening](step1/s6_question_set/stage4_closed_book/closed_book_filter.py). Seeds, model identifiers and budgets are in the text pipeline.

Supply the original page manifest in `data/ocr/INPUT_MANIFEST.json` with `pages` entries containing `page_id` and `artifact_path` relative to `data/ocr/`. Supply corresponding page images in `data/images/`. The optional physician wording examples in `build/inputs/doctor.docx` are private. Omitting them changes the model inputs.

```sh
python3 -m step1.s6_question_set.run_text_questions --tag pilot --offline
```

The following commands require an authorized OpenRouter account via `OPENROUTER_API_KEY`. They incur charges and transmit source material to external models. Run them only with permission for those transfers. Model availability and outputs can change. Keep private inputs, logs and outputs outside version control.

```sh
python3 -m step1.s6_question_set.run_text_questions --tag main
python3 -m step1.s6_question_set.stage1_sources.source4_figures.build_figure_questions --tag main
```

The [image checks](step1/s6_question_set/stage5_image_check/) require the original study catalog, OCR and database edition. The scripts expect `pages.tsv` and `documents.tsv` under `step1/s1_split_dedup/`, `families.tsv` under `step1/s2_document_families/`, `data/ocr/pages.jsonl`, and `build/corpus/{page_lineage.tsv,corpus.sqlite}`. The [final edition check](step1/s6_question_set/stage5_image_check/final_edition_veto.py) also requires the private database receipt `build/corpus/installed.json` with `active_sha256` and `publication_run`, plus its matching database and manifest under `runs/<publication_run>/`. Image verification sends page images to external models. The final split runs locally.

```sh
python3 -m step1.s6_question_set.stage5_image_check.read answer
python3 -m step1.s6_question_set.stage5_image_check.read answer --candidates build/question_figures/candidates.jsonl
python3 -m step1.s6_question_set.stage5_image_check.read gap
python3 -m step1.s6_question_set.stage6_split.split --dry-run
```

Omit `--dry-run` to write the pre-exclusion split under `build/split/`. The SHA-256 lists in `protocols/` bind this source distribution, including its paths, credentials handling and dependency list. A fresh generation is a separate experiment. The public release contains no original page images, OCR streams or graph groundings.
