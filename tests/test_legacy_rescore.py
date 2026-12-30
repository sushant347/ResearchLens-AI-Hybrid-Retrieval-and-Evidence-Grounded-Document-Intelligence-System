import json
from zipfile import ZipFile

import pytest

from score_week06 import rescore, write_report


def predictions():
    with ZipFile("docs/week06_runs.zip") as archive:
        return json.loads(archive.read("regression/week05-6-0.json"))


LABELS = "data/eval/week05_confirmatory.json"


def test_currency_suffix_does_not_erase_evidence():
    result = rescore(predictions(), LABELS)
    for key in ("E5", "E6"):
        summary = result["summary"][key]
        assert summary["coverage"] == summary["exact_labels"] == 60
        assert summary["exact"] == 44
        assert len(summary["answer_mismatch"]) == 16
        assert summary["evidence_missing"] == []


@pytest.mark.parametrize("mutation", ["partial", "duplicate", "altered"])
def test_corrupt_run(mutation):
    run = predictions()
    rows = run["rows"]
    if mutation == "partial":
        rows.pop()
    elif mutation == "duplicate":
        rows.append(rows[0])
    else:
        rows[0]["question"] = "Changed"
    with pytest.raises(ValueError):
        rescore(run, LABELS)


def test_exclusive_output(tmp_path):
    path = tmp_path / "scores.json"
    write_report(path, {"first": True})
    with pytest.raises(FileExistsError):
        write_report(path, {})
    assert json.loads(path.read_text()) == {"first": True}
