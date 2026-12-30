from docx import Document

from rag.v2.documents import load_corpus
from rag.v7.hierarchy import ContextIndex


def test_docx_merged_offsets(tmp_path):
    doc = Document()
    doc.add_paragraph("1 Winter")
    doc.add_paragraph("Table 2 Output")
    table = doc.add_table(rows=3, cols=3)
    table.cell(0, 0).text = "Asset"
    table.cell(0, 1).merge(table.cell(0, 2)).text = "Day (kg)"
    for i, line in enumerate([["Name", "Peak", "Base"], ["Hull", "-3", "1"]], 1):
        for j, word in enumerate(line):
            table.cell(i, j).text = word
    doc.save(tmp_path / "a.docx")
    pages = load_corpus(tmp_path)[0]
    cell = ContextIndex(pages, tmp_path).cells[0]
    assert cell.column_path == ("Day (kg)", "Peak") and cell.unit == "kg"
    assert cell.merged_columns == (2,) and cell.section == ("Winter",)
    assert pages[0].text[cell.start : cell.end] == cell.original
    assert cell.value == "-3" and len(cell.header_offsets) == 2


def test_exclusion_is_not_a_value(tmp_path):
    (tmp_path / "a.txt").write_text(
        "Table 2 Except winter\nID | Max | Max\nUnit | Dry | Wet\nX | 2 | 3"
    )
    index = ContextIndex(load_corpus(tmp_path)[0], tmp_path)
    assert index.uncertain and not index.cells
