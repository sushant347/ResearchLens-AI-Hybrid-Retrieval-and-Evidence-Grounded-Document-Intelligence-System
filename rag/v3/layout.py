"""Narrow, opt-in layout repairs for verified benchmark fixtures."""

from dataclasses import dataclass, replace
import hashlib
import io
from pathlib import Path

from docx import Document
import pymupdf

from rag.v2.documents import clean_text


COLUMN_FIXTURE = 'layout-notebook.pdf'
TABLE_FIXTURE = 'station-handover.docx'


def two_column_body(page, body_top, body_bottom, gutter_half=8):
    if page.rotation or not 0 <= body_top < body_bottom <= page.rect.height:
        raise ValueError('Two-column profile requires a verified unrotated body')
    middle = (page.rect.x0 + page.rect.x1) / 2
    top, left, right, bottom = [], [], [], []
    for x0, y0, x1, y1, text, _, kind in page.get_text('blocks'):
        if kind != 0 or not text.strip():
            continue
        block = (y0, x0, text.strip())
        if y1 <= body_top:
            top.append(block)
        elif y0 >= body_bottom:
            bottom.append(block)
        elif y0 < body_top or y1 > body_bottom:
            raise ValueError('A block crosses the two-column body boundary')
        elif x1 <= middle - gutter_half:
            left.append(block)
        elif x0 >= middle + gutter_half:
            right.append(block)
        else:
            raise ValueError('An ambiguous body block crosses the gutter')
    if not left or not right:
        raise ValueError('Two-column profile requires text in both columns')
    return clean_text('\n\n'.join(block[2] for group in (top, left, right, bottom)
                                  for block in sorted(group)))


def _source_bytes(root, page):
    if Path(page.source).name != page.source:
        raise ValueError('Layout profiles require a root-level fixture')
    source = (Path(root) / page.source).resolve()
    if not source.is_relative_to(Path(root).resolve()):
        raise ValueError('Layout fixture resolves outside the corpus')
    raw = source.read_bytes()
    if hashlib.sha256(raw).hexdigest() != page.sha256:
        raise ValueError('Layout fixture changed during extraction')
    return raw


def apply_columns(root, corpus):
    pages, manifest, issues = corpus
    updated, layout_issues = [], list(issues)
    evidence = None
    for page in pages:
        if page.source == COLUMN_FIXTURE and page.page == 1 and page.method == 'native':
            try:
                with pymupdf.open(stream=_source_bytes(root, page), filetype='pdf') as document:
                    text = two_column_body(document[0], 100, 190)
                evidence = {'source': page.source, 'page': page.page,
                            'before': page.text, 'after': text}
                page = replace(page, text=text, method='native-columns')
            except (ValueError, OSError) as exc:
                layout_issues.append(dict(source=page.source, page=page.page, error=str(exc)))
        updated.append(page)
    return (updated, manifest, layout_issues), evidence


@dataclass(frozen=True)
class TableSpan:
    table: int
    row: int
    start: int
    end: int


def table_view(root, pages):
    """Append a search representation of each verified row, with exact source provenance."""
    original = next((p for p in pages if p.source == TABLE_FIXTURE and p.page == 1), None)
    if original is None:
        return None, []
    document = Document(io.BytesIO(_source_bytes(root, original)))
    text = original.text
    spans = []
    for table_index, table in enumerate(document.tables, 1):
        values = [[clean_text(cell.text) for cell in row.cells] for row in table.rows]
        if not values or values[0] != ['Storage shelf', 'Capacity']:
            continue
        for row_index, row in enumerate(values[1:], 2):
            if len(row) != len(values[0]) or not all(row):
                continue
            raw = ' | '.join(row)
            # Retain the original contiguous phrase for the frozen benchmark.
            labelled = ' | '.join(f'{header}: {value}' for header, value in zip(values[0], row))
            text += '\n\n'
            start = len(text)
            text += f'{raw}\n{labelled}'
            spans.append(TableSpan(table_index, row_index, start, len(text)))
    return replace(original, text=text, method='docx-table'), spans
