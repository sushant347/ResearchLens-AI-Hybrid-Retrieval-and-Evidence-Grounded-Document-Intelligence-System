from rag.v2.documents import DocumentPage
from rag.v7.hierarchy import ContextIndex
from rag.v7.bundle import contextual


def test_unverified_continuation(tmp_path):
    page = DocumentPage(
        "x", 2, "Continued\nAsset | Load\nBox | 17", "sha", "txt", "text", "logical"
    )
    index = ContextIndex([page], tmp_path)
    assert not index.cells and index.uncertain


def test_definition_needs_retrieved_span(tmp_path):
    page = DocumentPage(
        "x", 1, "Mantle means a covering.", "sha", "txt", "text", "logical"
    )
    index = ContextIndex([page], tmp_path)
    assert not contextual("What is Mantle?", index.facts, [])["accepted"]


def test_footnote_blocks_unqualified_number(tmp_path):
    page = DocumentPage(
        "x",
        1,
        "ID | Speed | Speed\nUnit | High | Low\nA | 7 | 2\n* Except in rain",
        "sha",
        "txt",
        "text",
        "logical",
    )
    index = ContextIndex([page], tmp_path)
    assert index.uncertain and not index.cells
