from evaluate_v5 import FROZEN, code_hashes, validate_inputs
from rag.v5.baseline import read
from rag.v5.metrics import wilson


def test_zero_errors_have_uncertainty():
    assert wilson(0, 0) is None
    assert .05 < wilson(0,60)["high"] < .07


def test_selection_matches_predeclared_order():
    frozen = read(FROZEN)
    assert frozen["protocol"]["code"] == code_hashes()
    _, _, budget, negative = min(frozen["eligible"])
    assert (budget, -negative) == (frozen["budget"], frozen["margin"])
    assert len(validate_inputs("dev")[1]) == 60
