import pytest

from scripts.check_abstentions import verify, verify_abstentions
from scripts.check_reader_outcomes import verify as readers


def test_real_outcomes():
    assert readers()["3"] == (151, 22)
    assert verify() == (190, 163)


@pytest.mark.parametrize("answerable", [True, False])
def test_unreported_acceptance(answerable):
    data = {
        "rows": [
            {
                "id": "1",
                "answerable": answerable,
                "E5-3": {"grounded": False, "accepted": True},
            }
        ],
        "summary": {
            "E5-3": {
                "grounded": {"count": 0, "total": int(answerable)},
                "unsupported": {"count": 0, "total": int(not answerable)},
            }
        },
    }
    with pytest.raises(ValueError):
        verify_abstentions(data)
