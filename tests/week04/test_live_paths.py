"""Runs the model code paths with stand-in models; checks wiring, not quality."""
import json
import sys
from types import SimpleNamespace
import zlib

import numpy as np

import evaluate_v4
import rag.embeddings
from app_v4 import WordTokenizer
from rag.v4.reranker import PairReranker


class Tokenizer(WordTokenizer):
    is_fast = True

    def num_special_tokens_to_add(self, pair=False):
        return 2


class Embedder:
    model = SimpleNamespace(tokenizer=Tokenizer(), max_seq_length=256,
                            get_sentence_embedding_dimension=lambda: 64)

    def encode(self, texts):
        out = np.zeros((len(texts), 64), dtype=np.float32)
        for row, text in zip(out, texts):
            for word in text.lower().split():
                row[zlib.crc32(word.encode()) % 64] += 1
        return out / np.linalg.norm(out, axis=1, keepdims=True)


class Model:
    def predict(self, pairs, **_):
        return [len(set(q.lower().split()) & set(t.lower().split())) for q, t in pairs]


def test_tune_freeze_then_test_split(tmp_path, monkeypatch):
    monkeypatch.setattr(rag.embeddings, 'Embedder', Embedder)
    monkeypatch.setattr(PairReranker, 'load', classmethod(lambda cls, revision=None: cls(Model())))
    config = tmp_path / 'c.json'
    config.write_text('{}')
    root = evaluate_v4.Path(__file__).resolve().parents[2]
    monkeypatch.chdir(tmp_path)
    for split, extra in (('dev', ['--tune', '--freeze']), ('test', [])):
        out = tmp_path / f'{split}.json'
        monkeypatch.setattr(sys, 'argv', [
            'x', '--split', split, '--config', str(config), '--output', str(out), '--repeats', '1',
            '--benchmark', str(root / 'data/eval/week04.json'), '--data', str(root / 'data/week04'), *extra])
        evaluate_v4.main()
        report = json.loads(out.read_text())
        assert {'E6_cosine_gate', 'E7_verifier'} <= report.keys()
        assert 'E5_rrf_rerank' in report['runs']
