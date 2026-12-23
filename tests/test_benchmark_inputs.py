import json
from hashlib import sha256

import pytest

from scripts.benchmark_inputs import snapshot


def test_snapshot_reads_only_the_selected_tier(tmp_path):
    names = ["rfc9111.pdf", "rfc9112.pdf", "rfc3986.txt", "rfc5322.txt", "rfc6350.txt"]
    records = []
    for name in names:
        raw = name.encode()
        (tmp_path / name).write_bytes(raw)
        records.append(
            {"name": name, "size": len(raw), "sha256": sha256(raw).hexdigest()}
        )
    manifest = tmp_path / "sources.json"
    manifest.write_text(json.dumps({"sources": records}))
    files = snapshot(5, root=tmp_path, manifest=manifest)
    (tmp_path / names[0]).write_bytes(b"x" * len(names[0]))
    assert files[0] == (names[0], names[0].encode())
    with pytest.raises(ValueError, match="hash mismatch"):
        snapshot(5, root=tmp_path, manifest=manifest)


@pytest.mark.parametrize("size", [0, -1, 6, 31])
def test_unknown_size_fails_before_reading_data(size):
    with pytest.raises(ValueError, match="collection size"):
        snapshot(size)
