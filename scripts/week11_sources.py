"""Fetch public RFC Editor publications into ignored local benchmark storage."""

import json
import os
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path("artifacts/week11/sources")
NUMBERS = [
    3986,
    5322,
    6350,
    8259,
    6570,
    8659,
    7946,
    9535,
    8288,
    9457,
    6068,
    3339,
    3629,
    2047,
    2183,
    2231,
    2392,
    2854,
    4180,
    4648,
    5147,
    6901,
    7464,
    8187,
    8785,
    2045,
    2818,
]


MANIFEST = Path(__file__).resolve().parents[1] / "docs/week11/30-initial.json"


def fetch(root, record, offline):
    name = record["name"]
    target = root / name
    size = record["size"]
    if target.exists():
        if target.stat().st_size != size:
            raise ValueError("wrong cached file size")
        data = target.read_bytes()
        cached = True
    elif offline:
        raise ValueError("missing from offline cache")
    else:
        with urllib.request.urlopen(
            "https://www.rfc-editor.org/rfc/" + name, timeout=35
        ) as response:
            data = response.read(size + 1)
        cached = False
    if len(data) != size or sha256(data).hexdigest() != record["sha256"]:
        raise ValueError("size or SHA-256 differs from the published trial")
    if not cached:
        with TemporaryDirectory(dir=root) as folder:
            staged = Path(folder) / "download"
            staged.write_bytes(data)
            if os.name == "nt":
                staged.rename(target)
            else:
                os.link(staged, target)


def prepare(root=ROOT, *, offline=False):
    names = ["rfc9111.pdf", "rfc9112.pdf", *[f"rfc{n}.txt" for n in NUMBERS]]
    records = {
        r["name"]: r for r in json.loads(MANIFEST.read_text(encoding="utf8"))["sources"]
    }
    root.mkdir(parents=True, exist_ok=True)
    errors = []
    with ThreadPoolExecutor(3) as pool:
        jobs = {
            name: pool.submit(fetch, root, records[name], offline) for name in names
        }
        for name, job in jobs.items():
            try:
                job.result()
            except (OSError, ValueError) as exc:
                errors.append(f"{name}: {exc}")
    if errors:
        raise RuntimeError("\n".join(errors))
    print(f"Verified {len(names)} RFC files against {MANIFEST.name}")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--offline", action="store_true", help="Check cached files without downloading"
    )
    try:
        prepare(offline=parser.parse_args().offline)
    except RuntimeError as exc:
        parser.exit(1, f"Source verification failed:\n{exc}\n")
