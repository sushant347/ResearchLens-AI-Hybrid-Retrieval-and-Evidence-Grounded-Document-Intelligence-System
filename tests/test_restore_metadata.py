from zipfile import ZipFile

import pytest

from product.backup import restore
from product.files import Problem
from product.library import Library


@pytest.mark.parametrize(
    "fields", ['"version":true', '"version":1.0', '"version":2,"version":1']
)
def test_bad_version_rejected_before_collection_processing(tmp_path, fields):
    lib = Library(tmp_path)
    existing = lib.create("Existing")
    original = (lib.folder(existing) / "collection.json").read_bytes()
    path = tmp_path / "bad.zip"
    with ZipFile(path, "w") as z:
        z.writestr("manifest.json", "{" + fields + ',"collection":{}}')
    with pytest.raises(Problem, match="Unsupported archive|Ambiguous"):
        restore(lib, path, "Restored")
    assert list(lib.collections) == [existing["id"]]
    assert (lib.folder(existing) / "collection.json").read_bytes() == original
    assert set(lib.root.iterdir()) == {lib.folder(existing), path}
