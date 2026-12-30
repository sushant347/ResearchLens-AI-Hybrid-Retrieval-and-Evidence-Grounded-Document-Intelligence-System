"""Fetch public RFC Editor publications into ignored local benchmark storage."""

import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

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


def fetch(name):
    target = ROOT / name
    if target.exists():
        return
    try:
        with urllib.request.urlopen(
            "https://www.rfc-editor.org/rfc/" + name, timeout=35
        ) as response:
            data = response.read(1200000)
        if not (
            data.startswith(b"%PDF")
            if name.endswith(".pdf")
            else b"RFC" in data[:5000] and b"<html" not in data[:5000]
        ):
            raise ValueError
        target.write_bytes(data)
    except (OSError, ValueError):
        print("Unavailable", name, flush=True)


if __name__ == "__main__":
    ROOT.mkdir(parents=True, exist_ok=False)
    with ThreadPoolExecutor(3) as pool:
        list(
            pool.map(
                fetch, ["rfc9111.pdf", "rfc9112.pdf", *[f"rfc{n}.txt" for n in NUMBERS]]
            )
        )
