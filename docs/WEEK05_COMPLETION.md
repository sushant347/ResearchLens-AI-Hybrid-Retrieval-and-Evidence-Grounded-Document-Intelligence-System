# Week 5 evidence verification recovery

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
