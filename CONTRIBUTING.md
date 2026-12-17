# Contributing to CardioCite

Thank you for helping improve CardioCite. The [maintenance plan](MAINTENANCE.md) describes roles, corrections and versioning in full.

## Report a problem

Open an [issue](https://github.com/SDM-TIB/CardioCite/issues) with the commit, the affected question or page ID and a minimal example. For a disputed reference, give the DOI, edition and page number. Never include patient information, credentials or restricted source files.

## Propose a change

1. Fork the repository and create a branch from `main`.
2. Keep each pull request focused on one change. Explain whether it alters a reference, a split, a score or only documentation.
3. Install the replay dependencies with `python3 -m pip install -r requirements-replay.txt` and run `make check-release` from the repository root. For OCR changes, also run the [open example replay](examples/euae049/merge/).
4. Changes to gold answers need qualified clinical review, as described in the [maintenance plan](MAINTENANCE.md#corrections-and-versioning).

Code contributions are licensed under [Apache 2.0](LICENSE). Benchmark data contributions are licensed under [CC BY 4.0](LICENSE-DATA).
