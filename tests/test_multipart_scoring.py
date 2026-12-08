from types import SimpleNamespace

from evaluate_v4 import score
from scripts.check_evaluation_inputs import read


def test_cover_each_required_phrase_on_the_correct_page():
    gold = next(
        r["required_evidence"]
        for r in read("week05_confirmatory")
        if len(r["required_evidence"]) == 2
    )
    a, b = [
        SimpleNamespace(source=g["source"], page=g["page"], text=g["phrase"])
        for g in gold
    ]
    wrong = SimpleNamespace(source=b.source, page=b.page + 1, text=b.text)
    partial = score([a, a, wrong], gold)
    assert partial["recall"] == 0.5 and not partial["complete"]
    assert score([a, b], gold)["complete"]
