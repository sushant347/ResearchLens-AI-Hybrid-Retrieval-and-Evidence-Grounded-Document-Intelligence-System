import pymupdf

from product.extract import parse
from rag.v2 import documents


def test_partial_pdf_keeps_page_positions(monkeypatch):
    def unavailable(*args):
        raise RuntimeError("offline")

    monkeypatch.setattr(documents, "ocr_page", unavailable)
    with pymupdf.open() as doc:
        doc.new_page()
        doc.new_page().insert_text((72, 72), "Short label")
        doc.new_page().insert_text(
            (72, 72), "Native evidence is still searchable after an unreadable scan."
        )
        parsed = parse(doc.tobytes(), "pdf")
    assert parsed["count"] == 3
    assert [p[0] for p in parsed["pages"]] == [2, 3]
    assert parsed["pages"][0][1:] == ["Short label", "native", "physical"]
    assert [w.split(":")[0] for w in parsed["warnings"]] == ["Page 1", "Page 2"]
