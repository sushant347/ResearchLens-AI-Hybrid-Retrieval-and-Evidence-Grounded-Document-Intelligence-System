# Week 11 completion report

**Developer-tested local passage search passed. External installation, portability and usability remain blocked.** One Windows laptop, zero second-machine runs and zero participant sessions. The Week 10 tag remains at c8fb392. The integrated main branch includes the Week 11 citation fix and [cross-week checks](CROSS_WEEK_CHECKS.md).

## What passed

| Check | Baseline at c8fb392 | After citation fix at 759c42e |
|---|---|---|
| Python tests | 233 passed in 43.92 s | 234 passed in 40.04 s |
| Dependency checks, TypeScript and production build | Passed | Passed |
| Chrome desktop and mobile journey | Passed, upload to ready 14.239 s | Passed, upload to ready 18.317 s |
| Stable comparison | [353 matched](week11/parity.json) | [353 matched](week11/parity-after.json) |

Both browser runs used separate empty roots and checked loopback page requests. The expected duplicate upload produced a 409. Times are individual observations. The [citation correction](WEEK11_ISSUES_AND_FIXES.md) rejects inconsistent saved page numbers, page types or offsets. No ranking code, model, research inputs or thresholds changed.

[Long-document trials](WEEK11_CORPUS_BENCHMARK.md) covered 5, 15 and 30 files with 740, 1,439 and 1,895 passages. All 180 timed requests succeeded. Initial warm p95 was 41.85, 46.16 and 41.26 ms respectively. All three local backups rebuilt and retained the saved evidence. A separate offline replay checked the five-file transfer candidate. This does not establish cross-machine portability.

## Demonstration

[Create a collection](week11/collection.png), search for the Echo pump owner, [inspect the PDF](week11/pdf.png) and [save the citation](week11/export-after.png). Then ask who painted the Lumen relay. The [returned text](week11/related.png) establishes ownership only. An [empty result](week11/no-match.png) also leaves uncertainty.

## What remains

1. **Second computer owner** — approve and perform the [Windows installation and offline restore](WEEK11_EXTERNAL_SETUP.md). Use the source ZIP built from 53df01f with SHA-256 `2FCB645C2C719A451D9F85B8A9574498289C96643700C317A3D43D9F4A8CCD5D`. The separate local backup contains source material and stays outside Git.
2. **Facilitator** — recruit 3–5 consenting non-developers and run the [eight tasks](WEEK11_PILOT_PROTOCOL.md). Report completion, assistance, timing, comprehension and critical errors. [No pilot data yet](WEEK11_PILOT_RESULTS.md). Pause feature expansion pending real feedback.
3. **Research owner** — assign independent custody, review and adjudication. No new sign-offs are recorded. Independent QA is blocked, extractive QA remains a no-go and generation stays disabled. Public deployment is outside scope.

[Reproduction steps](WEEK11_PLAN.md) · [Research summary](RESEARCHLENS_RESEARCH_SUMMARY.md) · [Local data handling](LOCAL_PRIVACY_BOUNDARIES.md)
