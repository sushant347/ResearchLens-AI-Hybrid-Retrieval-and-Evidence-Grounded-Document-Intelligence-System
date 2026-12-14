from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import re
from shutil import copyfile
from unittest.mock import Mock

import numpy as np
import pymupdf
import pytest

from app_v2 import prepare_index
from evaluate_v2 import evaluate
from rag.v2.chunks import semantic_chunks, token_windows, word_windows
from rag.v2.documents import DocumentPage, clean_text, load_corpus, ocr_page
from rag.v2.store import PersistentIndex


EXAMPLES = Path(__file__).resolve().parents[1] / 'data' / 'week02'


class FakeTokenizer:
    is_fast = True

    def __call__(self, text, **kwargs):
        matches = list(re.finditer(r'\S+', text))
        return {'input_ids': list(range(len(matches))),
                'offset_mapping': [match.span() for match in matches]}

    def num_special_tokens_to_add(self, pair=False):
        return 2


class FakeModel:
    tokenizer = FakeTokenizer()
    max_seq_length = 20

    def get_sentence_embedding_dimension(self):
        return 2


class FakeEmbedder:
    model = FakeModel()

    def __init__(self):
        self.calls = []

    def encode(self, texts):
        self.calls.append(tuple(texts))
        return np.array([[1., 0.] if 'alpha' in text.lower() else [0., 1.]
                         for text in texts], dtype=np.float32)


def page(text, source='a.txt', number=1):
    return DocumentPage(source, number, text, 'fakehash', 'txt', 'text', 'logical')


def test_clean_preserves_scripts_and_paragraphs():
    assert clean_text(' \u0928\u0947\u092a\u093e\u0932 \r\n\r\n cafe\u0301\x00 \u00adtest ') == (
        '\u0928\u0947\u092a\u093e\u0932\n\ncafé test'
    )


def test_corpus_page_kinds_order_and_errors(tmp_path):
    for fixture in EXAMPLES.iterdir():
        copyfile(fixture, tmp_path / fixture.name)
    (tmp_path / 'note.txt').write_text('Sample note', encoding='utf-8-sig')
    (tmp_path / 'bad.pdf').write_bytes(b'not a PDF')
    pages, manifest, issues = load_corpus(tmp_path)
    indexed = {(p.source, p.page): p for p in pages}
    docx = indexed['station-handover.docx', 1]
    assert docx.page_kind == 'logical' and docx.method == 'docx'
    assert docx.text.index('nickel') < docx.text.index('Quartz shelf | 42 samples')
    assert docx.text.index('Quartz shelf') < docx.text.index('every six weeks')
    assert indexed['layout-notebook.pdf', 2].page_kind == 'physical'
    assert 'Cedar gauge 27 centimeters' in indexed['layout-notebook.pdf', 2].text
    assert indexed['intake-scan.pdf', 2].text == 'Intake card'
    assert indexed['note.txt', 1].text == 'Sample note'
    assert any(item['source'] == 'bad.pdf' and item['page'] is None for item in issues)
    assert any(item['source'] == 'intake-scan.pdf' and item['page'] == 1 for item in issues)
    assert len(manifest) == 5


def test_ocr_fallback_and_mixed_pdf(tmp_path, monkeypatch):
    copyfile(EXAMPLES / 'intake-scan.pdf', tmp_path / 'scanned.pdf')
    copyfile(EXAMPLES / 'layout-notebook.pdf', tmp_path / 'digital.pdf')
    calls = []

    def ocr(pdf_page, lang, dpi):
        calls.append((pdf_page.number, lang, dpi))
        return 'Raster evidence two' if pdf_page.number else 'Raster evidence one'

    monkeypatch.setattr('rag.v2.documents.ocr_page', ocr)
    pages, _, issues = load_corpus(tmp_path, ocr=True, lang='eng+nep', dpi=150)
    assert calls == [(0, 'eng+nep', 150), (1, 'eng+nep', 150)]
    assert not issues
    assert [(p.page, p.method) for p in pages if p.source == 'scanned.pdf'] == [(1, 'ocr'), (2, 'ocr')]
    assert all(p.method == 'native' for p in pages if p.source == 'digital.pdf')


