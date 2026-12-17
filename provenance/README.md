# Cited documents

[documents.csv](documents.csv) maps the page identifiers in the [benchmark](../benchmark/) and [final answers](../traces/) to bibliographic records. The development references cover 13 documents and the test references cover eight. The answer files cite two additional documents. This inventory covers the cited subset only. The [open example](../examples/euae049/) includes one article and its derivatives under CC BY 4.0.

## Find a page

1. Split a page identifier at `_p`. The first part identifies the corpus document by its SHA-256 digest (`doc_id`). The suffix counts pages from one, independently of printed page numbers.
2. Follow `doi_url` and obtain an authorized copy of the cited work. Compare its file digest with `source_sha256`. The same DOI can resolve to different PDF versions. A digest mismatch requires manual verification of the edition and page alignment.
3. For a matching source file, the original PDF page is `source_page_start + suffix − 1`. Both source endpoints are inclusive. The corpus document digest can differ from the source digest when a combined PDF was split.

For example, test question 32 cites the document beginning `d4b7ad6d` at `_p0089`. Its source starts on page 1, so the corresponding [publication](https://doi.org/10.1016/j.jacc.2017.10.054) is referenced at PDF page 89 in the matching source file.

Run `python3 provenance/check.py` from the repository root to verify identifier coverage, document ranges and page bounds offline. The check does not evaluate whether a page supports a claim.

## Rights and reuse

The `license_notice` field records article-level notices observed in the study copies. `NOASSERTION` means that no specific public reuse license was established in this audit. Consult the rights holder before redistributing any source material. Check separate credits for figures, tables and third-party material.

- The [2023 remote device clinic consensus statement](https://doi.org/10.1016/j.hrthm.2023.03.1525) carries [CC BY-NC-ND 4.0](https://creativecommons.org/licenses/by-nc-nd/4.0/).
- The [2024 electrical storm consensus statement](https://doi.org/10.1093/europace/euae049) carries [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

These notices apply to their respective publications. The [repository data notice](../LICENSE-DATA) addresses the benchmark and responses. For use of ESC content in applications, consult the [ESC guidelines licensing information](https://www.escardio.org/guidelines/clinical-practice-guidelines/esc-guidelines-licensing-for-ai-llms-and-cds-tools/).

See the [edition-by-edition rights review](rights.md) for publication links, terms and scope.
