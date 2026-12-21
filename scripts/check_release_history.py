"""Compare product reports with archived research, without loading model weights."""

import argparse
import json
from pathlib import Path

import numpy as np

from scripts import check_evaluation_inputs, check_run_archives
from scripts.check_run_archives import DOCS


def load(path):
    return json.loads(path.read_text(encoding="utf8"))


def verify_counts(report, expected):
    suites = report["suites"]
    if set(suites) != set(expected):
        raise ValueError("Missing or unexpected parity suite")
    for name, counts in expected.items():
        if suites[name]["counts"] != counts:
            raise ValueError(f"{name}: suite counts changed")
    if report["totals"] != list(map(sum, zip(*expected.values(), strict=True))):
        raise ValueError("Parity totals changed")


def check_times(samples, reported):
    values = np.asarray(samples, dtype=float)
    if values.shape != (30,) or not np.isfinite(values).all() or (values <= 0).any():
        raise ValueError("Expected 30 finite positive search timings")
    if np.shape(reported) != (3,) or not np.allclose(
        np.percentile(values, [50, 95, 100]), reported, rtol=1e-7, atol=0
    ):
        raise ValueError("Inconsistent latency percentiles")


def check_burst(samples):
    if len(samples) != 6 or any(
        type(ms) not in (float, int) or not np.isfinite(ms) or ms <= 0 for ms in samples
    ):
        raise ValueError("Expected six finite positive burst timings")


def check_capacity():
    for cached in (False, True):
        d = load(DOCS / f"week09/local-{cached}.json")
        median, p95 = d["median_p95_ms"]
        if (
            d["cached"] is not cached
            or d["requests"] != 30
            or d["documents"] != 3
            or not 0 < median <= p95 < float("inf")
        ):
            raise ValueError("Week 9 startup or timing summary mismatch")
    initial = load(DOCS / "week10/initial.json")
    restart = load(DOCS / "week10/restart.json")
    for name in ("small", "medium", "large", "mixed"):
        a, b = initial[name], restart[name]
        for field in ("files", "chunks", "query_lengths", "ocr_pages"):
            if a[field] != b[field]:
                raise ValueError(f"{name}: changed {field} after restart")
        for cached, run in ((False, a), (True, b)):
            if run["cached"] is not cached or run["status"] != "ready":
                raise ValueError(f"{name}: incomplete capacity run")
            check_burst(run["burst_ms"])
            check_times(run["samples_ms"], run["percentiles_ms"])
    for n in (5, 15, 30):
        for step in ("initial", "restart"):
            run = load(DOCS / f"week11/{n}-{step}.json")
            check_times(run["samples_ms"], run["latency_ms"])


def run(extra=None):
    check_evaluation_inputs.main()
    expected = check_run_archives.verify()
    paths = [DOCS / f"week{n:02}/parity.json" for n in (9, 10, 11)] + [
        DOCS / "week11/parity-after.json"
    ]
    if extra is not None:
        paths.append(extra)
    for path in paths:
        try:
            verify_counts(load(path), expected)
        except (ValueError, KeyError) as exc:
            raise ValueError(f"{path.name} ({path.parent.name}): {exc}") from exc
    check_capacity()
    print(
        f"Verified 4 archives, {len(paths)} parity reports, Week 9 summaries and 420 timed requests"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compare", type=Path, help="Additional fresh parity JSON")
    run(parser.parse_args().compare)
