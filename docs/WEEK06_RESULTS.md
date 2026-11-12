# Week 6 results

## Follow-up scoring checks

The [legacy scorer](../score_week06.py) now rejects missing, duplicate and unknown predictions, incomplete splits and changed question metadata. It creates each report exclusively to preserve prior review work. The original predictions and archived scores remain the reference.

The expanded summary reports `coverage` for required source phrases, `exact_labels` for the number of supported examples with short-answer labels, and separate ID lists for `answer_mismatch` and `evidence_missing`. The older `insufficient` field still combines both failure types for comparability. The archived Week 5 replay has 60/60 covered, 44/60 exact, 16 answer mismatches and zero accepted cases with missing source evidence. Unit-sensitive comparisons retain the currency suffix.

Reproduce from the repository root with the locked environment using `python -m pytest -q tests/test_legacy_rescore.py`. The test reads the archived ZIP directly. The follow-up uses retrospective November 9–12 author dates with actual Git committer timestamps.

**NO-GO for extractive promotion. Generation blocked.** The candidate performed well on small, structured development fixtures. Historical and paraphrase oracle scores missed both mandatory targets. No blind test or independent human scoring took place.

[19 archived run files with SHA-256 checksums](week06_runs.zip) · [Frozen profile](../configs/week06_frozen.json) · [Diagnostic inventory](WEEK06_FAILURE_ANALYSIS.md)

## Development

The 80 questions have 40 supported and 40 unsupported labels across six tabular and two narrative families. The implementation agent wrote these examples. Each family contributed five answerable and five unsupported questions. Several families share templates. E0 measures retrieval plus a threshold. E1–E3 measure cited phrase coverage. E4–E7 require both phrase coverage and exact short-answer agreement. These different scoring contracts limit direct comparisons.

| Profile | Supported successes / 40 | Unsupported accepts / 40 |
|---|---:|---:|
| E0 BM25 and cosine 0.375 | 40 | 34 |
| E1 Week 5 original | 8 | 0 |
| E2 Week 5 recovery | 10 | 0 |
| E3 Expanded recovery | 10 | 0 |
| E4 Typed facts | 27 | 0 |
| E5 Two-slot composition | 40 | 0 |
| E6 Oracle | 40 | 0 |
| E7 Structural top three for cells | 40 | 0 |

E5 returned 40/40 complete exact answers (Wilson 95% interval 91.2–100%), including 13/13 supported paraphrases (77.2–100%). Zero unsupported acceptances, zero rejections of supported cases and zero insufficient acceptances each have an interval of 0–8.8%. Every family scored 5/5 supported, so the unweighted family mean was 100%. Template correlation reduces the precision implied by these intervals. These questions include only one cross-document subtraction. Section and row matching are explicit, and expansion alone showed no improvement.

Both margins passed twice. Margin 6 won the measured latency tie-break by approximately 0.08 ms across run medians. This difference is within normal timing noise. Commit 83c1742 froze code from ebaa455 and the selection before exposed regression runs.

## Exposed regression results

| Set | Week 5 coverage | Week 6 coverage | Week 6 oracle | Unsupported accepts |
|---|---:|---:|---:|---:|
| Week 4 combined | 32/36 | 32/36 | 32/36 | 0/24 |
| Week 4 paraphrase | 6/10 | 6/10 | 7/10 | 0/6 |
| Week 4 confirmation | 11/12 | 11/12 | 11/12 | 0/12 |
| Historical, audited headers | 1/20 | 3/20 | 3/20 | 0/3 |
| Week 5 exposed | 60/60 | 60/60 | 60/60 | 0/60 |

Coverage requires all labelled phrases within cited evidence. It is a proxy. The older sets lack consistent standalone answer labels. The original historical scorer counted 2/20 and flagged one incomplete acceptance. The transposed PDF table in q16 has synthetic pipe separators between header cells. Removing those separators for phrase matching recovers the third cited answer. Both scores are archived. The post-run [rescoring tool](../score_week06.py) reads saved predictions without changing inference. The additional recovered rows were q13 and q16. The audited historical rate is 15% (5.2–36.0%) against 90%. Paraphrase oracle coverage was 70% (39.7–89.2%). Seventeen historical questions still abstained. Recovery replay also reproduced 30/30 original Week 5 development answers.

Week 5 exact answer agreement was 44/60 (61.0–82.9%). In all 16 mismatches the model included the supported currency unit while the reference used a bare number. Four of these were multipart responses, checked again by joining the reference list in order. Reported exact agreement retains the strict unit-sensitive comparison. There were zero unsupported acceptances (upper Wilson bound 6.0%). Human review remains outstanding.

## Runtime and scope

Windows CPU with four intra-op threads and pinned deepset MiniLM SQuAD2 revision 934656cdda79824eabf503ed56e15c01ddbdbe3f. The selected development runs measured the following times in milliseconds.

| Stage | First p50 / p95 | Repeat p50 / p95 |
|---|---:|---:|
| Flat retrieval | 0.06 / 0.10 | 0.07 / 0.11 |
| Structural ranking and context | 0.27 / 0.41 | 0.26 / 0.38 |
| Verification | 1.19 / 2.55 | 1.06 / 2.85 |
| Candidate stage sum including QA | 106.52 / 211.78 | 104.01 / 208.67 |

Whole development passes took 15.09 and 14.81 seconds including controls and shared inference. Corpus preparation through the first query took 0.97 and 0.66 seconds. Cached model initialization took 21.60 seconds in development and 21.92 seconds in regression. The regression process peaked at 683 MiB working set. Historical setup through the first query took 33.13 seconds and median candidate stage sum was 839.56 ms. QA, indexing, trace serialization and concurrent testing affect timings. Stage sums exclude model loading, separate controls, oracle work and output.

The current system uses a bounded top three, up to 240 extra characters per side, and at most two structured operands. Conflict detection scans the sidecar and has no hard wall-clock cutoff. Full OCR grid recovery, unrestricted table layouts, independent adjudication, and blind validation remain open.
