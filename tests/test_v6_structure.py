from rag.v2.documents import DocumentPage
from rag.v6.structure import records


def page(text, number=1, method="text"):
    return DocumentPage("log", number, text, "sha", "txt", method, "logical")


def test_header_scope_and_offsets():
    source = page(
        "1 Plant\n1.2 Winter\nTable 3 Output (kg)\nUnit | Maximum | Minimum\nA2 | 31 | -4"
    )
    high, low = list(records(source))[-2:]
    assert low.section == ("Plant", "Winter") and high.unit == "kg"
    assert low.value == "-4" and high.id != low.id
    assert source.text[low.start : low.end] == low.original
    assert source.text[low.header_start :].startswith(low.header)
    assert list(records(source))[-1].id == low.id


def test_no_guessing_merged_headers_or_ocr():
    for text, method in [
        ("Item | Rate | Rate\nA | 2 | 1", "text"),
        ("Item | Rate\nA | 2 | 1", "text"),
        ("Item | Rate\nA | 2", "ocr"),
    ]:
        assert next(iter(records(page(text, method=method)))).status == "uncertain"


def test_page_continuation_requires_header():
    assert not list(records(page("B | 14", 2)))
    assert next(iter(records(page("Item | Rate\nB | 14", 2)))).page == 2
