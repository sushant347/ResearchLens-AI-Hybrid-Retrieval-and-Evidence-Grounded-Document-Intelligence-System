"""Isolated limit probes. No synthetic pages enter the benchmark corpora."""

import json
from pathlib import Path
from subprocess import TimeoutExpired
from time import perf_counter
from unittest.mock import patch

import pymupdf
import pytest

from product.extract import extract
from product.files import LIMIT, Problem, validate


def main():
    with pytest.raises(Problem, match="12 MiB"):
        validate("oversize.txt", b"x" * (LIMIT + 1))
    with (
        pytest.raises(Problem, match="90 seconds"),
        patch(
            "product.extract.subprocess.run", side_effect=TimeoutExpired("parser", 90)
        ),
    ):
        extract(b"example", "txt")
    for n in (11, 101):
        with pymupdf.open() as doc:
            for _ in range(n):
                doc.new_page()
            with pytest.raises(Problem, match="page limits"):
                extract(doc.tobytes(), "pdf")
    raw = Path("data/week02/intake-scan.pdf").read_bytes()
    start = perf_counter()
    result = extract(raw, "pdf")
    elapsed = perf_counter() - start
    methods = [p[2] for p in result["pages"]]
    assert "ocr" in methods
    print(
        json.dumps(
            {
                "scan_parse_seconds": elapsed,
                "methods": methods,
                "warnings": result["warnings"],
                "rejected": ["12 MiB + 1 byte", "11 blank pages", "101 pages"],
                "simulated_timeout_handled": True,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
