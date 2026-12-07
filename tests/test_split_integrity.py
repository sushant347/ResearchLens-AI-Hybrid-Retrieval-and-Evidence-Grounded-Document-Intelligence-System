import pytest

from scripts.check_splits import check_split, verify


def test_published_splits():
    verify()


@pytest.mark.parametrize(
    "changes",
    [{"family": "ＡBC"}, {"id": "  D  "}, {"question": "How  MANY?"}, {"split": "dev"}],
)
def test_split_leak(changes):
    dev = {"family": "abc", "id": "d", "question": "How many?", "split": "dev"}
    other = {"family": "xyz", "id": "t", "question": "Where?", "split": "test"}
    with pytest.raises(ValueError):
        check_split([dev], [other | changes])
