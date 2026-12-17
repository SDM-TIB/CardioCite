# Final responses by experiment

Join [Qwen4](qwen4.jsonl), [Astra](astra.jsonl), [Inkling 2 Mini](inkling.jsonl) and [LFM3-VL-2B](lfm3.jsonl) to [test.csv](../benchmark/test.csv) by `question_id`. The Qwen4 and Astra files contain two distinct experiments. Filter by `experiment` before scoring. The Inkling and LFM3 files contain only `answer_correctness`; LFM3 rows with `status` `error` hold the unparseable response as a single claim without pages.

| Experiment | Questions per model | Source |
|---|---:|---|
| answer_correctness | 92 | Exact responses used in the [workbook](../visualisation/answer_correctness/AnswerCorrectness.xlsx), CardioCite sheet. `source_row` counts the header as row 1. Astra used high reasoning effort. |
| abstention | 20 | Evidence-gap subset from the separate full-test evaluation. Astra used low effort. These rows have no workbook score. Qwen4 has 19 abstentions and one execution error. |

The ordered claim texts joined with a single space reproduce the corresponding answer cell. To limit duplication of source wording, a claim with a matching sequence of 12 or more words in the OCR is represented by null text, its length in Unicode characters and its UTF-8 SHA-256 digest. This conservative screening rule is a heuristic, not a copyright threshold. The [replay script](../evaluation/replay.py) checks these spans against the existing workbook without exporting source documents. Page identifiers come from the original generation records. `answered` records generation status only. See [evaluation](../evaluation/) for correctness and limitations. Do not combine the two experiments into a single-run accuracy.
