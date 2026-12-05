from types import SimpleNamespace

from rag.v3.sparse import BM25


def test_ties_independent_of_document_order():
    def chunk(key, source="a.pdf", page=2, kind="pdf"):
        return SimpleNamespace(
            id=key, text="Café data", source=source, page=page, kind=kind
        )

    chunks = [
        chunk("d"),
        chunk("a", "b.pdf"),
        chunk("b", page=1),
        chunk("c"),
        chunk("e", kind="txt"),
    ]
    for order in (chunks, reversed(chunks)):
        hits = BM25(order).search("CAFE\u0301", k=2, source="a.pdf", kind="pdf", page=2)
        assert [c.id for c, _ in hits] == ["c", "d"]
        assert hits[0][1] == hits[1][1]
