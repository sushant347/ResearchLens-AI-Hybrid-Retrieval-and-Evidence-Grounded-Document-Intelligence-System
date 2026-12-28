# December reliability review

**Work and verification date — December 30, 2026, Nepal time.** The 38 commits in this review use 24 retrospectively assigned Git author dates, December 2–13, 16–21 and 23–28. The committer dates reflect actual creation. The author dates group the changes and do not represent separate work sessions or GitHub pushes. Earlier history was kept intact.

## What changed

| Area | Improvement |
|---|---|
| Weeks 1–2 | Validate PDF page bounds and logical page numbers. Test cleaned Unicode offsets, overlap and native text recovery when OCR fails. |
| Weeks 3–4 | Test ranking ties, filter combinations, excluded candidates and the exact 0.375 gate boundary. |
| Week 5 | Check normalized family, question and identifier overlap between splits. Test incomplete multipart matches. |
| Weeks 6–8 | Locate 137 evidence phrases in their original extracted pages. Recompute reader outcomes, verify abstentions and reject duplicate archive keys. |
| Weeks 9–10 | Isolate ambiguous saved metadata and reject non-integer or repeated backup versions. Test collection separation, export order, cancellation and unchanged originals after failed restore. |
| Week 11 | Verify source bytes before loading the model. Keep preview, index overlap, restore and metric checks active under optimized Python. |

## Verification

The full suite passed 307 tests. The dependency check, frontend type check and production build passed. The [combined offline audit](CROSS_WEEK_CHECKS.md) checked 585 fixture rows, 87 archive entries and 420 historical search timings. It compared the saved parity reports against the seven archived suites. No retrieval profile or frozen research data changed.

The separate [initial](december/initial.json) and [restart](december/restart.json) trials ran with Python optimization enabled. Both used the original five source hashes, 84 pages and 740 passages. Each completed 30 timed HTTP searches after five warm-ups with zero errors. Warm p95 was 25.31 ms initially and 22.27 ms after restart. Both PDF previews succeeded. Local restore took 41.22 seconds and preserved the bookmark. The restart reused the index. Other checks ran concurrently, so these observations do not establish a performance improvement.

Second-machine portability and participant usability remain unmeasured. The [external checklist](WEEK11_EXTERNAL_SETUP.md) and [pilot protocol](WEEK11_PILOT_PROTOCOL.md) remain available.
