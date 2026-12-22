# ResearchLens AI · Week 4 stabilization report

**Release status: partially complete. Week 5 readiness: no-go.**

The stabilization work addresses the unsafe citation checks, invalid configuration, missing provenance and model pinning identified in the [original Week 4 audit](WEEK04_COMPLETION.md). A stable BM25/Week 3 cosine-gated search profile is the default. The improved verifier, hybrid retrieval, routing and reranking remain experimental.

The stabilization branch starts at `7651b9f` (the published Week 4 integration and audit) and includes the final code milestone `22aefc3`. Earlier Week 1–3 code, benchmark data and dependency locks were preserved. The original Week 4 reference results remain in [RESULTS_WEEK04.md](../data/eval/RESULTS_WEEK04.md).

## 1. Root causes and fixes

| Finding | Implemented change |
|---|---|
| The old verifier combined lexical matches across whole chunks and permitted high relevance to stand in for a requested fact. | [evidence.py](../rag/v4/evidence.py) uses normalized relation aliases, explicit requested content slots, named entities and identifiers, typed values, limited adjacent-sentence context, conflict handling, and cited source spans for each required part. Yes/no answers compare a matching proposition and its actual quantity or polarity. |
| The old citation check accepted a shared number or a valid ID as support for unrelated claims. | [citations.py](../rag/v4/citations.py) checks each sentence against every cited passage using conservative normalized factual spans, including negation, signed quantities and units. Invalid or unsupported generated claims fall back to cited extractive evidence or abstention. |
| Invalid thresholds and combinations passed construction, and the experimental gate was enabled by default. | [contracts.py](../rag/v4/contracts.py) validates finite values, ranges, candidate counts, mode, gate profile and immutable model revision. [Stable settings](../configs/week04.json) use BM25 and the historical 0.375 cosine cutoff. [Experimental settings](../configs/week04_experimental.json) expose the newer verifier. |
| Reranker revision was unpinned, and truncation detection remained unused. | [reranker.py](../rag/v4/reranker.py) pins the actual cached CPU model revision and measures loading. [pipeline.py](../rag/v4/pipeline.py) records candidate ranks, union, fusion order, evidence IDs, timing, input truncation and retrieval-order fallback. |
| Router lacked observable features, and evaluator discarded important diagnostic fields. | [query_analysis.py](../rag/v4/query_analysis.py) extracts identifier, quote, numeric, date, unit, question-type, multipart and lexical-overlap signals. [evaluate_v4.py](../evaluate_v4.py) retains the ranking trace, candidate/union/fused recall, stage classifications, grounded acceptance and insufficient-evidence acceptance, timing, config and dataset/corpus hashes. |
| The original benchmark lacked independent new document families and richer labels. | [benchmark.py](../rag/v4/benchmark.py) validates IDs, splits, metadata and source/page/phrase labels and detects split leakage and near-duplicate warnings. A separate [24-question confirmatory dataset](../data/eval/week04_confirmatory.json) with six [new fixtures](../data/week04_confirmatory/) adds category, family, stable evidence IDs and unsupported explanations. |

The verifier is deliberately conservative and uses an explicit, limited synonym vocabulary. It can reject valid paraphrases when the required relation is expressed differently or evidence needs broader context. Generated-claim validation is likewise a conservative surface-equivalence check. It is designed to fall back on uncertainty and has limited general semantic coverage.

## 2. Baseline and experiments

The starting regression run passed all 76 tests and `pip check`. The existing audit artifacts and the additional offline development replay were retained. The baseline development BM25 run produced 1 unsupported acceptance out of 12 and 4 answerable rejections out of 18. The original Week 3 and Week 4 real-model audit measurements are preserved in the earlier report.

Development selection used only the original 30 development questions. Candidate depth/constant were evaluated at 5/10/20/30 and 5/10/30/60, followed by sparse weights 0.7, 0.8 and 1.0. Recall and rank quality tied at the synthetic ceiling. The resulting [frozen development configuration](../configs/week04_stabilized_selection.json) is depth 5, constant 5, equal weights, top-k 3 and support threshold 1.0. No parameters were selected from the held-out results. The historical regression used its original depth 10 and constant 10 to preserve comparability.

### Gate before/after

