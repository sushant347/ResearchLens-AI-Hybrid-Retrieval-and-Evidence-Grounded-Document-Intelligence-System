param(
    [ValidateRange(1024,65535)][int]$Port = 8765,
    [string]$DataRoot = '.researchlens',
    [switch]$Build
)
$ErrorActionPreference = 'Stop'
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    $python = Join-Path $PWD '.venv\Scripts\python.exe'
    if (!(Test-Path -LiteralPath $python)) { throw 'Prepare the Python environment in docs/WEEK09_PRODUCT_GUIDE.md first.' }
    $env:HF_HOME = Join-Path $PWD '.cache\huggingface'
    $env:HF_HUB_OFFLINE = '1'
    $env:OMP_NUM_THREADS = '4'
    if (Test-Path '.cache/week02/ocr-data/eng.traineddata') {
        $env:TESSDATA_PREFIX = Join-Path $PWD '.cache\week02\ocr-data'
    }
    if ($Build -or !(Test-Path 'product/frontend/dist/index.html')) {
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
