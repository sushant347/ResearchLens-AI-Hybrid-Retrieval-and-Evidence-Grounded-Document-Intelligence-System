# ResearchLens AI · From retrieval experiments to local evidence search

The product helps a reader find related passages, check originals and retain source locations. Its strongest evidence concerns retrieval. A system that can find a document can still misinterpret what it proves.

## How the design evolved

- Weeks 1–2 built local embedding search, document ingestion, OCR, chunking and persistent indexes. Page boundaries and offsets made it possible to check a result against its source.
- Weeks 3–4 evaluated lexical and dense retrieval, their combination and evidence gating. The stable path ranks with BM25 and applies a cosine cutoff of 0.375 to the retrieved set. The score does not estimate truth. [Week 4 decisions](WEEK04_COMPLETION.md)
- Weeks 5–7 investigated extraction, structural context, links between passages, hierarchy and reader agreement. The Week 7 reader covered 167 of 190 supported cases in the later comparison, but accepted 22 of 163 unsupported ones. [Week 5](WEEK05_COMPLETION.md) · [Week 6](WEEK06_COMPLETION.md) · [Week 7](WEEK07_COMPLETION.md)
- Week 8 tested stricter verification. E5 covered 30/30 development positives and accepted 0/30 development negatives. On the broader comparison it abstained on every case, including all 190 supported requests. Supplying labelled evidence did not rescue it. [Failure analysis](WEEK08_FAILURE_ANALYSIS.md)
- Weeks 9–10 shipped a single-user local explorer with source filters, PDF preview, evidence export, restart recovery and portable backups. [Product guide](WEEK09_PRODUCT_GUIDE.md) · [Recovery and limits](LOCAL_BETA_GUIDE.md)

## What the results support

Across seven previously exposed suites, the top three BM25 passages contained the complete labelled evidence for 184/190 supported requests (96.8%). After gating, 166/190 remained (87.4%). Related passages also appeared for 138/163 unsupported requests. This is why the interface leaves interpretation to the reader. [Matched comparison](WEEK08_RESULTS.md) · [Parity rerun](week11/parity-after.json)

The independent study still needs separate custody, review and adjudication. The [Week 7 handoff](WEEK07_HANDOFF.md) has no subsequent reviewer sign-off recorded here (0/303 exposed rows). Keep protected questions private. Extractive QA remains a no-go and generation remains blocked. No participant satisfaction or task success claim is available.