def test_ocr_failure_keeps_native_text(tmp_path, monkeypatch):
    copyfile(EXAMPLES / 'intake-scan.pdf', tmp_path / 'scanned.pdf')

    def failed(*args):
        raise RuntimeError('OCR unavailable')

    monkeypatch.setattr('rag.v2.documents.ocr_page', failed)
    pages, _, issues = load_corpus(tmp_path, ocr=True)
    assert [(p.page, p.method) for p in pages] == [(2, 'native')]
    assert any(item['page'] == 1 and item['error'].startswith('OCR:') for item in issues)


def test_ocr_can_use_bundled_engine(monkeypatch, tmp_path):
    monkeypatch.setenv('TESSDATA_PREFIX', str(tmp_path))
    monkeypatch.setattr('rag.v2.documents.which', lambda path: None)
    raster = Mock()
    raster.get_text.return_value = 'Read in the image'
    assert ocr_page(raster, 'eng', 150) == 'Read in the image'
    raster.get_textpage_ocr.assert_called_once_with(language='eng', dpi=150, full=True,
                                                   tessdata=str(tmp_path))


def test_ocr_uses_tesseract_executable_when_available(monkeypatch):
    monkeypatch.setattr('rag.v2.documents.which', lambda path: 'tesseract')

    def recognize(image, *, lang, config, timeout):
        assert image.mode == 'RGB' and image.width > 0
        assert (lang, config, timeout) == ('eng', '--dpi 150', 60)
        return 'Text from image'

    monkeypatch.setattr('rag.v2.documents.pytesseract.image_to_string', recognize)
    with pymupdf.open(EXAMPLES / 'intake-scan.pdf') as document:
        assert ocr_page(document[0], 'eng', 150) == 'Text from image'


def test_encrypted_pdf_is_reported(tmp_path):
    with pymupdf.open() as doc:
        doc.new_page().insert_text((50, 50), 'Protected text')
        doc.save(tmp_path / 'locked.pdf', encryption=pymupdf.PDF_ENCRYPT_AES_256,
                 owner_pw='example-owner', user_pw='example-reader')
    pages, manifest, issues = load_corpus(tmp_path)
    assert not pages and len(manifest) == 1
    assert 'Encrypted PDF' in issues[0]['error']


def test_token_budget_offsets_and_determinism():
    p = page('one two three four five six seven')
    chunks = token_windows(p, FakeTokenizer(), 3, 1)
    assert chunks == token_windows(p, FakeTokenizer(), 3, 1)
    assert all(chunk.token_count <= 3 for chunk in chunks)
    assert all(chunk.text == p.text[chunk.start:chunk.end] for chunk in chunks)
    assert chunks[0].start == 0 and chunks[-1].end == len(p.text)
    assert all(a.end >= b.start for a, b in zip(chunks, chunks[1:]))
    with pytest.raises(ValueError):
        token_windows(p, FakeTokenizer(), 3, 3)


def test_token_window_resumes_after_context_shrink():
    class ContextTokenizer(FakeTokenizer):
        def __call__(self, text, **kwargs):
            result = super().__call__(text, **kwargs)
            if text != 'a b c d e f' and text.startswith('a b c'):
                result['input_ids'].append(99)
            return result

    p = page('a b c d e f')
    chunks = token_windows(p, ContextTokenizer(), 3, 0)
    assert [chunk.text for chunk in chunks] == ['a b', 'c d e', 'f']


def test_semantic_boundary_and_long_sentence_budget():
    tokenizer = FakeTokenizer()
    embedder = FakeEmbedder()
    p = page('alpha facts. beta facts. one two three four five six seven eight nine ten eleven.')
    chunks = semantic_chunks(p, tokenizer, embedder, size=5, min_tokens=1, threshold=.4)
    assert chunks[0].text == 'alpha facts.'
    assert chunks[1].text == 'beta facts.'
    assert chunks[-1].text.endswith('eleven.')
    assert all(c.token_count <= 5 and c.strategy == 'semantic' for c in chunks)