These measurements use the original audit as the before baseline and the actual stabilized real-model replay as the after baseline. The last two rows use the existing diagnostic and historical sets, which are exposed data.

| Dataset | Prior false accepts | Stabilized false accepts | Prior false rejects | Stabilized false rejects | Grounded acceptance |
|---|---:|---:|---:|---:|---:|
| Development (18 answerable, 12 unsupported) | 1/12 | 0/12 | 4/18 | 1/18 | 17/18 |
| Held-out (18 answerable, 12 unsupported) | 2/12 | 0/12 | 2/18 | 4/18 | 14/18 |
| Paraphrase diagnostic (10 answerable, 6 unsupported) | 0/6 | 0/6 | 10/10 | 9/10 | 1/10 |
| Historical Week 2/3 (20 answerable, 3 unsupported) | 0/3 | 0/3 | 19/20 | 19/20 | 1/20 |
| New confirmatory (12 answerable, 12 unsupported) | — | 0/12 | — | 1/12 | 11/12 |

The selected hybrid configuration produced zero insufficient-evidence acceptances on answerable questions in these runs. Grounded acceptance requires all gold evidence phrases within the retained source spans. This is a reproducible proxy with labelled evidence rather than independent human answer correctness.

The new confirmatory run was made after the selected configuration and 24 question labels were committed. All six documents differ from the original Week 4 development corpus. The 12 supported cases and 12 unsupported cases were written and reviewed by the implementation agent, with no separate human annotator. The initial outcome was 91.7% grounded acceptance and zero observed unsupported acceptances. The small sample and ceiling retrieval limit general conclusions.

### Real-model retrieval comparison

| Profile | Original held-out Recall@3 | New confirmatory Recall@3 | Paraphrase Recall@3 | Historical Recall@3 |
|---|---:|---:|---:|---:|
| BM25 | 1.000 | 1.000 | .900 | .800 |
| Dense | 1.000 | 1.000 | 1.000 | .625 |
| Equal RRF | 1.000 | 1.000 | 1.000 | .650 |
| Weighted RRF 0.7 | 1.000 | 1.000 | 1.000 | .675 |
| Weighted RRF 0.8 | 1.000 | 1.000 | .900 | .775 |
| BM25 + cross-encoder | 1.000 | 1.000 | 1.000 | .725 |
| RRF + cross-encoder | 1.000 | 1.000 | 1.000 | .725 |
| Routed | 1.000 | 1.000 | 1.000 | .725 |

The original held-out and confirmatory retrieval sets reached the ceiling for all modes. On the historical set, BM25 remained best (.850 Hit@3, .800 Recall@3, .683 MRR@3). Reranking raised paraphrase MRR@3 from .800 for BM25 to 1.000, while the new verifier still rejected nine of ten answerable paraphrase cases. The default profile therefore remains BM25 with the verified earlier cosine gate.

### Diagnostic examples

- The historical retrieval profile's failure is concentrated in verification. The strict verifier retained just one of 20 answerable questions even though BM25 retrieved .800 of the required evidence.
- In the original held-out set, wording such as the duration of safety training, guest admission and public viewing schedules remained false rejections. These indicate insufficient answer-type and relation coverage.
- In the exposed paraphrase diagnostic, asking for the loan period, the skipper and fare, or telescope mirror size demonstrated limits in synonym and multipart analysis.
- The first confirmatory run rejected the valid Alder depot locker-count question because the source inserted a modifier between the value and the requested noun. The contradictory Willow cabinet record was rejected. The Birch yes/no and explicit negative examples were among the intended safety checks.

### Ten-query routing review (development only)

The route weights below were observed from the saved E8 trace. Every first result was the associated source page. For the supported cases either route achieved the same Recall@3. Unsupported cases were correctly rejected in both profiles.

