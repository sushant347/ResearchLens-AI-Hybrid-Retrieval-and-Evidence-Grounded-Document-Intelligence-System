# Week 11 regression log

## Saved citation could carry an incorrect locator

**High priority. Reproduced locally, fixed in 759c42e.** A readable saved record can hold the right quote and chunk ID with the wrong page number. The previous export checked the quote but accepted this inconsistent locator. The isolated test first failed with “DID NOT RAISE” on the changed page. This was a controlled data-integrity test. No participant incident occurred.

[Export](../product/evidence.py) now compares the saved page, physical or logical page convention and both character offsets with the active chunk after the existing revision, original and quote checks. It refuses inconsistent records with HTTP 409. Remove the stale entry and save a fresh search result. The change does not rewrite any saved data. The old Week 10 tag still has the original behavior.

[Regression](../tests/test_product_external_recovery.py) accepts an unchanged excerpt and rejects a shifted page, equal-length shifted range and wrong page convention. It passed, followed by 234 passing tests, a clean dependency check, full parity and a successful Chrome export. [Retest view](week11/export-after.png)

## Recovery and limits

- The first file-count probe copied the collection during indexing and received an indexing conflict. Repeating after readiness confirmed file 31 was refused and all 30 remained. The [recovery script](../scripts/week11_recovery.py) uses temporary copies. Run it after all trial jobs finish.
- On a five-document copy, stopping a queued refresh restored the previous ranked results. Replacing one byte of an original without changing its length blocked search and export. The browser also recovered after stopping a refresh. Cancellation waits for safe checkpoints and can be delayed by an active parser or embedding call.
- [Automated recovery tests](../tests/test_product_recovery.py) covered interrupted restart, altered source bytes, modified quotes, unexpected archive paths, duplicate destination names and existing backup paths. The five-document offline replay also verified all five source IDs and hashes, a new collection ID, cached restart, active revision, saved passage and physical PDF page 33.
- [Limit probes](week11/limits.json) rejected 12 MiB plus one byte, 11 low-text pages and a 101-page PDF. A simulated parser timeout exercised error handling. No real 90-second timeout was observed.

No additional behavior change was indicated by these checks. Cross-device and usability risks remain unmeasured.
