import math
from unittest.mock import Mock

import pytest

from product.search import PROFILE, Query, Search


@pytest.mark.parametrize(
    "score,expected",
    [
        (None, False),
        (math.nextafter(0.375, 0), False),
        (0.375, True),
        (math.nextafter(0.375, 1), True),
    ],
)
def test_gate_boundary(score, expected):
    q = Query(query="evidence")
    assert (PROFILE.mode, PROFILE.gate_profile, PROFILE.rerank, PROFILE.top_k) == (
        "sparse",
        "cosine",
        False,
        q.limit,
    )
    s = Search.__new__(Search)
    s.sparse = Mock()
    s.sparse.search.return_value = [(Mock(), 1.0)] if score is not None else []
    s.gate = Mock()
    s.gate.score.return_value = score
    assert s.ranked(q)[2] is expected
