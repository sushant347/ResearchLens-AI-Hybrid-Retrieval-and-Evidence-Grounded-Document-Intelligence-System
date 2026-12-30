# Second Windows machine test

**Blocked.** No authorized access to a second physical computer yet. One developer laptop tested. No installation time, intervention count or independent sign-off exists for another device.

Use the Week 11 package including the export fix at 759c42e. The original v0.2.0-local-beta tag predates that fix. Obtain owner approval first. Record date, OS build, CPU, RAM, free disk, Python, Node, browser and an anonymous device code. Log elapsed seconds, errors and any help separately for each step.

1. Verify the source ZIP against its separate SHA-256 file with Get-FileHash. Extract into a fresh writable directory. The package omits dependencies, weights, build outputs and user data. Historical reports and video referenced in the guides are available in the repository.
2. Read [local privacy boundaries](LOCAL_PRIVACY_BOUNDARIES.md). Use only trusted neutral documents. Storage, exports and backups are unencrypted. Other local programs share the trust boundary. Parsers have time limits but run with your privileges.
3. Follow [first launch](WEEK09_PRODUCT_GUIDE.md) through the Embedder command. Time dependency installation and model preparation separately. In the same PowerShell 7 window run the following before launching.

```powershell
$weights = '.cache/huggingface/hub/models--sentence-transformers--all-MiniLM-L6-v2/snapshots/1110a243fdf4706b3f48f1d95db1a4f5529b4d41/model.safetensors'
if ((Get-FileHash $weights).Hash -ne '53AA51172D142C89D9012CCE15AE4D6CC0CA6895895114379CACB4FAB128D9DB') { throw 'Unexpected model' }
./scripts/start_product.ps1 -Build -DataRoot trial-A
```

4. Confirm an empty library at the printed loopback address. Run [T1–T5](WEEK11_PILOT_PROTOCOL.md) as a setup check. Stop with Ctrl+C. Disconnect networking with permission and restart with the same command without -Build. Check the cached index, saved evidence and export. Inspect browser network requests for non-loopback traffic. Record any outbound attempts and monitoring scope. Stop the app.
5. Transfer the five-file backup.zip separately through an authorized private channel. Keep its original name beside the extracted project directory, one level above the project root. This file contains public RFC documents, subject to their individual notices. Do not upload it to GitHub. With the server stopped, run from the project root.

```powershell
$env:HF_HOME = "$PWD/.cache/huggingface"
$env:HF_HUB_OFFLINE = '1'
$env:OMP_NUM_THREADS = '4'
$python = '.\.venv\Scripts\python.exe'
if (Test-Path trial-B) { throw 'Use a clean directory' }
if ((Get-FileHash ../backup.zip).Hash -ne '648AD7873715CA414F9BC67106E8C64B4CB7D9AA0B208C33467AAE70368D5368') { throw 'Wrong backup' }
& $python -m product.backup --root trial-B restore Standards ../backup.zip
if ($LASTEXITCODE) { throw 'Restore failed' }
& $python -m scripts.check_week11_restore trial-B ../backup.zip
if ($LASTEXITCODE) { throw 'Verification failed' }
./scripts/start_product.ps1 -DataRoot trial-B
```

6. Check “Cache-Control header field” filtered to rfc9111.pdf. Locate page 33, cleaned range [934, 1554), compare the saved passage, preview and JSON. Small floating score differences are acceptable only if the citation survives. Preserve the original archive. Report any intervention or failure before claiming portability.
7. Stop the app. Identify the trial roots, exports and backup with the owner. Preserve needed copies first. Only with permission remove disposable trial folders and the extracted application, including its dedicated environment and model cache. Leave shared runtimes and unrelated files intact. Check downloaded exports and clipboard separately.
