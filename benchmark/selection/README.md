# Physician selection

[selection.csv](selection.csv) contains one row per reviewed BRINK pair, in review page order. Join either question ID to `question_id` in [test.csv](../test.csv) for the wording and reference answer.

The two correctness fields record the marks on the review form. The separate evaluation workbook lists 20 expert questions selected from the 31 pairs. Selection defines the study's Complex label for both wordings. The remaining 11 pairs receive Non-complex. A positive correctness mark alone does not determine selection. The [few-shot procedure](../../construction/complexity/) uses these expert examples.

The original files and free-text comments remain private. Authorized holders can verify the CSV locally with Python 3.12 from this directory. The script checks both file hashes before reading the form layout and workbook.

```sh
python -m pip install pymupdf==1.26.7 openpyxl==3.1.5
python export.py Medical-review-31answered.pdf ExpertEvaluation.xlsx
```

Append `--out reconstructed.csv` to create a new copy.
