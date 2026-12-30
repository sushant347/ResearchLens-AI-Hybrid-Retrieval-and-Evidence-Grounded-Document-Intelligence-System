param(
    [ValidateRange(1024,65535)][int]$Port = 8765,
    [string]$DataRoot = '.researchlens',
    [switch]$Build,
    [string]$PythonPath = '.venv/Scripts/python.exe',
    [string]$ModelCache = '.cache/huggingface'
)
$ErrorActionPreference = 'Stop'
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    if (!(Test-Path -LiteralPath $PythonPath -PathType Leaf)) { throw 'Prepare Python 3.12 with docs/LOCAL_BETA_GUIDE.md first.' }
    $python = (Resolve-Path -LiteralPath $PythonPath).Path
    $env:HF_HOME = [IO.Path]::GetFullPath($ModelCache, $PWD.Path)
    $weights = Join-Path $env:HF_HOME 'hub/models--sentence-transformers--all-MiniLM-L6-v2/snapshots/1110a243fdf4706b3f48f1d95db1a4f5529b4d41/model.safetensors'
    if (!(Test-Path -LiteralPath $weights)) { throw 'Missing local MiniLM weights. Complete the model preparation in docs/LOCAL_BETA_GUIDE.md.' }
    $env:HF_HUB_OFFLINE = '1'
    $env:OMP_NUM_THREADS = '4'
    if (Test-Path '.cache/week02/ocr-data/eng.traineddata') {
        $env:TESSDATA_PREFIX = Join-Path $PWD '.cache\week02\ocr-data'
    } elseif (!(Get-Command tesseract -ErrorAction SilentlyContinue) -and !$env:TESSDATA_PREFIX) {
        Write-Warning 'English OCR is unavailable. Scanned pages may be skipped.'
    }
    if ($Build -or !(Test-Path 'product/frontend/dist/index.html')) {
        if (!(Get-Command npm.cmd -ErrorAction SilentlyContinue)) { throw 'Install Node 24 and npm to build the interface.' }
        Push-Location product/frontend
        try {
            npm.cmd ci --no-audit --no-fund
            if ($LASTEXITCODE) { throw 'Frontend dependency installation failed.' }
            npm.cmd run build
            if ($LASTEXITCODE) { throw 'Frontend build failed.' }
        } finally { Pop-Location }
    }
    & $python -X utf8 -m product.server --port $Port --root $DataRoot
    if ($LASTEXITCODE) { throw 'Local server stopped with an error.' }
} finally { Pop-Location }
