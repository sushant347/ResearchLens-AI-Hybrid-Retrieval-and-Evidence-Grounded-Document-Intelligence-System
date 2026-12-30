"""Extractive CPU QA with a per-window CLS null baseline."""
from time import perf_counter

import numpy as np

MODEL = "deepset/minilm-uncased-squad2"
REVISION = "934656cdda79824eabf503ed56e15c01ddbdbe3f"


def best_span(start, end, offsets, segments):
    valid = np.flatnonzero(np.array([s == 1 for s in segments]))
    if not len(valid):
        raise ValueError("empty_context")
    scores = start[valid, None] + end[valid]
    distance = valid[None, :] - valid[:, None]
    scores[(distance < 0) | (distance >= 32)] = -np.inf
    i, j = np.unravel_index(scores.argmax(), scores.shape)
    raw, null = float(scores[i, j]), float(start[0] + end[0])
    if not np.isfinite([raw, null]).all():
        raise ValueError("invalid_logits")
    return dict(start=int(offsets[valid[i]][0]), end=int(offsets[valid[j]][1]),
                score=raw, null=null, margin=raw-null)


class Answerability:
    def __init__(self):
        start = perf_counter()
        import torch
        from transformers import AutoModelForQuestionAnswering, AutoTokenizer

        self.torch = torch
        self.tokenizer = AutoTokenizer.from_pretrained(MODEL, revision=REVISION)
        self.model = AutoModelForQuestionAnswering.from_pretrained(
            MODEL, revision=REVISION, use_safetensors=True).cpu().eval()
        self.load_seconds = perf_counter() - start

    def predict(self, question, chunks, budget):
        if not chunks:
            return []
        if budget not in (256, 384) or len(self.tokenizer.encode(question)) > budget-68:
            raise ValueError("invalid_token_budget")
        batch = self.tokenizer([question]*len(chunks), [c.text for c in chunks],
                               max_length=budget, stride=64, truncation="only_second",
                               return_offsets_mapping=True, return_overflowing_tokens=True,
                               padding=True, return_tensors="pt")
        mapping = batch.pop("overflow_to_sample_mapping").tolist()
        offsets = batch.pop("offset_mapping").numpy()
        with self.torch.inference_mode():
            output = self.model(**batch)
        spans = {}
        for i, index in enumerate(mapping):
            c = chunks[index]
            span = best_span(output.start_logits[i].numpy(), output.end_logits[i].numpy(),
                             offsets[i], batch.sequence_ids(i))
            a, b = span["start"], span["end"]
            key = (c.id, a, b)
            if key not in spans or spans[key]["margin"] < span["margin"]:
                spans[key] = dict(span, chunk=c.id, text=c.text[a:b])
        return sorted(spans.values(), key=lambda s: -s["margin"])
