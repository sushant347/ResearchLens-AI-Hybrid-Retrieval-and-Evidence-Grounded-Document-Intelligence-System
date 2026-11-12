from rag.v2.documents import DocumentPage
from rag.v6.links import resolve
from rag.v6.structure import records


def cell(source, section, row, value, unit="kg", relation="Weight"):
    text = f"# {section}\nItem | {relation} ({unit})\n{row} | {value}"
    return list(
        records(DocumentPage(source, 1, text, source, "txt", "text", "logical"))
    )[-1]


def test_signed_comparison_and_both_citations():
    pool = [cell("a", "East", "X1", "-4"), cell("b", "West", "X2", "3")]
    q = "Compare the weight of X1 with the weight of X2"
    result = resolve(q, pool, {r.id for r in pool})
    assert result["answer"] == "-7 kg" and len(result["evidence"]) == 2
    assert not resolve(q, pool, {pool[0].id})["accepted"]
    for other in [
        cell("b", "West", "X2", "3", "g"),
        cell("b", "West", "X2", "3", "kg", "Pressure"),
    ]:
        assert not resolve(q, [pool[0], other], {pool[0].id, other.id})["accepted"]


def test_no_silent_scope_or_version_join():
    a, b = cell("a", "East", "X1", "7"), cell("b", "West", "X1", "12")
    ids = {a.id, b.id}
    assert resolve("Weight of X1", [a, b], ids)["reason"] == "CONFLICT"
    assert resolve("Weight of X1 in West", [a, b], ids)["answer"] == "12 kg"
    assert not resolve("Weight of X1 in East 2020", [a, b], ids)["accepted"]
    assert not resolve("Weight of Y1", [a, b], ids)["accepted"]
