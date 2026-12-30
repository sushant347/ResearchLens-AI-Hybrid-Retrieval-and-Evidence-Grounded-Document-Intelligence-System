from rag.v2.documents import DocumentPage
from rag.v6.links import resolve
from rag.v6.pdf import grid


def test_stacked_rows_keep_header_and_page():
    text = "Table 4. Limits\nDR-4 28\nDR-6 32"
    page = DocumentPage("guide.pdf", 2, text, "abc", "pdf", "native", "physical")
    cells = list(grid(page, [["Asset", "Pressure (kPa)"], ["DR-4\nDR-6", "28\n32"]]))
    result = resolve(
        "What is the pressure of DR-6 in Table 4?", cells, {r.id for r in cells}
    )
    assert result["answer"] == "32 kPa"
    assert not resolve("Pressure of DR-6 in Table 5", cells, {r.id for r in cells})[
        "accepted"
    ]
    assert not list(grid(page, [["Asset", "Pressure"], ["DR-4\nDR-6", "28"]]))
