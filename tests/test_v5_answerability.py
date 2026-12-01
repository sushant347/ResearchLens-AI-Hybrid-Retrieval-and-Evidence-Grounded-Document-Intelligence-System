import os
from types import SimpleNamespace

import numpy as np
import pytest

from rag.v5.answerability import Answerability, best_span


def test_context_only_and_null():
    values = np.array([6., 100., 2., 3.])
    result = best_span(values, values, [(0,0),(0,4),(0,3),(4,7)], [None,0,1,1])
    assert result["margin"] == -6 and result["start"] == 4


@pytest.mark.skipif(not os.getenv("WEEK05_REAL"), reason="requires cached model")
def test_real_windows():
    chunk = SimpleNamespace(id="abc", text="Rain falls. "*150 + "The capital of France is Paris.")
    spans = Answerability().predict("What is the capital of France?", [chunk], 256)
    assert spans[0]["text"] == "Paris" and spans[0]["margin"] > 0
    assert len(spans) > 1
