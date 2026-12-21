import pytest

from scripts.check_release_history import check_burst


@pytest.mark.parametrize("last", [True, 0, -1, "1", None, float("inf"), float("nan")])
def test_invalid_concurrent_sample(last):
    with pytest.raises(ValueError, match="burst timings"):
        check_burst([10] * 5 + [last])
