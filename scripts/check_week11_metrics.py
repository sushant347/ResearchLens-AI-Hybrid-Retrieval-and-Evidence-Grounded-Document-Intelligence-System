"""Cross-check the published timing samples and nested source manifests."""

import json
from pathlib import Path

import numpy as np


def read(name):
    return json.loads((Path("docs/week11") / f"{name}.json").read_text())


def main():
    before = read("parity")
    after = read("parity-after")
    for data in (before, after):
        assert (
            np.sum([s["counts"] for s in data["suites"].values()], axis=0).tolist()
            == data["totals"]
            == [353, 184, 166, 138]
        )
    assert {k: v["counts"] for k, v in before["suites"].items()} == {
        k: v["counts"] for k, v in after["suites"].items()
    }
    previous = []
    for n in (5, 15, 30):
        a, b = (read(f"{n}-{step}") for step in ("initial", "restart"))
        assert a["matched"] and not a["cached"] and b["cached"]
        assert len(a["sources"]) == n and a["sources"][: len(previous)] == previous
        previous = a["sources"]
        assert len({d["sha256"] for d in previous}) == n
        assert sum(d["pages"] for d in previous) == a["pages"]
        for key in (
            "sources",
            "chunks",
            "pages",
            "words",
            "vector_bytes",
            "queries",
            "counts",
            "ocr_pages",
        ):
            assert a[key] == b[key], key
        for run in (a, b):
            assert (
                len(run["samples_ms"]) == 30
                and run["errors"] == 0
                and run["status"] == "ready"
            )
            np.testing.assert_allclose(
                np.percentile(run["samples_ms"], [50, 95, 100]), run["latency_ms"]
            )
        print(n, a["chunks"], "chunks, 60 samples verified")


if __name__ == "__main__":
    main()
