# Regression comparison on the Week 2/3 split. No calibration or tuning.
$python = '.\.venv\Scripts\python.exe'
$env:HF_HOME = Join-Path (Get-Location) '.cache/huggingface'
& $python data/eval/make_week04_frozen.py
if ($LASTEXITCODE) { throw 'Conversion failed' }
& $python -X utf8 evaluate_v4.py --split test --data artifacts/week02/corpus --benchmark artifacts/week04/frozen.json --config artifacts/week04/frozen-config.json --output artifacts/week04/frozen-test.json
