from hashlib import sha256
from zipfile import ZipFile

import pytest

from scripts.check_run_archives import check_archive


@pytest.mark.parametrize("same", [False, True])
def test_duplicate_json_keys(tmp_path, same):
    digest = sha256(b"result").hexdigest()
    first = digest if same else "0" * 64
    with ZipFile(tmp_path / "demo.zip", "w") as z:
        z.writestr("result", b"result")
        z.writestr("manifest.json", f'{{"result":"{first}","result":"{digest}"}}')
        with pytest.raises(ValueError, match="Repeated manifest key"):
            check_archive(z, 1)
