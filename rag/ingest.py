from dataclasses import dataclass
from pathlib import Path
import warnings

from pypdf import PdfReader


@dataclass(frozen=True)
class Page:
    source: str
    page: int
    text: str


def load_documents(root: str | Path) -> list[Page]:
    root = Path(root)
    if not root.is_dir():
        raise FileNotFoundError(root)
    pages = []
    for path in sorted(root.rglob('*')):
        if not path.is_file():
            continue
        source = path.relative_to(root).as_posix()
        if path.suffix.lower() == '.txt':
            text = path.read_text(encoding='utf-8').strip()
            if text:
                pages.append(Page(source, 1, text))
        elif path.suffix.lower() == '.pdf':
            reader = PdfReader(path)
            for number, page in enumerate(reader.pages, start=1):
                text = (page.extract_text() or '').strip()
                if text:
                    pages.append(Page(source, number, text))
                else:
                    warnings.warn(f'No extractable text: {source}, page {number}',
                                  stacklevel=2)
    if not pages:
        raise ValueError('No extractable documents found.')
    return pages
