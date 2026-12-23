"""Read each published input once so validation and indexing use identical bytes."""

import json
from hashlib import sha256
from pathlib import Path

from scripts.week11_sources import MANIFEST, NUMBERS, ROOT

SIZES = (5, 15, 30)


def snapshot(n, root=ROOT, scan=Path("data/week02/intake-scan.pdf"), manifest=MANIFEST):
    if n not in SIZES:
        raise ValueError(f"Choose a published collection size from {SIZES}")
    paths = [
        root / "rfc9111.pdf",
        root / "rfc9112.pdf",
        *[root / f"rfc{i}.txt" for i in NUMBERS],
        scan,
    ]
    records = json.loads(manifest.read_text(encoding="utf8"))["sources"]
    verified = []
    for path, record in zip(paths[:n], records[:n], strict=True):
        if path.name != record["name"] or path.stat().st_size != record["size"]:
            raise ValueError(f"{path.name}: unexpected name or file size")
        data = path.read_bytes()
        if sha256(data).hexdigest() != record["sha256"]:
            raise ValueError(f"{path.name}: source hash mismatch")
        verified.append((path.name, data))
    return verified


if __name__ == "__main__":
    print(f"Verified {len(snapshot(30))} trial inputs including the OCR scan")
