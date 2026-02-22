#!/usr/bin/env python3
from __future__ import annotations

import argparse
import os
import random
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from rules.harbin_official import TILE_TYPES, check_win_14, hand_to_text, parse_hand, waiting_tiles_for_13


def random_hand(n: int) -> tuple[int, ...]:
    deck: list[int] = []
    for i in range(TILE_TYPES):
        deck.extend([i] * 4)
    picked = random.sample(deck, n)
    counts = [0] * TILE_TYPES
    for x in picked:
        counts[x] += 1
    return tuple(counts)


def print_result_for_hand(counts: tuple[int, ...]) -> None:
    n = sum(counts)
    print(f"hand={hand_to_text(counts)}")
    print(f"tiles={n}")
    if n == 14:
        detail = check_win_14(counts)
        if detail.ok:
            print(
                "result=WIN "
                f"pair={detail.pair_tile} seq={detail.sequence_melds} trip={detail.triplet_melds}"
            )
        else:
            print(f"result=NOT_WIN reason={detail.reason}")
    elif n == 13:
        waits = waiting_tiles_for_13(counts)
        print("waits=" + (" ".join(waits) if waits else "-"))
    else:
        raise SystemExit("hand must be 13 or 14 tiles")


def main() -> None:
    p = argparse.ArgumentParser(description="Harbin Mahjong official-style rule demo")
    p.add_argument("--hand", required=False, help='tiles like "1w 2w 3w 4w 5w 6w 7w 8w 9w 1t 1t 1t z z"')
    p.add_argument("--demo", action="store_true", help="Run random demo: 5x14-tile and 5x13-tile samples")
    args = p.parse_args()

    if args.demo:
        print("=== random 14-tile samples (5) ===")
        for i in range(1, 6):
            print(f"[14-{i}]")
            print_result_for_hand(random_hand(14))
        print("=== random 13-tile samples (5) ===")
        for i in range(1, 6):
            print(f"[13-{i}]")
            print_result_for_hand(random_hand(13))
        return

    if not args.hand:
        raise SystemExit("use --hand for single case, or --demo for random samples")
    print_result_for_hand(parse_hand(args.hand))


if __name__ == "__main__":
    main()
