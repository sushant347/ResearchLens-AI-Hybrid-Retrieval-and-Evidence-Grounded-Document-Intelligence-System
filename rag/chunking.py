from dataclasses import dataclass

from .ingest import Page


@dataclass(frozen=True)
class Chunk:
    id: str
    source: str
    page: int
    text: str


def chunk_pages(pages: list[Page], size: int = 180,
                overlap: int = 30) -> list[Chunk]:
    if size <= 0 or not 0 <= overlap < size:
        raise ValueError('Require size > 0 and 0 <= overlap < size')
    chunks = []
    for page in pages:
        words = page.text.split()
        for start in range(0, len(words), size - overlap):
            end = min(start + size, len(words))
            chunks.append(Chunk(
                id=f'{page.source}:{page.page}:{start}',
                source=page.source, page=page.page,
                text=' '.join(words[start:end])))
            if end == len(words):
                break
    return chunks
