"""Map repeated group headers to source rows using cleaned page coordinates."""

import re
from dataclasses import dataclass
from pathlib import Path

from docx import Document

from rag.v2.documents import clean_text
from rag.v5.baseline import digest
from rag.v6.structure import UNIT, Record, StructuralIndex, records


@dataclass(frozen=True)
class Cell(Record):
    row_path: tuple = ()
    column_path: tuple = ()
    header_offsets: tuple = ()
    merged_columns: tuple = ()
    row_number: int = 0


def docx_groups(root, page):
    path = Path(root) / page.source
    if digest(path) != page.sha256:
        raise ValueError("Changed DOCX")
    groups = {}
    for table in Document(path).tables:
        if len(table.rows) < 3:
            continue
        cells = table.rows[0].cells
        text = clean_text(" | ".join(c.text for c in cells))
        merged = tuple(
            i for i in range(1, len(cells)) if cells[i]._tc is cells[i - 1]._tc
        )
        groups[text] = merged if text not in groups else ()
    return groups


def hierarchy(page, root):
    groups = docx_groups(root, page) if page.kind == "docx" else {}
    headings = [r for r in records(page) if r.block in ("heading", "caption")]
    for block in re.finditer(r"(?m)^[^\n]*\|[^\n]*(?:\n+[^\n]*\|[^\n]*)+", page.text):
        lines = list(re.finditer(r"[^\n]+", block[0]))
        matrix = [[s.strip() for s in line[0].split("|")] for line in lines]
        top, sub = matrix[:2]
        if len(top) < 3 or len(set(top)) == len(top):
            continue
        offsets = tuple(block.start() + m.start() for m in lines[:2])
        merged = tuple(i for i in range(1, len(top)) if top[i] == top[i - 1])
        paths = list(zip(top, sub))
        previous = [r for r in headings if r.start < block.start()]
        parent = previous[-1] if previous else None
        caption = parent.original if parent and parent.block == "caption" else ""
        section = parent.section if parent else ()
        uncertain = (
            page.method == "ocr"
            or page.kind == "pdf"
            or len(matrix) < 3
            or not all(top + sub)
            or any(len(row) != len(top) for row in matrix)
            or (page.kind == "docx" and groups.get(lines[0][0]) != merged)
            or bool(
                re.search(
                    r"(?i)\b(?:except|excluding|unless)\b|[*†]",
                    block[0] + caption + page.text[block.end() : block.end() + 160],
                )
            )
            or not caption
            and re.search(r"continued", page.text, re.IGNORECASE)
        )
        if uncertain:
            yield block.span(), []
            continue
        keys = 2 if top[0] == top[1] else 1
        if len(set(paths[keys:])) != len(paths) - keys:
            yield block.span(), []
            continue
        cells = []
        for n, row in enumerate(matrix[2:], 2):
            pos = block.start() + lines[n].start()
            subject = " ".join(row[:keys])
            for col in range(keys, len(top)):
                path = paths[col]
                units = {m[1] for s in (*path, caption) if (m := UNIT.search(s))}
                if (
                    len(units) > 1
                    or not all(row[:keys])
                    or not re.fullmatch(r"[+-]?\d+(?:\.\d+)?", row[col])
                ):
                    continue
                cells.append(
                    Cell(
                        page.source,
                        page.sha256,
                        page.page,
                        page.kind,
                        pos,
                        pos + len(lines[n][0]),
                        lines[n][0],
                        section,
                        "cell",
                        "hierarchical",
                        subject,
                        " ".join(UNIT.sub("", s).strip() for s in path),
                        row[col],
                        next(iter(units), ""),
                        caption,
                        "\n".join(m[0] for m in lines[:2]),
                        offsets[0],
                        col,
                        tuple(row[:keys]),
                        path,
                        offsets,
                        merged,
                        n - 1,
                    )
                )
        yield block.span(), cells


class ContextIndex(StructuralIndex):
    def __init__(self, pages, root):
        super().__init__(pages, root)
        from .bundle import narrative

        self.facts = list(narrative(self.records))
        self.flat_cells = self.cells.copy()
        self.uncertain = []
        for page in pages:
            # A continuation without independently recoverable scope cannot
            # borrow column names or units from a preceding page.
            if page.page > 1 and re.search(
                r"\bcontinued\b", page.text[:160], re.IGNORECASE
            ):
                self.uncertain.append((page.source, page.page, 0, len(page.text)))
                self.cells = [
                    r
                    for r in self.cells
                    if (r.source, r.page) != (page.source, page.page)
                ]
                continue
            for (start, end), cells in hierarchy(page, root):
                self.cells = [
                    c
                    for c in self.cells
                    if not (
                        c.source == page.source
                        and c.page == page.page
                        and start <= c.start < end
                    )
                ]
                self.cells.extend(cells)
                if not cells:
                    self.uncertain.append((page.source, page.page, start, end))
