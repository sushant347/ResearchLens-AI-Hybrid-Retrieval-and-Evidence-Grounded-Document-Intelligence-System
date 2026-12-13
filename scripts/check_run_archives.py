"""Verify published archives without unpacking or running their contents."""

import json
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile

DOCS = Path(__file__).resolve().parents[1] / "docs"
ARCHIVES = {
    "week06_runs": 19,
    "week07_runs": 36,
    "week07_consensus_runs": 12,
    "week08_runs": 20,
}


def unique_entries(pairs):
    entries = {}
    for name, digest in pairs:
        if name in entries:
            raise ValueError(f"Repeated manifest key: {name}")
        entries[name] = digest
    return entries


def check_archive(z, count):
    names = z.namelist()
    key = "manifest.json" if "manifest.json" in names else "sha256.json"
    if len(names) != count + 1 or len(names) != len(set(names)) or key not in names:
        raise ValueError(f"{z.filename}: missing or duplicate archive entries")
    manifest = json.loads(z.read(key), object_pairs_hook=unique_entries)
    if not isinstance(manifest, dict):
        raise TypeError(f"{z.filename}: expected a manifest object")
    if set(manifest) != set(names) - {key}:
        raise ValueError(f"{z.filename}: unexpected file list")
    for name, digest in manifest.items():
        if sha256(z.read(name)).hexdigest() != digest:
            raise ValueError(f"{z.filename}: digest mismatch for {name}")


def tally(rows):
    if len({r["id"] for r in rows}) != len(rows):
        raise ValueError("Repeated evaluation identifier")
    supported = [r for r in rows if r["answerable"]]
    return [
        len(rows),
        sum(r["retrieved"] for r in supported),
        sum(r["retrieved"] and r["E0"] for r in supported),
        sum(r["E0"] for r in rows if not r["answerable"]),
    ]


def verify():
    for name, count in ARCHIVES.items():
        with ZipFile(DOCS / f"{name}.zip") as z:
            check_archive(z, count)
    with ZipFile(DOCS / "week08_runs.zip") as z:
        results = {
            Path(p).stem: tally(json.loads(z.read(p))["rows"])
            for p in z.namelist()
            if p.startswith("regression/") and p.endswith(".json")
        }
    if len(results) != 7 or list(map(sum, zip(*results.values(), strict=True))) != [
        353,
        184,
        166,
        138,
    ]:
        raise ValueError("Week 8 regression counts differ from published results")
    return results


if __name__ == "__main__":
    print(verify())
