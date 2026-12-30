"""ResearchLens Week 4 search with reranking and evidence verification."""
import argparse
from contextlib import ExitStack
from dataclasses import replace
import json
from pathlib import Path
import re
from time import perf_counter

from rag.v2.chunks import token_windows
from rag.v2.documents import load_corpus
from rag.v3.sparse import BM25
from rag.v4.citations import answer
from rag.v4.contracts import Config
from rag.v4.pipeline import Pipeline
from rag.v4.reranker import PairReranker


class WordTokenizer:
    """Model-free chunking for --offline runs (words, not model tokens)."""
    def __call__(self, text, return_offsets_mapping=False, **_):
        spans = [m.span() for m in re.finditer(r'\S+', text)]
        return {'input_ids': spans, 'offset_mapping': spans}


def offline_chunks(data, size=60, overlap=10):
    pages = load_corpus(data, False)[0]
    return [c for p in pages for c in token_windows(p, WordTokenizer(), size, overlap)]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data', type=Path, required=True)
    p.add_argument('--question', help='omit for an interactive session')
    p.add_argument('--config', type=Path)
    p.add_argument('--profile', choices=('stable', 'experimental'))
    p.add_argument('--mode', choices=('sparse', 'dense', 'hybrid', 'auto'))
    p.add_argument('--candidate-depth', type=int)
    p.add_argument('--top-k', type=int)
    p.add_argument('--rerank', action='store_true')
    p.add_argument('--gate', action=argparse.BooleanOptionalAction, default=True)
    p.add_argument('--source')
    p.add_argument('--kind', choices=('txt', 'pdf', 'docx'))
    p.add_argument('--page', type=int)
    p.add_argument('--answer-mode', choices=('extractive', 'ollama'), default='extractive')
    p.add_argument('--model', help='Ollama model tag')
    p.add_argument('--offline', action='store_true', help='BM25 only, no model downloads')
    p.add_argument('--trace', action='store_true', help='print IDs and timings, no text')
    a = p.parse_args()
    if a.answer_mode == 'ollama' and not (a.model and a.gate):
        p.error('ollama needs --model and the gate enabled')
    try:
        profile = a.profile or ('experimental' if a.offline or a.rerank or a.mode in ('dense', 'hybrid', 'auto')
                                else 'stable')
        path = a.config or Path('configs/week04.json' if profile == 'stable'
                                else 'configs/week04_experimental.json')
        cfg = Config.load(path)
        changes = dict(mode='sparse' if a.offline else a.mode, depth=a.candidate_depth,
                       top_k=a.top_k, rerank=a.rerank or None)
        cfg = replace(cfg, **{k: v for k, v in changes.items() if v is not None})
        if a.offline and cfg.rerank:
            p.error('--offline cannot rerank')
        if a.offline and cfg.gate_profile == 'cosine' and a.gate:
            p.error('the stable cosine gate requires embeddings; use --profile experimental or --no-gate')
        if a.page is not None and a.page < 1:
            p.error('page must be positive')
        with ExitStack() as stack:
            dense = cosine = None
            if a.offline:
                chunks = offline_chunks(a.data)
            else:
                from rag.embeddings import Embedder
                from rag.v3.dense import QdrantDense
                from rag.v3.pipeline import prepare
                from rag.v3.gate import EvidenceGate
                index = prepare(a.data, load_corpus(a.data, True, 'eng', 200), Embedder()).index
                chunks = index.chunks
                if cfg.gate_profile == 'cosine':
                    cosine = EvidenceGate(index)
                if cfg.mode != 'sparse':
                    dense = stack.enter_context(QdrantDense(index))
            reranker = None
            if cfg.rerank:
                try:
                    reranker = PairReranker.load(cfg.reranker_revision)
                except (ImportError, OSError, RuntimeError, ValueError) as exc:
                    print(f'Reranker unavailable, using retrieval order: {exc}')
            pipe = Pipeline(cfg, BM25(chunks), dense, reranker)
            filters = {k: v for k, v in dict(source=a.source, kind=a.kind, page=a.page).items()
                       if v is not None}
            print(f'Profile: {cfg.gate_profile}; retrieval: {cfg.mode}')
            while True:
                try:
                    q = a.question.strip() if a.question is not None else input('Question (blank to exit): ').strip()
                except (EOFError, KeyboardInterrupt):
                    break
                if not q:
                    break
                hits, verdict, trace = pipe.run(q, gate=a.gate, **filters)
                response_started = perf_counter()
                response_mode = 'excerpts'
                if a.gate and cosine is not None:
                    from rag.v3.hybrid import Result
                    from rag.generation import ABSTAIN

                    score = cosine.score(q, [Result(c, 0.) for c in hits])
                    accepted = score is not None and score >= cfg.cosine_threshold
                    trace['cosine_gate'] = {'score': score, 'accepted': accepted}
                    if not accepted:
                        print(ABSTAIN)
                        hits = []
                        response_mode = 'abstain'
                    elif a.answer_mode == 'ollama':
                        text, how = answer(q, hits, verdict, a.model)
                        response_mode = how
                        print(f'[{how}: {verdict.reason}]\n{text}')
                        hits = [c for c in hits if c.id in verdict.evidence_ids]
                    else:
                        print('Retrieved excerpts passing the Week 3 cosine gate (unverified claims)')
                        for i, c in enumerate(hits, 1):
                            print(f'[S{i}] {c.text}')
                elif a.gate:
                    text, how = answer(q, hits, verdict, a.model if a.answer_mode == 'ollama' else None)
                    response_mode = how
                    print(f'[{how}: {verdict.reason}]\n{text}')
                    hits = [c for c in hits if c.id in verdict.evidence_ids]
                else:
                    print('Unverified excerpts')
                    for c in hits:
                        print(c.text)
                for i, c in enumerate(hits, 1):
                    print(f'  S{i}: {c.source}, page {c.page}, chars {c.start}-{c.end}')
                if a.trace:
                    trace['answer_mode'] = response_mode
                    trace['answer_output_ms'] = (perf_counter() - response_started) * 1000
                    print(json.dumps(trace, indent=2))
                if a.question is not None:
                    break
    except (ValueError, OSError, RuntimeError, ImportError) as exc:
        p.exit(1, f'Could not run: {exc}\n')


if __name__ == '__main__':
    main()
