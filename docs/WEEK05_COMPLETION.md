# Week 5 evidence verification recovery

## Updated decision after recovery

**The recovery profile cleared 90% on the exposed Week 5 replay. Release remains NO-GO.** It recovered 16 answers across two recurring patterns, color descriptions and permission questions. Every supported case in this synthetic set contained the required gold evidence in the returned answer. The implementation team had already seen these question families. Their repeated structure and prior exposure limit what the scores establish about new documents.

| Dataset | Previous grounded | Recovery grounded | Gold chunks supplied | Unsupported accepted |
|---|---:|---:|---:|---:|
| New recovery development | 3/15 | 15/15 | 15/15 | 0/15 |
| Week 5 original development | 30/30 | 30/30 | 30/30 | 0/30 |
| Week 5 exposed test | 44/60 | 60/60 | 60/60 | 0/60 |
| Week 4 original development and test | 29/36 | 32/36 | 32/36 | 0/24 |
| Week 4 paraphrase diagnostic | 3/10 | 6/10 | 7/10 | 0/6 |
| Week 4 confirmation | 10/12 | 11/12 | 11/12 | 0/12 |
| Historical questions | 1/20 | 1/20 | 1/20 | 0/3 |

On the exposed Week 5 test, grounded acceptance rose from 73.3% to 100% (Wilson 95% interval 94.0–100%). Supported paraphrases rose from 36/48 to 48/48 (92.6–100%). Unsupported acceptance, supported rejection and insufficient-evidence acceptance each measured 0/60 (0–6.0%). The intervals assume independent trials. Related templates can make the intervals too narrow. Grounding uses gold phrases, source, page and labelled binary polarity. Independent human correctness assessment remains pending.

### Implementation and verification

The [contextual verifier](../rag/recovery.py) adds local checks for attribute descriptions, permission polarity, verbal durations, measurements, scheduling and nearby pronouns. It checks every required slot and returns source offsets. The original stable demonstration remains BM25 with cosine threshold 0.375.

Both development margins scored 15/15 with zero unsupported accepts. The [protocol](WEEK05_RECOVERY_PROTOCOL.md) selected margin 6. Commit `bb6df2b` froze the [profile](../configs/week05_recovery.json) before regression replay. Both verifiers used identical real MiniLM predictions, 256-token windows, four CPU threads and top-three BM25 chunks.

**158 tests passed in 30.19 seconds** including the real model test. Dependency checks passed. The experimental CLI correctly answered the Atlas skating question with a negative citation on page 1 at offsets 121–163. QA initialization took 18.83 seconds. On the exposed Week 5 test, median and p95 stage sums were 223.31 and 435.74 ms. Verification alone took 6.54 and 11.17 ms. Timings exclude startup and indexing.

[Eight replay files and checksums](week05/recovery.zip) · [303-question human review worksheet](week05/review.csv)

### What remains

1. **Independent evaluation.** A second reviewer should check each worksheet answer against the listed corpus and record answerability, correctness, completeness, claim support, reviewer and date. Adjudicate disagreements. For a new release decision, a separate evaluator must also prepare and retain a fresh blind set across different document structures. The worksheet covers exposed cases.
2. **Historical and paraphrase coverage.** The historical oracle recovered only 1/20 and the paraphrase oracle 7/10. Both require 90%. Prioritize table and section references, cross-document comparisons and relation matching. The trainee question also needs better retrieval. The lathe weight recovered, while the drip duration and tray weight remain rejected.
3. **Live generation.** Ollama was unavailable locally. A live model digest, recorded raw responses and claim-level review remain necessary. The run assessed extractive answers only.

### Replay commands

Use the environment and model setup below. The review exporter requires a new filename to protect completed reviews.

```powershell
& $python -X utf8 evaluate_recovery.py calibrate
& $python -X utf8 evaluate_recovery.py replay
& $python -X utf8 app_v5.py --recovery --data data/week05_recovery --question "Does the Atlas pavilion permit skating?" --trace
& $python -X utf8 review_week05.py artifacts/week05/recovery/review-copy.csv
```

## Original Week 5 run at 8ea0470

**Extractive promotion is NO-GO. Generation is blocked.** Keep the stable Week 4 BM25 and 0.375 cosine profile for demonstrations. The frozen experimental verifier accepted 44/60 supported cases and rejected 60/60 unsupported cases in a provisional synthetic evaluation. A new independent evaluation is still required.

