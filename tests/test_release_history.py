import json
from hashlib import sha256
from zipfile import ZipFile

import pytest

from scripts.check_evaluation_inputs import read, validate_rows
from scripts.check_release_history import check_times, run, verify_counts
from scripts.check_run_archives import check_archive, tally


def test_published_history():
    run()


def test_duplicate_case_replacing_a_missing_case():
    cases = read("week03_near_misses")
    cases[-1] = cases[0]
    with pytest.raises(ValueError, match="duplicate"):
        validate_rows("week03_near_misses", cases, set())


@pytest.mark.parametrize(
    "source,page", [("missing.txt", 1), ("library.txt", 0), ("library.txt", True)]
)
def test_invalid_locator(source, page):
    cases = read("week04")
    cases[0]["required_evidence"][0].update(source=source, page=page)
    with pytest.raises(ValueError, match="invalid source locator"):
        validate_rows("week04", cases, {"library.txt"})


def test_archive_payload_disagrees_with_manifest(tmp_path):
    with ZipFile(tmp_path / "trial.zip", "w") as z:
        z.writestr(
            "manifest.json", json.dumps({"results": sha256(b"original").hexdigest()})
        )
        z.writestr("results", b"changed")
        with pytest.raises(ValueError, match="digest mismatch"):
            check_archive(z, 1)


def test_incomplete_retrieval_is_not_a_supported_hit():
    rows = [
        {"id": "one", "answerable": True, "retrieved": False, "E0": True},
        {"id": "two", "answerable": False, "retrieved": False, "E0": True},
    ]
    assert tally(rows) == [2, 0, 0, 1]


def test_unchanged_totals_can_hide_suite_drift():
    expected = {"a": [3, 2, 1, 0], "b": [3, 2, 2, 0]}
    report = {
        "totals": [6, 4, 3, 0],
        "suites": {"a": {"counts": expected["b"]}, "b": {"counts": expected["a"]}},
    }
    with pytest.raises(ValueError, match="suite counts changed"):
        verify_counts(report, expected)


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), -0.1, 0])
def test_bad_latency_cannot_hide_below_median(bad):
    with pytest.raises(ValueError, match="finite positive"):
        check_times([bad] + [20] * 29, [20] * 3)


def test_reject_scalar_percentile_broadcast():
    with pytest.raises(ValueError, match="percentiles"):
        check_times([20] * 30, 20)
