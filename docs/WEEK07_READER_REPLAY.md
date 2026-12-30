# Replaying the Week 7 two-reader experiment

Use the [stable setup](STABLE_DEMO_GUIDE.md) for the original data, OCR and Python environment. Keep the existing Week 5 MiniLM cache. The experiment also uses [deepset/roberta-base-squad2](https://huggingface.co/deepset/roberta-base-squad2) from deepset, licensed under CC BY 4.0. The repository does not include the weights.

Run the following in PowerShell from the repository root with network access for the initial model download.

```powershell
$python = '.\.venv\Scripts\python.exe'
$env:HF_HOME = "$PWD/.cache/huggingface"
$env:HF_HUB_OFFLINE = '0'
& $python -c "from huggingface_hub import snapshot_download; snapshot_download('deepset/roberta-base-squad2', revision='adc3b06f79f797d1c575d5479d6f5efe54a9e3b4', allow_patterns=['*.json','*.txt','model.safetensors'], max_workers=1)"
```

Use fresh output directories. Development writes a separate selection file. Regression and interactive queries always read the [committed selection](../configs/week07_consensus.json) and verify source hashes.

```powershell
$env:HF_HUB_OFFLINE = '1'
$env:TESSDATA_PREFIX = "$PWD/.cache/week02/ocr-data"
$env:OMP_NUM_THREADS = '4'
$env:WEEK05_REAL = '1'
& $python -m pytest -q
& $python -m pip check
& $python -X utf8 evaluate_consensus.py dev --output artifacts/week07/replay/reader-dev
& $python -X utf8 evaluate_consensus.py regression --output artifacts/week07/replay/reader-regression
& $python -X utf8 evaluate_consensus.py ask --data data/week04 --question "How often is watering done by the drip system?"
```

The smoke query returned “twice daily” from greenhouse.txt, page 1, cleaned offsets 61–72 (end exclusive). The sentence occupies offsets 40–89.

## How to inspect a run

[Download the traces](week07_consensus_runs.zip). The first development run failed the unsupported acceptance limit. The revised run is in consensus-dev2. Each regression row stores the original verdict under `base`, the frozen alternative under `3`, and a diagnostic result under `oracle`. The oracle uses passages located with the labels. Unsupported questions reuse normal results. Count `coverage` on supported questions for cited evidence. Inspect `grounded` for the stricter score when exact answer labels exist. A citation match alone cannot establish semantic correctness.

The fallback only runs after an eligible `no_bound_span` result. It combines three BM25 hits with up to two additional dense passages. RoBERTa must exceed a null margin of 3. MiniLM must provide an overlapping span in the same chunk, with no positive confidence requirement on that witness. The overlap must cover at least 60% of the shorter span. Matching readers can still point to the wrong subject or quantity. Keep this runner separate from the stable demo.