[Results and uncertainty](WEEK05_RESULTS.md) · [Failure analysis](WEEK05_FAILURE_ANALYSIS.md) · [Benchmark protocol](WEEK05_PLAN.md) · [Frozen profile](../configs/week05_frozen.json)

## Delivered

- Replayed 123 earlier questions from the Week 4 branch at b153b89, including stable gate, strict rule and gold-chunk comparisons.
- Froze 60 development and 120 test questions over 18 TXT and DOCX site memos with source phrases and unsupported reasons. The implementation agent authored both sets. Independent review and adjudication remain pending.
- Added a CPU extractive [QA adapter](../rag/v5/answerability.py), [slot verifier](../rag/v5/verifier.py), [quote validator](../rag/v5/claims.py), [evaluation CLI](../evaluate_v5.py) and [experimental CLI](../app_v5.py). The validator permits complete matching cited quotations and falls back on any change. Free-form semantic equivalence remains unresolved.
- Compared six development settings and six retrieval-based controls plus gold chunks. Preserved the single provisional test run. Historical, paraphrase and provisional results all fell short of promotion criteria.
- Verified 149 tests including real CPU inference, 12 adverse quotation mutations and existing regressions. The full run took 29.39 seconds. Dependency checks passed. The stable CLI returned the nickel battery excerpt. The experimental CLI cited 18 individual artists from lumen.docx at page 1 offsets 37–82.
- Ollama was unavailable on PATH. No live model digest, claim correctness or generation latency was measured.

## Remaining work in priority order

1. Have an independent reviewer author a new blind set across distinct document structures and domains, including multi-hop links, ambiguous subjects, conflict and sign changes. Record reviewer role, dates, disagreements and adjudication. Keep the new labels with the evaluator until freeze. All current data are exposed.
2. Build fresh development probes for the three regressions, color attributes, permission and negation. Separate binary failure reasons from span margins. Strengthen subject and relation binding across clauses and qualify ambiguous units. Measure standalone short-span answer accuracy alongside gold sentence coverage.
3. Recalibrate only on development data and repeat the CPU timings. Require at least 90% grounded and paraphrase coverage, at most 10% supported rejections, at most 5% unsupported acceptances and zero observed insufficient acceptances. Check the two 90% oracle regression targets again.
4. Run independent human claim and citation review. For generation, provision a local Ollama model, freeze its digest and settings, and compare raw and final answers on supported, unsupported and adversarial prompts.

## Reproduction

Use the Week 4 locked environment, prepared Week 2 corpus and cached embedding revision from the [frozen configuration](../configs/week05_frozen.json). The English [deepset MiniLM SQuAD2 model](https://huggingface.co/deepset/minilm-uncased-squad2/tree/934656cdda79824eabf503ed56e15c01ddbdbe3f) is licensed CC BY 4.0. The tokenizer and weights share revision 934656cdda79824eabf503ed56e15c01ddbdbe3f. The model supports 512 positions. The experiment used 256 or 384 with 64-token overlap. Its safetensors SHA-256 is 240478c7251d5e55be35feb47177054b960259b9328af662ea3cee87ce9755a6.

Run from the repository root. Allow network access for the first model fetch on a new machine. The cache is under .cache/huggingface/hub. The test command requires a fresh output directory and reproduces the exposed result. Preserve the archived run.

```powershell
$python = '.\.venv\Scripts\python.exe'
$env:HF_HOME = "$PWD/.cache/huggingface"
$env:TESSDATA_PREFIX = "$PWD/.cache/week02/ocr-data"
$env:OMP_NUM_THREADS = '4'
$env:WEEK05_REAL = '1'
& $python -c "from rag.v5.answerability import Answerability; Answerability()"
& $python data/eval/make_week04_frozen.py
& $python -m rag.v5.baseline
& $python -X utf8 evaluate_v5.py --split dev
& $python -X utf8 evaluate_v5.py --split regression
& $python -X utf8 evaluate_v5.py --split test
& $python -X utf8 app_v5.py --data data/week05_dev --question "How many artists does the Lumen studio hold?" --trace
& $python -X utf8 app_v4.py --data artifacts/week02/corpus --profile stable --question "What backup battery does the Rainbird logger use?"
& $python -m pytest -q
& $python -m pip check
```

The development command writes a selection under artifacts/week05. Test and regression commands read the committed configuration. Week 5 author dates follow the retrospective project schedule of December 1, 2026. Committer timestamps record the actual December 29 work.
