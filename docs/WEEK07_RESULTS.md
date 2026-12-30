# Week 7 results

## Two-reader follow-up

The [frozen experiment](WEEK07_READER_REPLAY.md) ran on 353 rows. The original column uses the same questions and corpus as the candidate. Week 4 original includes only test cases because its development split informed selection. Cited coverage requires every labelled source, page and phrase. The oracle supplies matching chunks for supported questions. The last column measures wall time per normal query including both readers when invoked, excluding index construction and oracle work.

| Set | Original | Candidate | Candidate oracle | Unsupported accepted | Median ms |
|---|---:|---:|---:|---:|---:|
| Week 4 test | 16/18 | 16/18 | 16/18 | 0/12 | 112 |
| Paraphrase | 6/10 | 7/10 | 8/10 | 1/6 | 529 |
| Week 4 confirmation | 11/12 | 12/12 | 12/12 | 1/12 | 200 |
| Historical | 3/20 | 3/20 | 3/20 | 0/3 | 864 |
| Week 5 exposed | 60/60 | 60/60 | 60/60 | 20/60 | 209 |
| Week 6 development | 39/40 | 39/40 | 39/40 | 0/40 | 86 |
| Week 7 development | 30/30 | 30/30 | 30/30 | 0/30 | 82 |

The two additional cited successes were watering frequency and a weight. The control accepted 0/163 unsupported questions. The candidate accepted 22/163. It returned a schedule for water volume, identified a depot manager for an unrelated archive and sometimes supplied colors for height. Historical q15 was accepted without the required evidence. The Week 5 exact score remained 44/60. Its 16 unit differences are included in the runner's insufficient count even though citations were present.

Historical coverage and oracle estimates were both 15% (Wilson 95% interval 5.2–36.0%). Paraphrase estimates were 70% (39.7–89.2%) and 80% (49.0–94.3%) respectively. Related templates and prior exposure limit interpretation. These runs do not justify changing the default.

## Original Week 7 study

**Extractive NO-GO. Independent validation and generation blocked.** The development gain did not carry over to the historical or paraphrase diagnostics. No blind score or independent claim rating exists.

[Raw runs and SHA-256 manifest](week07_runs.zip) · [Baseline and failure inventory](WEEK07_BASELINE.md) · [Protocol](WEEK07_PROTOCOL.md)

## Fresh development

Six synthetic families contributed five answerable and five unsupported questions each. Three use numeric tables and three use prose. These examples were authored during implementation. Repeated forms within and across families limit generalization. Both runs used the same 60 questions.

| Profile | Supported successes | Unsupported accepts | Supported rejections |
|---|---:|---:|---:|
| E0 stable gate | 24/30 | 21/30 | 6/30 |
| E1 Week 5 recovery | 3/30 | 0/30 | 27/30 |
| E2 Week 6 frozen | 3/30 | 0/30 | 27/30 |
| E3 grouped headers | 12/30 | 0/30 | 18/30 |
| E4 definitions and scope | 21/30 | 0/30 | 9/30 |
| E5 complete bundles | 30/30 | 0/30 | 0/30 |
| E6 gold-chunk oracle | 30/30 | 0/30 | 0/30 |

E0 measures acceptance with complete retrieved gold evidence. E1 checks cited phrase coverage. E2–E6 additionally require exact short answers for labelled development cases. Direct structural facts are deterministic and can succeed independently of QA confidence. The model still ran on the actual inputs. E6 reuses retrieval on unsupported rows. All six families achieved 5/5 in E5, yielding a 100% macro average. Wilson 95% intervals are 88.6–100% for 30/30 and 0–11.4% for 0/30 under an independence assumption. The small related families make these intervals optimistic. No independent paraphrase threshold can be assessed from this set.

All four settings met development safety and completeness criteria on both passes. E3 scored 13/30 at margin 3 and 12/30 at margin 6. E5 selection used mean run median stage time as the tie-break. The 120-character settings at margins 3 and 6 measured 83.33 and 83.23 ms. The 240-character settings measured 83.03 and 82.93 ms. These small differences are within ordinary runtime noise. Use the archived final-dev folder for the selected code and dev for the earlier pre-hardening run.

## Exposed regressions

| Set | Week 6 cited coverage | Week 7 cited coverage | Week 7 oracle | Unsupported accepts |
|---|---:|---:|---:|---:|
| Week 4 combined | 32/36 | 32/36 | 32/36 | 0/24 |
| Week 4 paraphrase | 6/10 | 6/10 | 7/10 | 0/6 |
| Week 4 confirmation | 11/12 | 11/12 | 11/12 | 0/12 |
| Historical | 3/20 | 3/20 | 3/20 | 0/3 |
| Week 5 exposed | 60/60 | 60/60 | 60/60 | 0/60 |
| Week 6 development | 40/40 | 39/40 | 39/40 | 0/40 |

The historical oracle reached 15% (Wilson 5.2–36.0%) against 18/20 required. The paraphrase oracle reached 70% (39.7–89.2%) against 9/10 required. Historical citations recovered the same q13, q16 and q32 as the audited baseline. For q16 the evaluator normalizes artificial PDF header separators. Seventeen historical cases remain rejected. The trainee query still missed retrieval. See the [case diagnoses](WEEK07_BASELINE.md).

Week 5 strict answer agreement stayed 44/60. Sixteen emitted answers preserved the currency unit omitted from the bare numeric labels. Cited evidence was present in all 60. Week 6 case v6-45 lost acceptance because its operands come from Storage and Drying sections without both scopes in the question. The candidate returned SCOPE_MISMATCH. The experimental Week 6 CLI still demonstrates the 12 C calculation. Independent reviewers should decide whether those scopes are comparable.

## CPU measurements

The pinned deepset/minilm-uncased-squad2 revision is 934656cdda79824eabf503ed56e15c01ddbdbe3f. Embedding revision is 1110a243fdf4706b3f48f1d95db1a4f5529b4d41. The frozen profile includes tokenizer, weight and code hashes. Local CPU runs used four threads and a 256-token QA budget.

A separate resident benchmark measured 15.49 seconds for cached QA initialization, 0.62 seconds for corpus and index preparation, then 131.16 ms for the first query. Two passes over 60 questions measured 85.07 ms median and 165.43 ms p95 from BM25 search through JSON serialization. The regression process peaked at 736.5 MiB working set using Windows GetProcessMemoryInfo. Historical structure preparation took 26.01 seconds and the median candidate stage sum was 605.80 ms.

The selected development stage sums were 81.16/175.86 ms and 84.70/172.68 ms at p50/p95. Whole development passes with controls and shared inference took 22.12 and 21.26 seconds. Stage sums exclude index creation, other controls and output.
