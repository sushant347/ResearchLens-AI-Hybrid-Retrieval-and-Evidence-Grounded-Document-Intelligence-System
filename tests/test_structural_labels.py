import pytest

from scripts.check_evaluation_inputs import read
from scripts.check_structural_labels import check_labels, verify


def test_structural_inventory():
    assert verify() == {"week06_dev": 53, "week07_dev": 84}


def test_adjacent_header_does_not_satisfy_label():
    row = read("week07_dev")[0]
    first, *others = row["required_evidence"]
    pages = {
        (first["source"], first["page"]): "\n".join(g["phrase"] for g in others),
        (first["source"], first["page"] + 1): first["phrase"],
    }
    with pytest.raises(ValueError, match=row["id"]):
        check_labels([row], pages)
