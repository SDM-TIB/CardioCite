# CardioCite maintenance plan

The [Scientific Data Management group](https://www.tib.eu/en/research-development/research-groups-and-labs/scientific-data-management) at TIB – Leibniz Information Centre for Science and Technology hosts the [project repository](https://github.com/SDM-TIB/CardioCite) through SDM-TIB. Repository maintainers coordinate changes to the software, benchmark and documentation.

## Contacts and contributions

Use [CardioCite Issues](https://github.com/SDM-TIB/CardioCite/issues) for reproducibility questions and corrections. Include the commit, the affected question or page ID, and a minimal example. For a disputed reference, supply the DOI, edition and page number. Keep patient information, credentials and restricted source files out of public reports.

| Area | People |
|---|---|
| Benchmark, pipeline, harness and offline checks | [Steffan Wolter](https://github.com/SteffanWolter) |
| Physician evaluation data presentation and plotting | [Diya Panikkassery Sudheer Kumar](https://github.com/Diya-sudheer) |
| Repository setup | [Yashrajsinh Chudasama](https://github.com/yashrajchudasama26) |

For scientific enquiries, the [SDM staff directory](https://www.idas.uni-hannover.de/en/sdm/staff) lists Prof. Dr. Maria-Esther Vidal, Dr. Disha Purohit and Yashrajsinh Chudasama. Use the institutional contact details there for confidential rights or privacy concerns.

## Corrections and versioning

1. Reproduce the issue against the reported commit. Record the affected IDs and whether the change alters a reference, a split, a score or only the documentation.
2. Check disputed medical references against the cited edition and seek qualified clinical review before changing the gold answer. Keep unresolved cases identifiable. Preserve the original physician marks.
3. Submit the correction for review with a test or a documented verification step. Run `make check-release` from the repository root. For OCR changes, also run the [open example replay](examples/euae049/merge/).
4. Document changes and affected results in release notes. Keep the original evaluation tied to its original inputs. Publish any rescored results separately with the corrected input version.

The version scheme uses patch increments for compatible fixes, minor increments for compatible additions, and major increments for changes that break benchmark comparability or schema compatibility. Cite the exact Git commit alongside the version in [CITATION.cff](CITATION.cff).

## Availability

For each release, the plan is to tag the reviewed commit, verify a fresh checkout, and archive the distributable files and checksums on Zenodo. Add the version DOI to the citation metadata when assigned. Keep prior versions accessible for replication, subject to rights and privacy obligations.

The [offline checks](README.md#verify-the-release) and [open article](examples/euae049/) run independently of the hosted demo. Access to additional source documents remains subject to their [publication terms](provenance/rights.md).
