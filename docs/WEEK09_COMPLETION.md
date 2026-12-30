# Week 9 completion · Local document search

**GO for local single-user passage search and citation inspection.** Use the [Windows guide](WEEK09_PRODUCT_GUIDE.md) or watch the [3:14 silent walkthrough](week09/walkthrough.webm). The interface shows ranked excerpts and does not generate answers.

[Verification and reproduction](WEEK09_RESULTS.md) · [Desktop workspace](week09/context.png) · [PDF viewer](week09/pdf.png) · [Mobile viewer](week09/mobile.png) · [Related-only example](week09/related.png) · [No-match state](week09/no-match.png)

## Delivered

The branch week-09-citation-first-search-mvp starts from Week 8 commit 3281cb2. The final interface change is ccc07bd, browser coverage is at a8e6601 and test evidence is at e59f8f3. The earlier research code, evaluation data, configurations, archives and Python lock were left intact.

| Area | Implementation |
|---|---|
| Collections and ingestion | [Library](../product/library.py), [upload validation](../product/files.py), [extraction](../product/extract.py), [index jobs](../product/jobs.py) |
| Ranking and provenance | [Search adapter](../product/search.py), [citation validation](../product/evidence.py), [offline parity](../product/parity.py) |
| Browser and storage boundary | [Local server](../product/server.py), [routes](../product/api.py), [React workspace](../product/frontend/src/main.tsx), [launcher](../scripts/start_product.ps1) |
| Tests | [Uploads](../tests/test_product_files.py), [workflow](../tests/test_product_workspace.py), [HTTP](../tests/test_product_http.py), [Chrome journey](../product/frontend/journey.mjs) |

One Python process serves the compiled React application and a same-origin API. The standard library server and existing Pydantic lock avoid a second Python dependency set. The browser posts one bounded binary request per file. Collection status doubles as job status. A single worker parses documents in time-limited subprocesses and prepares the existing validated NumPy index. Manifest updates use atomic replacement. Each collection owns its files, cached pages, vectors and saved excerpts.

All 230 tests passed. Stable CLI parity passed on 353/353 cases. A three-source warm local HTTP test measured 37.09 ms p95. Before the final stale-bookmark control was added, the browser walkthrough captured collection creation, upload, filtered search, source inspection, copying, bookmarking and export. The extended journey subsequently verified duplicate handling and stale removal.

## Decisions and outstanding work

- **Extractive QA stays disabled.** Week 8 answered zero of 190 supported comparison questions despite perfect performance on its narrow development set. See the [original findings](WEEK08_COMPLETION.md). Do not promote either experimental reader.
- **Independent validation remains blocked.** The last [recorded status](../data/eval/week08_external_status.json) lists no custodian, reviewers, adjudicator or deadlines and 0/303 signed reviews. The owner should recruit independent people and share roles and dates only. Keep all private questions and labels with the custodian. No private evaluation was attempted.
- **Generation remains blocked.** This release has no generator, local LLM dependency or live claim evaluation.
- **Public deployment is out of scope.** Storage is unencrypted. No human pilot or security audit has been completed. A useful next step is a three-to-five-person usability pilot measuring how often users locate, inspect and export the intended passage and recognize related-only results.
