"""Map native PDF grids to existing extracted page offsets without inferring lost cells."""

import re
from pathlib import Path

import pymupdf

from rag.v5.baseline import digest

from .structure import UNIT, Record


def grid(page, matrix):
    if len(matrix) < 2 or any(len(row) != len(matrix[0]) for row in matrix):
        return
    headers = matrix[0]
    if not all(headers[1:]) or len(set(headers)) != len(headers):
        return
    # Some PDF grids store several physical rows in one bounding rectangle.
    for row in matrix[1:]:
        if not all(row):
            continue
        columns = [cell.splitlines() for cell in row]
        if len({len(col) for col in columns}) != 1:
            continue
        for cells in zip(*columns):
            line = " ".join(cells)
            if page.text.count(line) != 1:
                continue
            pos = page.text.index(line)
            captions = list(
                re.finditer(r"(?im)^(?:table|figure) \d+[.:] .+$", page.text)
            )
            nearby = [c for c in captions if abs(c.start() - pos) < 500]
            caption = nearby[0][0] if len(nearby) == 1 else ""
            for i, label in enumerate(headers[1:], 1):
                if not re.fullmatch(r"[-+]?\d+(?:\.\d+)?", cells[i]):
                    continue
                subject, relation = cells[0], label.splitlines()[0]
                if re.fullmatch(r"[\w]+[-/]\d[\w/-]*", label) and not re.search(
                    r"\d", subject
                ):
                    subject, relation = label, subject
                unit = UNIT.search(relation)
                yield Record(
                    page.source,
                    page.sha256,
                    page.page,
                    page.kind,
                    pos,
                    pos + len(line),
                    line,
                    (),
                    "cell",
                    "pdf_grid",
                    subject,
                    UNIT.sub("", relation).strip(),
                    cells[i],
                    unit[1] if unit else "",
                    caption,
                    " | ".join(headers),
                    -1,
                    i,
                )


def native_grids(root, pages):
    grouped = {}
    for page in pages:
        if page.kind == "pdf" and page.method == "native" and "|" not in page.text:
            grouped.setdefault(page.source, []).append(page)
    for name, group in grouped.items():
        path = Path(root) / name
        if digest(path) != group[0].sha256:
            raise ValueError("PDF changed after ingestion")
        with pymupdf.open(path) as doc:
            for page in group:
                for table in doc[page.page - 1].find_tables().tables:
                    yield from grid(page, table.extract())
