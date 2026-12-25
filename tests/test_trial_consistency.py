import pytest

from scripts.check_week11_metrics import compare, read


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("cached", False),
        ("words", 0),
        ("chunks", 1),
        ("sources", []),
        ("counts", []),
        ("status", "partial"),
        ("errors", 1),
    ],
)
def test_invalid_restart(field, value):
    after = read("5-restart")
    after[field] = value
    with pytest.raises(ValueError, match="5 files"):
        compare(5, read("5-initial"), after, [])


def test_timing_diagnostic_names_the_phase():
    after = read("5-restart")
    after["samples_ms"].pop()
    with pytest.raises(ValueError, match="5 files, restart"):
        compare(5, read("5-initial"), after, [])


def test_nested_sources_keep_original_order():
    prior = read("5-initial")["sources"][::-1]
    with pytest.raises(ValueError, match="source sequence"):
        compare(15, read("15-initial"), read("15-restart"), prior)