def test_filters_are_applied_before_ranking(tmp_path):
    tokenizer = FakeTokenizer()
    embedder = FakeEmbedder()
    pages = [page('alpha', 'a.txt'), page('beta', 'b.txt', 2)]
    chunks = [chunk for p in pages for chunk in word_windows(p, tokenizer)]
    index = PersistentIndex.build(chunks, embedder, {'model': 'fake'})
    assert index.search('alpha', 1)[0].chunk.source == 'a.txt'
    assert index.search('alpha', 1, source='b.txt', kind='txt', page=2)[0].chunk.source == 'b.txt'
    assert index.search('alpha', 1, source='b.txt', kind='pdf', page=2) == []
    target = tmp_path / 'index'
    index.save(target)
    loaded = PersistentIndex.load(target, embedder, {'model': 'fake'})
    assert index.search('alpha', 8) == loaded.search('alpha', 8)
    with pytest.raises(ValueError, match='Stale'):
        PersistentIndex.load(target, embedder, {'model': 'different'})
    with (target / 'vectors.npy').open('ab') as file:
        file.write(b'corrupted')
    with pytest.raises(ValueError, match='checksum'):
        PersistentIndex.load(target, embedder, {'model': 'fake'})


def test_concurrent_save_publishes_one_complete_index(tmp_path):
    embedder = FakeEmbedder()
    index = PersistentIndex.build(word_windows(page('alpha'), FakeTokenizer()), embedder, {})
    target = tmp_path / 'index'
    with ThreadPoolExecutor(max_workers=2) as workers:
        saves = [workers.submit(index.save, target) for _ in range(2)]
    assert sum(save.exception() is None for save in saves) == 1
    assert sum(isinstance(save.exception(), FileExistsError) for save in saves) == 1
    assert PersistentIndex.load(target, embedder, {}).search('alpha') == index.search('alpha')


def test_cache_reuse_invalidation_and_recovery(tmp_path):
    corpus = tmp_path / 'corpus'
    artifacts = tmp_path / 'artifacts'
    corpus.mkdir()
    source = corpus / 'field.txt'
    source.write_text('alpha field notes', encoding='utf-8')
    embedder = FakeEmbedder()
    settings = dict(size=4, overlap=1, artifacts=artifacts)
    built = prepare_index(load_corpus(corpus), embedder, **settings)
    cached = prepare_index(load_corpus(corpus), embedder, **settings)
    assert cached.cached and cached.path == built.path and len(embedder.calls) == 1
    assert built.index.search('alpha') == cached.index.search('alpha')
    source.write_text('beta field notes', encoding='utf-8')
    changed = prepare_index(load_corpus(corpus), embedder, **settings)
    assert changed.path != built.path and changed.index.chunks[0].id != built.index.chunks[0].id
    new_strategy = prepare_index(load_corpus(corpus), embedder, strategy='word', **settings)
    assert new_strategy.path != changed.path
    (changed.path / 'meta.json').unlink()
    repaired = prepare_index(load_corpus(corpus), embedder, **settings)
    assert repaired.recovered and repaired.path == changed.path
    assert repaired.index.search('alpha') == changed.index.search('alpha')
    assert list(changed.path.parent.glob('.invalid-*'))
    with pytest.raises(ValueError, match='18 content tokens'):
        prepare_index(load_corpus(corpus), embedder, size=19, overlap=3, artifacts=artifacts)


def test_strict_phrase_scoring_and_alternatives():
    embedder = FakeEmbedder()
    tokenizer = FakeTokenizer()
    chunks = word_windows(page('alpha topic only'), tokenizer)
    chunks += word_windows(page('alpha actual evidence', 'other.txt'), tokenizer)
    index = PersistentIndex.build(chunks, embedder, {})
    label = dict(source='a.txt', page=1, phrase='actual evidence',
                 alternatives=[dict(source='other.txt', page=1, phrase='actual evidence')])
    questions = [dict(id='case', question='alpha', gold=[label])]
    assert evaluate(index, questions, 1)['summary']['hit'] == 0
    result = evaluate(index, questions, 2)
    assert result['summary']['recall'] == 1 and result['summary']['rr'] == .5
