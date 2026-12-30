from hashlib import sha256
from io import BytesIO
from unittest.mock import patch

import pytest

from scripts.week11_sources import fetch, prepare

RECORD = {"name": "rfc1.txt", "size": 3, "sha256": sha256(b"abc").hexdigest()}


def test_resume_without_a_second_download(tmp_path):
    with patch("urllib.request.urlopen", return_value=BytesIO(b"abc")) as download:
        fetch(tmp_path, RECORD, False)
        fetch(tmp_path, RECORD, False)
        fetch(tmp_path, RECORD, True)
        download.assert_called_once()
    assert (tmp_path / "rfc1.txt").read_bytes() == b"abc"


@pytest.mark.parametrize("payload", [b"ab", b"abcd", b"abd"])
def test_changed_response_never_published(tmp_path, payload):
    with (
        patch("urllib.request.urlopen", return_value=BytesIO(payload)),
        pytest.raises(ValueError),
    ):
        fetch(tmp_path, RECORD, False)
    assert not list(tmp_path.iterdir())


def test_existing_unexpected_file_preserved(tmp_path):
    path = tmp_path / "rfc1.txt"
    path.write_bytes(b"bad")
    with patch("urllib.request.urlopen") as download, pytest.raises(ValueError):
        fetch(tmp_path, RECORD, False)
    download.assert_not_called()
    assert path.read_bytes() == b"bad"


def test_offline_reports_missing_files_together(tmp_path):
    with (
        patch("urllib.request.urlopen") as download,
        pytest.raises(RuntimeError) as caught,
    ):
        prepare(tmp_path, offline=True)
    download.assert_not_called()
    assert str(caught.value).count("missing from offline cache") == 29
