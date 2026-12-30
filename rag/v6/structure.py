"""Conservative sidecar over cleaned Week 2 pages. Offsets are page-relative."""

import re
from dataclasses import dataclass

from rag.v3.sparse import BM25

HEADING = re.compile(r"^(#{1,6}|\d+(?:\.\d+)*\.?)\s+([A-Z].{1,95})$")
UNIT = re.compile(r"\(([A-Za-z°%/]+)\)$")


@dataclass(frozen=True)
class Record:
    source: str
    sha256: str
    page: int
    kind: str
    start: int
    end: int
    original: str
    section: tuple
    block: str
    status: str
    subject: str = ""
    relation: str = ""
    value: str = ""
    unit: str = ""
    caption: str = ""
    header: str = ""
    header_start: int = -1
    column: int = -1

    @property
    def id(self):
        return f"{self.source}:{self.sha256}:p{self.page}:{self.start}-{self.end}:c{self.column}"

    @property
    def text(self):
        if self.block == "cell":
            return " ".join(
                (
                    *self.section,
                    self.caption,
                    self.subject,
                    self.relation,
                    self.value,
                    self.unit,
                )
            )
        return " ".join((*self.section, self.original))


def records(page):
    section = []
    caption = ""
    headers = []
    header_start = -1
    for match in re.finditer(r"[^\n]+", page.text):
        line = match[0]
        start, end = match.span()
        base = (page.source, page.sha256, page.page, page.kind, start, end, line)
        heading = HEADING.fullmatch(line)
        if "|" in line:
            cells = [cell.strip() for cell in line.strip("|").split("|")]
            if not headers:
                headers, header_start = cells, start
                header = line
                continue
            if cells == headers:
                header_start, header = start, line
                continue
            ambiguous = (
                len(cells) != len(headers)
                or len({h.casefold() for h in headers}) != len(headers)
                or not all(headers + cells)
                or page.method == "ocr"
                or any(re.fullmatch(r"[+-]?\d+(?:\.\d+)?", h) for h in headers[1:])
            )
            if ambiguous:
                yield Record(*base, tuple(section), "table", "uncertain")
                continue
            for col, (label, value) in enumerate(zip(headers[1:], cells[1:]), 1):
                unit = UNIT.search(label) or UNIT.search(caption)
                yield Record(
                    *base,
                    tuple(section),
                    "cell",
                    "aligned",
                    cells[0],
                    UNIT.sub("", label).strip(),
                    value,
                    unit[1] if unit else "",
                    caption,
                    header,
                    header_start,
                    col,
                )
            continue
        headers = []
        caption = ""
        if heading:
            prefix, title = heading.groups()
            level = (
                len(prefix)
                if prefix.startswith("#")
                else prefix.rstrip(".").count(".") + 1
            )
            section = section[: level - 1] + [title]
            block = "heading"
        elif re.match(r"^(table|figure)\s+\d+", line, re.IGNORECASE):
            caption = line
            block = "caption"
        else:
            block = "list" if re.match(r"[-•*]\s", line) else "paragraph"
        uncertain = page.method == "ocr" or bool(re.search(r"(?:\s+\d+){3,}", line))
        yield Record(
            *base, tuple(section), block, "uncertain" if uncertain else "native"
        )


class StructuralIndex:
    def __init__(self, pages, root=None):
        self.records = [r for p in pages for r in records(p)]
        if root:
            from .pdf import native_grids

            self.records.extend(native_grids(root, pages))
        self.cells = [r for r in self.records if r.block == "cell"]
        self.searcher = BM25(self.records) if self.records else None

    def search(self, question):
        return self.searcher.search(question, 10) if self.searcher else []
