from __future__ import annotations

from typing import Dict, List, Sequence

from rules.harbin import evaluate_discard_options_14


def rank_discard_options(counts14: Sequence[int]) -> List[Dict[str, object]]:
    options = evaluate_discard_options_14(counts14)
    options.sort(
        key=lambda x: (
            x["shanten"],       # lower better
            -x["ukeire"],       # higher better
            -x["wait_count"],   # higher better
            x["discard"],       # stable tie-break
        )
    )
    return options
