from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from product.evidence import Selection, Workspace
from product.files import Problem


def test_export_selection_order_and_missing_key():
    w = Workspace.__new__(Workspace)
    point = {"page": 1, "page_kind": "logical", "start": 0, "end": 4}
    marks = [
        dict(point, id=k, document_id=k, revision="v", chunk_id=k, passage="text")
        for k in ["a", "b"]
    ]
    c = {"name": "Examples", "bookmarks": marks}
    w.context = Mock(return_value={"quote": "text"})
    w.active = Mock(
        return_value=(
            SimpleNamespace(by_id={k: SimpleNamespace(**point) for k in ["a", "b"]}),
            {},
        )
    )
    result = w.export(c, Selection(ids=["b", "a", "b"]))
    assert [x["id"] for x in result["citations"]] == ["b", "a"]
    assert w.context.call_count == 2
    with pytest.raises(Problem):
        w.export(c, Selection(ids=["b", "missing"]))
    assert [x["id"] for x in c["bookmarks"]] == ["a", "b"]
