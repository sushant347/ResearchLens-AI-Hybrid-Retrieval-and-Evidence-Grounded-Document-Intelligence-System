# Week 10 · Local engineering beta

**GO for developer-tested local passage search on the documented setup.** Human usability validation remains blocked. No public deployment is included.

Branch `week-10-local-beta-validation` starts at 455cabb. The tested code revision is 64ca1d2. The release snapshot is identified by `v0.2.0-local-beta`.

[Start and restore](LOCAL_BETA_GUIDE.md) · [Performance and regression results](WEEK10_RESULTS.md) · [Pilot status](WEEK10_PILOT_RESULTS.md) · [Privacy](LOCAL_PRIVACY_BOUNDARIES.md)

## Changes and evidence

- A single unreadable manifest could stop startup. [Manifest validation](../product/manifest.py) now isolates the affected collection without modifying its originals.
- [Indexing](../product/jobs.py) supports cancellation at safe boundaries. The browser can continue searching the prior validated snapshot after a cancelled refresh. Changed originals invalidate this fallback. Restart resumes interrupted jobs.
- [Portable archives](../product/backup.py) preserve document IDs and saved evidence, rebuild vectors in staging and reject changed sources, forged quotes, unexpected paths and extra index files. A Windows hard-link permission failure led to an atomic rename that refuses an existing destination. Recovery tests passed.
- The [launcher](../scripts/start_product.ps1) checks prerequisites and explains missing model, storage, port and build problems. The [interface](../product/frontend/src/main.tsx) clarifies partial searches and unencrypted storage. [Browser tests](../product/frontend/journey.mjs) exercise keyboard context navigation, cancellation and request destinations.
- 233 Python tests, dependency checks, production build, Chrome workflow and 353/353 stable search comparisons passed. Warm p95 was under 30 ms for all four initial fixture sets. The 30-file collection had only 30 chunks. The laptop's isolated installation succeeded. A separate machine remains untested.

## Earlier weeks

Weeks 1–3 supply ingestion, OCR and ranking. Week 4 supplies the stable gate. Weeks 5–7 contribute retrieval fixtures and evidence regressions. Week 8 preserves the failed verifier and archive checks. Week 9 supplies the browser workflow hardened here. Earlier frozen artifacts remain intact. The QA verifier rejected every supported Week 8 regression and remains disabled. Independent QA is blocked with no confirmed custodian, reviewers or adjudicator and 0/303 documented sign-offs. No private labels were accessed. Generation remains blocked pending real inference and claim review.

The next evidence needed is a consented human pilot, especially recognition of related-only results, plus larger long-form collections on another machine. Local storage and backups remain unencrypted. Parser timeouts do not provide OS isolation.
