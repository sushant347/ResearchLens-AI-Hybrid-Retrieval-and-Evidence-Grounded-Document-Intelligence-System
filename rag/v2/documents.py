"""Extract source pages and record their provenance from one snapshot of each file."""

from dataclasses import dataclass
import hashlib
import io
import os
from pathlib import Path
import re
from shutil import which
import unicodedata

from docx import Document
from docx.table import Table
import pymupdf
import pytesseract
from PIL import Image


SUPPORTED_KINDS = {'pdf', 'txt', 'docx'}
PARSER_VERSION = 1
OCR_MIN_NATIVE_CHARS = 40
OCR_DEFAULT_DPI = 200


@dataclass(frozen=True)
class DocumentPage:
    source: str
    page: int
    text: str
    sha256: str
    kind: str
    method: str
    page_kind: str


def clean_text(text: str) -> str:
    text = unicodedata.normalize('NFC', text)
    text = text.replace('\r\n', '\n').replace('\r', '\n')
    text = text.replace('\x00', '').replace('\u00ad', '')
    lines = [re.sub(r'[ \t]+', ' ', line).strip() for line in text.split('\n')]
    return re.sub(r'\n{3,}', '\n\n', '\n'.join(lines)).strip()


def ocr_page(page: pymupdf.Page, lang='eng', dpi=OCR_DEFAULT_DPI) -> str:
    if not which(pytesseract.pytesseract.tesseract_cmd):
        data = os.environ.get('TESSDATA_PREFIX')
        if not data:
            raise RuntimeError('Install Tesseract or point TESSDATA_PREFIX at its language files')
        layer = page.get_textpage_ocr(language=lang, dpi=dpi, full=True, tessdata=data)
        return page.get_text('text', textpage=layer, sort=True)
    pix = page.get_pixmap(dpi=dpi, alpha=False)
    with Image.frombytes('RGB', (pix.width, pix.height), pix.samples) as image:
        return pytesseract.image_to_string(image, lang=lang, config=f'--dpi {dpi}', timeout=60)


def _docx_text(raw: bytes) -> str:
    document = Document(io.BytesIO(raw))
    parts = []
    for block in document.iter_inner_content():
        if isinstance(block, Table):
            parts.extend(' | '.join(cell.text for cell in row.cells) for row in block.rows)
        else:
            parts.append(block.text)
    return '\n\n'.join(parts)


def _extract(raw: bytes, kind: str, ocr: bool, lang: str, dpi: int):
    if kind == 'txt':
        yield 1, clean_text(raw.decode('utf-8-sig')), 'text', 'logical', None
    elif kind == 'docx':
        yield 1, clean_text(_docx_text(raw)), 'docx', 'logical', None
    else:
        with pymupdf.open(stream=raw, filetype='pdf') as document:
            if document.needs_pass:
                raise ValueError('Encrypted PDF requires a password')
            for number, page in enumerate(document, 1):
                text, method, issue = clean_text(page.get_text('text', sort=True)), 'native', None
                if ocr and len(text) < OCR_MIN_NATIVE_CHARS:
                    try:
                        candidate = clean_text(ocr_page(page, lang, dpi))
                        if len(candidate) > len(text):
                            text, method = candidate, 'ocr'
                    except Exception as exc:
                        # An external OCR failure should preserve native evidence on this page.
                        issue = f'OCR: {exc}'
                yield number, text, method, 'physical', issue


def load_corpus(root, ocr=False, lang='eng', dpi=OCR_DEFAULT_DPI):
    root = Path(root).resolve()
    if not root.is_dir():
        raise FileNotFoundError(root)
    if dpi <= 0:
        raise ValueError('OCR DPI must be positive')
    pages, manifest, issues = [], [], []
    for path in sorted(root.rglob('*')):
        kind = path.suffix.lower().lstrip('.')
        if kind not in SUPPORTED_KINDS or path.is_symlink() or not path.is_file():
            continue
        source = path.relative_to(root).as_posix()
        if not path.resolve().is_relative_to(root):
            issues.append({'source': source, 'page': None, 'error': 'Path outside corpus'})
            continue
        try:
            raw = path.read_bytes()
            digest = hashlib.sha256(raw).hexdigest()
            manifest.append({'source': source, 'sha256': digest, 'bytes': len(raw), 'kind': kind})
            for number, text, method, page_kind, issue in _extract(raw, kind, ocr, lang, dpi):
                if issue:
                    issues.append({'source': source, 'page': number, 'error': issue})
                if text:
                    pages.append(DocumentPage(source, number, text, digest, kind, method, page_kind))
                else:
                    issues.append({'source': source, 'page': number, 'error': 'No extractable text'})
        except Exception as exc:
            # Isolate malformed documents and retain the rest of the corpus.
            issues.append({'source': source, 'page': None, 'error': str(exc)})
    return pages, manifest, issues
