"""Reproduce research and release checks from the repository without network access."""

import argparse
from pathlib import Path

from scripts import (
    check_abstentions,
    check_reader_outcomes,
    check_release_history,
    check_splits,
    check_structural_labels,
    check_week11_metrics,
)


def run(report=None):
    check_splits.verify()
    labels = check_structural_labels.verify()
    readers = check_reader_outcomes.verify()
    abstentions = check_abstentions.verify()
    check_release_history.run(report)
    check_week11_metrics.main()
    print(
        f"Week 5 split isolation passed. Resolved {sum(labels.values())} structural labels."
    )
    print(
        f"Week 7 archived margin 3 reader: {readers['3'][0]} grounded, {readers['3'][1]} unsupported acceptances."
    )
    print(
        f"Week 8 E5 abstained on {abstentions[0]} supported and {abstentions[1]} unsupported cases."
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--compare", type=Path, help="Also compare a new local parity report"
    )
    run(parser.parse_args().compare)
