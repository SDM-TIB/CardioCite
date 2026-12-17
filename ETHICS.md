# Ethical use of CardioCite

CardioCite is a research resource for evaluating information retrieval and evidence-grounded answers. A cited page may contain a different population, exception, evidence grade or publication date from the one a user has in mind. The resource has not been validated for diagnosis, treatment decisions, triage or autonomous clinical use.

## Data provenance and rights

[Question construction](construction/) uses BRINK material, GuideLineKG, published cardiology documents and model-assisted wording. The patient and expert labels describe writing styles. The study derives questions from published documents. The benchmark contains no consultation transcripts or patient outcome records. The [dataset card](DATASET_CARD.md) distinguishes the inputs, annotations and evaluation tasks.

The [document inventory](provenance/documents.csv) identifies cited editions by DOI, digest and page range. The [rights review](provenance/rights.md) covers the cited subset. A downloadable publication or permission to mine it does not by itself establish permission to redistribute its pages, OCR, figures or model inputs. The [open example](examples/euae049/) includes article attribution, a license link and a description of transformations. Check separate credits for third-party content. The [benchmark license](LICENSE-DATA) applies only to the material it specifies.

Before generating new records, establish that the intended processing, storage, transfer to outside services and distribution are permitted for each input. A local replay of recorded outputs avoids sending source material to a model provider.

## Human review, consent and privacy

One clinician reviewed BRINK formulations and selected questions for a separate [assessment of system responses](visualisation/expert_evaluation/). The [selection export](benchmark/selection/) retains question identifiers and structured decisions. The original review form, private wording examples and free-text review comments are excluded. The clinician's judgments are individual assessments. There is no measure of inter-rater agreement from a single reviewer.

The public files do not establish the terms of reviewer consent or the institution's determination on ethics review. This document makes no claim of approval or exemption. For new human evaluations, consult the responsible institution about review requirements, consent, attribution and the permitted scope of publication before collecting responses.

Do not enter patient details, confidential clinical notes or identifiable case histories into the demo, model prompts, public issues or evaluation files. The [harness](harness/) and [corpus builder](pipeline/) can send questions, text and images to configured services. Check the actual deployment's privacy notice and provider terms before use. An open-source license does not govern service retention or confidentiality.

## Bias and interpretation

* **Coverage.** One family accounts for 58 of 112 test formulations. English prompts and a limited set of publications constrain generalization to other languages, regions, specialties and new editions. The paired patient wording provides no direct evidence of readability or benefit for real patients.
* **Selection.** Source filtering and closed-book screening affect which questions remain. Paired formulations and questions from the same publication are correlated. Report the unit of analysis and subgroup sizes.
* **Annotations.** Physician selection, medical correctness and model agreement are different quantities. Test rows 8, 43 and 78 carry a physician mark of No. Preserve the marks and report how these cases affect any analysis. The [complexity proxy](benchmark/validation.md) should not be used to prioritize clinical cases.
* **Model-generated content.** OCR readers, the page editor, figure captioning and question generators can introduce errors. Compare claims with the original publication, including table headers, exceptions, arrows and footnotes. Agreement among automated systems cannot replace independent clinical review.
* **Evidence gaps.** Expected abstention refers to the study collection. A gap does not demonstrate that a medical question has no answer elsewhere. An execution error is distinct from a decision to abstain.

## Reporting problems

For a reproducible data error, provide the commit, question ID, DOI or page ID, and a concise description in the [issue tracker](https://github.com/SDM-TIB/CardioCite/issues). Omit restricted source material and personal data. For sensitive rights or privacy concerns, contact the responsible institution privately.
