from pathlib import Path
from shutil import copyfile
from unittest.mock import MagicMock, Mock

import numpy as np
import pytest
import requests

import app
from rag.ingest import Page, load_documents
from rag.chunking import Chunk, chunk_pages
from rag.retrieval import VectorIndex, Hit
from rag.generation import (ABSTAIN, extractive_answer, select_evidence,
                            valid_citation_ids, build_prompt, ollama_answer)
from evaluate import retrieval_metrics


class FakeEmbedder:
    def encode(self, texts):
        vectors = {'apple': [1, 0], 'car': [0, 1], 'fruit': [1, 0]}
        return np.array([vectors[t] for t in texts], dtype=np.float32)


def sample_index():
    chunks = [Chunk('a', 'fruit.txt', 1, 'apple'),
              Chunk('b', 'vehicle.txt', 1, 'car')]
    return VectorIndex(chunks, FakeEmbedder())


def test_ingestion(tmp_path):
    (tmp_path / 'a.txt').write_text('hello world', encoding='utf-8')
    pages = load_documents(tmp_path)
    assert pages == [Page('a.txt', 1, 'hello world')]


def test_empty_ingestion(tmp_path):
    with pytest.raises(ValueError):
        load_documents(tmp_path)


def test_pdf_physical_pages(tmp_path):
    source = Path(__file__).parent / 'fixtures' / 'two-pages.pdf'
    folder = tmp_path / 'nested'
    folder.mkdir()
    copyfile(source, folder / 'source.PDF')
    assert load_documents(tmp_path) == [
        Page('nested/source.PDF', 1, 'Page 1 evidence: an observatory records starlight.'),
        Page('nested/source.PDF', 2, 'Page 2 evidence: a rain gauge measures rainfall.'),
    ]


def test_chunking():
    chunks = chunk_pages([Page('a.txt', 1, 'one two three four five')], 3, 1)
    assert [c.text for c in chunks] == ['one two three', 'three four five']
    assert len({c.id for c in chunks}) == 2
    assert all(c.page == 1 for c in chunks)


@pytest.mark.parametrize('size, overlap', [(0, 0), (3, 3), (3, -1)])
def test_invalid_chunking(size, overlap):
    with pytest.raises(ValueError):
        chunk_pages([], size, overlap)


def test_exact_window_no_duplicate():
    assert len(chunk_pages([Page('x', 1, 'one two three')], 3, 1)) == 1


def test_retrieval_order():
    hits = sample_index().search('fruit', 10)
    assert [h.chunk.id for h in hits] == ['a', 'b']
    assert hits[0].score == pytest.approx(1.0)


def test_retrieval_preserves_index_order_for_ties():
    chunks = [Chunk('b', 'fruit.txt', 2, 'apple'), Chunk('a', 'fruit.txt', 1, 'apple')]
    assert [h.chunk.id for h in VectorIndex(chunks, FakeEmbedder()).search('fruit')] == [
        'b', 'a',
    ]


def test_invalid_queries():
    index = sample_index()
    with pytest.raises(ValueError):
        index.search('')
    with pytest.raises(ValueError):
        index.search('fruit', 0)


def test_threshold():
    hits = sample_index().search('fruit', 2)
    assert len(select_evidence(hits, 0.5)) == 1
    assert extractive_answer([]) == ABSTAIN


def test_citations():
    assert valid_citation_ids('An apple is a fruit [S1].', 2)
    assert not valid_citation_ids('Unknown [S3].', 2)
    assert not valid_citation_ids('No citation.', 2)
    assert not valid_citation_ids('Mixed [S1] and malformed [S01].', 2)
    assert valid_citation_ids(ABSTAIN, 0)


def test_prompt_contains_evidence():
    hit = sample_index().search('fruit', 1)
    prompt = build_prompt('What is a fruit?', hit)
    assert 'apple' in prompt and 'S1' in prompt


@pytest.fixture
def ollama_session(monkeypatch):
    session = MagicMock()
    monkeypatch.setattr('rag.generation.requests.Session', session)
    return session.return_value.__enter__.return_value


def test_ollama_validates_response_and_skips_request_without_evidence(ollama_session):
    response = Mock()
    ollama_session.post.return_value = response
    assert ollama_answer('What is a fruit?', [], 'test-model') == ABSTAIN
    ollama_session.post.assert_not_called()
    hits = sample_index().search('fruit', 1)
    response.json.return_value = {'response': 'Apple [S1].'}
    assert ollama_answer('What is a fruit?', hits, 'test-model') == 'Apple [S1].'
    assert ollama_session.post.call_args.args[0] == 'http://localhost:11434/api/generate'
    assert ollama_session.trust_env is False
    assert ollama_session.post.call_args.kwargs['allow_redirects'] is False
    response.json.return_value = {'response': 'Apple [S2].'}
    assert ollama_answer('What is a fruit?', hits, 'test-model') == ABSTAIN
    response.json.return_value = {'response': None}
    with pytest.raises(ValueError, match='answer text'):
        ollama_answer('What is a fruit?', hits, 'test-model')


def test_cli_falls_back_to_evidence_with_source_mapping(
    monkeypatch, capsys, tmp_path, ollama_session,
):
    (tmp_path / 'fruit.txt').write_text('apple', encoding='utf-8')
    monkeypatch.setattr(app, 'Embedder', FakeEmbedder)
    monkeypatch.setattr('sys.argv', [
        'app.py', '--data', str(tmp_path), '--question', 'fruit', '--model', 'test-model',
    ])
    ollama_session.post.side_effect = requests.ConnectionError('test failure')
    app.main()
    output = capsys.readouterr().out
    assert 'Generation unavailable' in output
    assert '[S1] apple' in output
    assert '[S1] fruit.txt, page 1, similarity=1.000' in output


def test_retrieval_metrics():
    hits = sample_index().search('fruit', 2)
    assert retrieval_metrics(hits, [['vehicle.txt', 1]]) == {
        'hit': 1.0, 'recall': 1.0, 'rr': 0.5}
    assert retrieval_metrics(hits[:1], [['fruit.txt', 1], ['vehicle.txt', 1]]) == {
        'hit': 1.0, 'recall': 0.5, 'rr': 1.0}
    duplicate = [hits[0], hits[0]]
    assert retrieval_metrics(duplicate, [['fruit.txt', 1]])['recall'] == 1.0
