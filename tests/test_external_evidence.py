import pytest

from scripts.check_evaluation_inputs import read


@pytest.mark.parametrize("week", ["week07", "week08"])
def test_archived_review_scope(week):
    status = read(week + "_external_status")
    assert status["state"] == "blocked"
    assert status["signed_rows"] == 0 and status["exposed_rows"] == 303
    assert status["external_run"] is None
    assert status["independent_test_received"] is False
    assert status["protected_labels_accessed"] is False
    assert not status.get("candidate_eligible_for_promotion", False)
