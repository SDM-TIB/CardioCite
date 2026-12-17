# CardioCite benchmark

[Development CSV](benchmark/development.csv) · [Test CSV](benchmark/test.csv) · [Excel workbook](benchmark/CardioCite.xlsx) · [Physician review](benchmark/selection/) · [Ethics and intended use](ETHICS.md) · [Croissant metadata](benchmark/croissant.json)

CardioCite supports research on how the wording of an English cardiology question affects evidence retrieval, citation and answering. For example, an information retrieval researcher can compare the pages returned for a clinician's wording with those returned for a plain-language version of the same task. The two versions share a seed and reference pages. Both are research prompts.

## Contents

The release contains 213 formulations from 107 seeds. A formulation is one row. The [family allocation](construction/replay_split.py) keeps document families together. No question, seed or family identifier occurs in both splits.

| Split | Formulations | Seeds | Expert | Patient | Answerable | Evidence gaps | Families |
|---|---:|---:|---:|---:|---:|---:|---:|
| Development | 101 | 51 | 51 | 50 | 81 | 20 | 9 |
| Test | 112 | 56 | 56 | 56 | 92 | 20 | 9 |

Development contains 50 complete pairs and one expert-only item. All 56 test pairs are complete. Among the 92 answerable test formulations, 78 have one reference page and 14 have two. They cite 45 distinct pages across eight publications. The [source inventory](provenance/) maps page IDs to publications and PDF positions. Other pages can also support a correct answer.

| Construction method | Development | Test | Task |
|---|---:|---:|---|
| BRINK, one hop | 8 | 6 | Retrieve a fact anchored to a graph statement |
| BRINK, two hops | 44 | 56 | Follow linked graph information |
| Two statements | 14 | 14 | Combine evidence from two statements |
| Figure | 15 | 16 | Answer a question anchored to a figure |
| Evidence gap | 20 | 20 | Abstain when the study corpus lacks the required support |

## Where the records came from

The [construction pipeline](construction/) anchors BRINK material to GuideLineKG and constructs additional tasks from statements and figures. Language models produce expert and patient formulations. Checks for source clues, closed-book screening and page-image verification shape the released set. This selection favors questions for which retrieval may help. The [open article example](examples/euae049/) demonstrates corpus preparation and sits outside the eight test reference publications.

## Fields and joins

Read CSVs with `encoding="utf-8-sig"`. Parse `answerable` explicitly. Python treats both nonempty strings `"True"` and `"False"` as truthy.

| Fields | Interpretation |
|---|---|
| `question_id`, `seed_id`, `family_id` | Join results by question, pair wordings by seed and group related publications by family. |
| `source`, `hops` | Construction method and recorded hop count (0, 1 or 2). Hop count and number of reference pages can differ. |
| `audience`, `question` | Intended audience (`expert` or `patient`) and English input. |
| `gold_answer`, `answerable` | Formulation-specific reference. Evidence gaps use `[insufficient evidence]` and `False`. |
| `reference_pages` | Page IDs separated by ` \| ` or blank for gaps. The suffix `_p0001` denotes the first page of the corpus document. |
| `number` | Test-only display number. Use the stable question ID for joins. |
| `medical_correctness`, `physician_selection` | Test-only review mark per formulation and selection status for BRINK expert questions. See [review records](benchmark/selection/). |
| `complexity`, `label_source`, `complex_votes` | Test-only complexity proxy, assignment method and count of positive model votes (0–3, blank for BRINK). |

The wording of the gold answer differs within 17 of 56 test pairs. Use the row's own reference for grading. For a question-only evaluation, send only `question` to the system and keep labels, identifiers and references outside the prompt.

## Interpreting annotations

A physician selected 20 of 31 BRINK expert questions. These 20 and their patient counterparts receive `Complex`. The remaining 11 pairs receive `Non-complex`. For the other 50 formulations, three models predicted selection using the same 31 examples. At least two positive votes assign `Complex`. Five of these 25 pairs have different labels across wordings. The resulting 81 Complex and 31 Non-complex labels are [exploratory](benchmark/validation.md). They measure a proxy for selection. They do not establish clinical difficulty.

Review marks for medical correctness are separate. Of 62 BRINK formulations, 54 received Yes, three No, three Cannot assess and two no mark. The other 50 formulations have no physician assessment. The [expert comparison of system answers](visualisation/expert_evaluation/) covers 20 selected questions.

## Reuse and evaluation

* Use development for tuning and report paired differences by seed. Account for shared families when estimating uncertainty. A single family contributes 58 test rows.
* For [retrieval](retrieval/), average recall over distinct reference images per question and use the first relevant image for reciprocal rank. Exclude gaps from these averages and evaluate abstention separately.
* For [answer evaluation](evaluation/), distinguish agreement with the benchmark reference from a clinical review. Document the model settings, how responses were produced and any exclusions. The two [trace experiments](traces/) have different denominators.
* Run `make check-release` from a clean checkout after [installing replay dependencies](README.md#verify-the-release). Replaying recorded decisions requires no original PDFs. Fresh full-corpus inference requires separately authorized inputs.

## License and citation

[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) covers the contributors' original benchmark content as specified in [LICENSE-DATA](LICENSE-DATA). Third-party works and model outputs have separate terms. Cite [CardioCite](CITATION.cff), identify the Git commit and split, link the license and indicate changes. See [ETHICS.md](ETHICS.md) for risks, limitations and responsible reuse.
