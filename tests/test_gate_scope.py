from types import SimpleNamespace
from unittest.mock import Mock

import numpy as np

from rag.v3.gate import EvidenceGate


def test_only_returned_chunks_affect_gate():
    encoder = Mock()
    encoder.encode.return_value = np.array([[1.0, 0.0]])
    a, b = [SimpleNamespace(id=k) for k in "ab"]
    gate = EvidenceGate(
        SimpleNamespace(
            chunks=[a, b], matrix=np.array([[1.0, 0.0], [0.0, 1.0]]), embedder=encoder
        )
    )
    assert gate.score("query", []) is None
    encoder.encode.assert_not_called()
    assert gate.score("query", [SimpleNamespace(chunk=b)]) == 0
    assert gate.score("query", [SimpleNamespace(chunk=a)]) == 1
