"""Calibrate a simple evidence gate using only development scores."""

from dataclasses import dataclass
import math

import numpy as np

from rag.v2.store import fingerprint


FEATURE = 'max_returned_chunk_cosine_v1'
THRESHOLDS = tuple(float(x) / 40 for x in range(-40, 41))


class EvidenceGate:
    def __init__(self, index):
        self.index = index
        self.positions = {chunk.id: i for i, chunk in enumerate(index.chunks)}

    def score(self, question, hits):
        if not hits:
            return None
        # Use the same cached document vectors in sparse, dense and hybrid modes.
        query = self.index.embedder.encode([question])[0]
        rows = [self.positions[hit.chunk.id] for hit in hits]
        return float(np.clip(np.max(self.index.matrix[rows] @ query), -1, 1))


@dataclass(frozen=True)
class Threshold:
    cutoff: float
    balanced_accuracy: float
    true_positive_rate: float
    true_negative_rate: float


def choose_threshold(dev_rows, candidates=THRESHOLDS):
    rows = tuple(dev_rows)
    positive = sum(answerable for _, answerable in rows)
    negative = len(rows) - positive
    if not positive or not negative:
        raise ValueError('Development calibration needs answerable and unsupported questions')
    if any(score is not None and (not math.isfinite(score) or not -1 <= score <= 1)
           for score, _ in rows):
        raise ValueError('Evidence scores must be finite cosine values in [-1, 1]')
    results = []
    for cutoff in candidates:
        if not -1 <= cutoff <= 1:
            raise ValueError('The evidence cutoff must be in [-1, 1]')
        tpr, tnr = 0, 0
        for score, answerable in rows:
            accepted = score is not None and score >= cutoff
            tpr += accepted and answerable
            tnr += not accepted and not answerable
        tpr /= positive
        tnr /= negative
        results.append(Threshold(float(cutoff), (tpr + tnr) / 2, tpr, tnr))
    if not results:
        raise ValueError('At least one calibration cutoff is required')
    return max(results, key=lambda t: (t.balanced_accuracy, t.true_negative_rate, t.cutoff))


def gate_settings(index, retriever, k):
    return dict(feature=FEATURE, corpus=fingerprint(index.config), mode=retriever.mode, k=k,
                depth=retriever.depth if retriever.mode == 'hybrid' else None,
                constant=retriever.constant if retriever.mode == 'hybrid' else None)


def checked_cutoff(calibration, settings):
    if calibration.get('settings') != settings:
        raise ValueError('The saved calibration does not match this corpus and retrieval setup')
    cutoff = calibration.get('cutoff')
    if not isinstance(cutoff, (int, float)) or isinstance(cutoff, bool) or not -1 <= cutoff <= 1:
        raise ValueError('The saved calibration has an invalid cutoff')
    return float(cutoff)
