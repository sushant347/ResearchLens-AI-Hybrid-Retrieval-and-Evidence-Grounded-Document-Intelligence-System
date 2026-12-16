import pytest

from product.files import Problem
from product.library import Library


def test_matching_filenames_survive_independently(tmp_path):
    lib = Library(tmp_path)
    a, b = [lib.create(k) for k in ["A", "B"]]
    one = lib.upload(a, "sample.txt", b"First original")
    two = lib.upload(b, "sample.txt", b"Second original")
    other = Library(tmp_path)
    first, second = other.get(a["id"]), other.get(b["id"])
    with pytest.raises(Problem):
        other.drop(second, one["id"])
    other.remove(first)
    reopened = Library(tmp_path)
    assert reopened.original(reopened.get(b["id"]), two) == b"Second original"
    with pytest.raises(Problem):
        reopened.get(a["id"])
