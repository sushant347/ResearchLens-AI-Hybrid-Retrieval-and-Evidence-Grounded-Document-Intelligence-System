# Archived 24-day plan · cancelled

The December 30–January 22 schedule was cancelled on December 30, 2026. This table records the original proposals. See the [December reliability report](DECEMBER_RELIABILITY.md) for completed work and the Git date convention. No January sessions were scheduled after cancellation.

| Day | Local date | Focus |
|---|---|---|
| 1 | Dec 30 | Resume interrupted benchmark downloads and validate cached files offline |
| 2 | Dec 31 | Check benchmark source hashes before expensive model loading |
| 3 | Jan 1 | Check Week 1 fixture references against actual document page counts |
| 4 | Jan 2 | Verify Week 2 cleaned text offsets on Unicode and mixed line endings |
| 5 | Jan 3 | Test empty pages and missing OCR in mixed documents |
| 6 | Jan 4 | Test Week 3 ranking ties under source and page filters |
| 7 | Jan 5 | Exercise cosine threshold boundaries and empty candidate lists |
| 8 | Jan 6 | Detect Week 4 configuration drift between CLI and product |
| 9 | Jan 7 | Check Week 5 split isolation and repeated identifiers |
| 10 | Jan 8 | Test incomplete evidence scoring on multipart questions |
| 11 | Jan 9 | Verify Week 6 table citations retain row and column context |
| 12 | Jan 10 | Check cross-page references for missing or ambiguous targets |
| 13 | Jan 11 | Reconcile Week 7 reader agreement counts against archived rows |
| 14 | Jan 12 | Test handling of absent independent review evidence |
| 15 | Jan 13 | Recompute Week 8 abstention and unsupported counts from decisions |
| 16 | Jan 14 | Detect inconsistent archive inventories and repeated manifest keys |
| 17 | Jan 15 | Test isolation of similarly named sources across collections |
| 18 | Jan 16 | Verify keyboard focus after failed preview and recovery |
| 19 | Jan 17 | Test export ordering and duplicate selections |
| 20 | Jan 18 | Exercise cancellation at a parser boundary without timing races |
| 21 | Jan 19 | Verify failed restore leaves existing collections unchanged |
| 22 | Jan 20 | Test stale citation handling after restart and source replacement |
| 23 | Jan 21 | Improve diagnostics for incomplete benchmark runs and invalid timing samples |
| 24 | Jan 22 | Recheck documented commands, run release tests and publish the verified results and outstanding risks |

Use real commit times and group changes by purpose. Run targeted tests for each change. Use the [cross-week guide](CROSS_WEEK_CHECKS.md) for comparison and the [release checklist](WEEK11_PLAN.md) for final validation. Keep external testing and human feedback pending until directly observed.
