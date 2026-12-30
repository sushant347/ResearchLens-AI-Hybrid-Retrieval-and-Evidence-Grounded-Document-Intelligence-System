"""Check the published comparison without downloading model weights."""

import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

from evaluate_consensus import CONFIG, hashes


def test_reader_archive():
    config = json.loads(CONFIG.read_text(encoding="utf8"))
    assert config["files"] == hashes()
    key = str(config["margin"])
    with ZipFile(Path("docs/week07_consensus_runs.zip")) as archive:
        manifest = json.loads(archive.read("manifest.json"))
        assert set(archive.namelist()) == set(manifest) | {"manifest.json"}
        for name, digest in manifest.items():
            assert hashlib.sha256(archive.read(name)).hexdigest() == digest
        assert json.loads(archive.read("consensus-dev2/selection.json")) == config
        runs = [name for name in manifest if name.startswith("consensus-regression/")]
        assert len(runs) == 7
        for name in runs:
            data = json.loads(archive.read(name))
            assert data["metadata"]["files"] == config["files"]
            assert data["metadata"]["revision"] == config["revision"]
            rows = data["rows"]
            assert len({r["id"] for r in rows}) == len(rows)
            for row in rows:
                if row["base"]["accepted"] or row["base"]["reason"] != "no_bound_span":
                    assert row[key] == row["base"]
            for profile in ("base", key, "oracle"):
                summary = data["summary"][profile]
                assert summary["grounded"]["count"] == sum(
                    r[profile]["grounded"] for r in rows if r["answerable"]
                )
                assert summary["unsupported"]["count"] == sum(
                    r[profile]["accepted"] for r in rows if not r["answerable"]
                )
