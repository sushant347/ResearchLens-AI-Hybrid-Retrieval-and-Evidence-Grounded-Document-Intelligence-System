import json

import pytest

from product.parity import write_report


def test_separate_reports_preserve_existing_results(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    path = tmp_path / "trial" / "parity.json"
    write_report({"run": 1}, path)
    with pytest.raises(FileExistsError):
        write_report({"run": 2}, path)
    assert json.loads(path.read_text()) == {"run": 1}
    assert not (tmp_path / "artifacts").exists()
    write_report({"run": 3})
    assert json.loads((tmp_path / "artifacts/week09/parity.json").read_text()) == {
        "run": 3
    }