| Development question | Route / sparse weight | First evidence | Outcome |
|---|---|---|---|
| Juniper room visitors | lexical overlap / .7 | library.txt, p1 | supported |
| Juniper opening time | default / .5 | library.txt, p1 | supported |
| Juniper archive manager | lexical overlap / .7 | library.txt, p1 | supported |
| Archive volumes and manager | multipart / .5 | library.txt, p1 | supported |
| Juniper scanner price | lexical overlap / .7 | library.txt, p1 | rejected |
| GH-7 tomato count | identifier / .8 | greenhouse.txt, p1 | supported |
| GH-7 grows 100 tomatoes? | identifier / .8 | greenhouse.txt, p1 | supported with actual evidence |
| GH-7 sensor installer | identifier / .8 | greenhouse.txt, p1 | rejected |
| Consultation fee | lexical overlap / .7 | clinic.txt, p1 | supported |
| Generator tester | lexical overlap / .7 | clinic.txt, p1 | rejected |

No route improved development recall above the fixed BM25 ceiling. Routing remains optional.

## 3. Reproducibility and latency

- Windows x64, Python 3.12.10, CPU embeddings and reranking, four intra-op threads. Package locks are retained in the project. The original MiniLM revision is `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`, and the CPU cross-encoder is `cross-encoder/ms-marco-MiniLM-L-6-v2` at `233902d25c440f23af6f7d6e94d2946bac0bee0a`.
- The primary benchmark SHA-256 is `df5ec0cb0c16c2ab1d4060f7cc697b2b464cbbdc2c9766e298accb2ad3970546`. The new confirmatory benchmark SHA-256 is `b0f74817f83564616c70aca69dde292dfaec413e322711e2c131199f1f15e677`.
- In the two-repeat real-model held-out run, p95 was 0.80 ms for BM25, 19.19 ms for dense, 18.67 ms for equal RRF, 113.81 ms for BM25 reranking and 127.54 ms for RRF reranking. First-run initialization was 19.31 s, of which the cached cross-encoder load was 0.107 s. Timings are local, include verification, and exclude the optional LLM. These measurements are small-sample observations rather than a production latency guarantee.
- The evaluator saves the configuration digest, full per-query branch traces, evidence IDs, category breakdowns, candidate coverage, model metadata and measured timing. Generated-claim failure rates are represented as unavailable for extractive-only experiments. Earlier benchmark data and run outputs remain distinct.

### Regression tests and generation

The stabilization adds substantive tests for relation and entity slot handling, missing attributes, unsupported citations, multi-source claim validation, wrong values and units, signed numbers, polarity, valid and invalid settings, query routing, and reranker truncation. The original 54 historical tests were retained.

The optional generated-answer path is protected by citation and claim-specific span validation. A mock unavailable Ollama service exercises safe extractive fallback. Live Ollama verification is pending because no installed executable or local model was available in the audit environment.

## 4. Requirement checklist

| Requirement | Status | Evidence and limitation |
|---|---|---|
| Baseline and frozen historical artifacts | Complete | Existing benchmark and code remain preserved. Real historical ranking metrics reproduce. |
| Evidence and answer support | Partial | False acceptance improved, explicit slots and conservative claims are implemented, and confirmatory performance was strong on a small set. Historical and paraphrase false rejections remain unacceptable. |
| Generated-claim and citation safety | Partial | Required fabricated-attribute, quantity, unit, citation and negation probes are rejected by tests. General semantic claim equivalence remains limited and live generation is pending. |
| Configuration and stable default | Complete | Invalid settings are rejected. BM25 and the Week 3 cosine-gated retrieval profile are the default, with separate experimental and frozen-selection profiles. |
| Weighted fusion and retrieval traces | Complete | Development grid, branch/union/fusion coverage, rank records and filters are present and exercised. |
| Cross-encoder compatibility | Complete | Actual pinned CPU model ran, input-budget checks and fallback are wired, with recorded loading and reranking timings. |
| Routing | Partial | Deterministic features and development review are implemented. There was no development recall gain to justify promotion. |
| Benchmark schema and independent test quality | Partial | The original datasets are preserved. A separate 24-question version includes evidence IDs and categories; document-family separation is checked. Independent human review is pending. |
| Evaluation reproducibility | Partial | Reports retain trace and timing metadata, config/corpus/dataset hashes, candidate recalls and acceptance counts. Extraction versus segmentation is only distinguished where source validation establishes label availability. Claim-level live generation metrics remain unavailable. |
| Live Ollama | Blocked | No working local Ollama installation/model was found. Mocked fallback was tested. |

## 5. What you should do next

1. Keep Week 4's stable BM25 profile as the project demonstration default. Treat Week 4 verification as experimental until the remaining gate criteria pass.
2. Collect and independently review diverse, document-family-disjoint questions with paraphrases, implicit attributes, conflicting records, multi-hop evidence, quantities, and unseen domains. Freeze a new development/confirmatory split before implementing further changes.
3. Investigate a CPU-compatible extractive QA or answerability model with explicit no-answer behavior, combined with provenance and relation/unit checks. Compare it on fresh development cases against the existing conservative gate.
4. Improve contextual entity and relation resolution, modifier handling and paraphrase coverage. Validate claim-level grounding beyond contiguous lexical equivalent spans. Calibrate only on development questions and measure both false acceptance and false rejection on the independently frozen new test.
5. Install a small local Ollama model if desired, then verify supported, unsupported and adversarial examples with the exact model tag/digest. Inspect every emitted claim and citation before measuring generated-answer correctness.
6. Repeat the evaluation after those changes, preserving the prior results. Use the targets of at least 90% supported paraphrase acceptance, at most 5% unsupported acceptance and at most 10% answerable rejection, with raw counts and uncertainty. The present implementation fails the paraphrase and historical false-rejection targets, so do not start Week 5 as though Week 4 were complete.

## 6. Commands and artifacts

From the project root in PowerShell, use the existing environment and configured OCR language data. The [README](../README.md) covers model cache setup and the two profiles.

```powershell
$python = '.\.venv\Scripts\python.exe'
$env:HF_HOME = Join-Path (Get-Location) '.cache/huggingface'
$env:OMP_NUM_THREADS = '4'
& $python -m pytest -q
& $python -m pip check
& $python -X utf8 app_v4.py --data artifacts/week02/corpus --profile stable --question "What backup battery does the Rainbird logger use?"
& $python -X utf8 evaluate_v4.py --split dev --config configs/week04_stabilized_selection.json --output artifacts/week04/replay-dev.json
& $python -X utf8 evaluate_v4.py --split test --config configs/week04_stabilized_selection.json --output artifacts/week04/replay-test.json
& $python -X utf8 evaluate_v4.py --split test --benchmark data/eval/week04_paraphrase.json --config configs/week04_stabilized_selection.json --output artifacts/week04/replay-paraphrase.json
& $python -X utf8 evaluate_v4.py --split test --data data/week04_confirmatory --benchmark data/eval/week04_confirmatory.json --config configs/week04_stabilized_selection.json --output artifacts/week04/replay-confirmatory.json
```

Development tuning was executed using `--split dev --tune --freeze` against a copy of the experimental configuration under `artifacts/week04/`. The selected configuration was committed before evaluating the new confirmatory set. Do not recalibrate from held-out outcomes.

Local outputs are named `stabilized-real-dev.json`, `stabilized-real-test.json`, `stabilized-real-paraphrase.json`, `stabilized-confirmatory.json`, `stabilized-real-frozen.json`, `stabilized-offline-dev.json`, and `stabilized-offline-test.json` in `artifacts/week04/`, along with the baseline audit files. The final focused replay and CLI output are recorded separately.

### Final verification at `22aefc3`

The final complete test suite passed **124 tests in 8.22 seconds**, and `pip check` reported no broken requirements. A source comparison against the Week 4 starting revision found no modifications to the earlier Week 1–3 entry points, modules, historical tests or locked dependencies checked. Real-model replays reproduced the original held-out, paraphrase and historical results in the tables above. The repeat of the new confirmatory benchmark reproduced 11/12 grounded acceptances and 0/12 unsupported acceptances. It is a regression replay of the now-exposed set.

The stable DOCX CLI returned a cited excerpt for the Rainbird backup-battery question. The experimental offline CLI correctly answered `No` with the cited actual count of 12 records when asked whether the Birch cabinet held 20. The experimental real-reranker CLI abstained on the unsupported Quartz shelf price and emitted a complete retrieval/verification trace.

Final local raw outputs reside under `artifacts/week04/` as `final-real-test.json`, `final-paraphrase.json`, `final-confirmatory-regression.json`, `final-historical.json` and `stabilization-final.log`. These are reproducible local artifacts. The source, tracked benchmark labels, commands and summarized measurements are included in the repository.
