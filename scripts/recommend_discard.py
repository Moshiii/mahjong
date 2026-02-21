#!/usr/bin/env python3
from __future__ import annotations

import argparse
import os
import random
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from ai.policy_v1 import rank_discard_options
from engine.tiles import TILE_TYPES, hand_to_pretty, index_to_tile, parse_hand, total_tiles
from rules.harbin import reducing_draws_for_13


def random_hand_14(rng: random.Random) -> tuple[int, ...]:
    # 28 tile types, each with 4 copies.
    deck = []
    for idx in range(TILE_TYPES):
        deck.extend([idx] * 4)
    picked = rng.sample(deck, 14)
    counts = [0] * TILE_TYPES
    for idx in picked:
        counts[idx] += 1
    return tuple(counts)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Recommend discard for Harbin Mahjong 14-tile hand."
    )
    mode = parser.add_mutually_exclusive_group(required=False)
    mode.add_argument(
        "--hand",
        required=False,
        help='14-tile hand, e.g. "1w1w2w3w4w5t6t7t3b4b5b7b7bz"',
    )
    mode.add_argument(
        "--deal",
        action="store_true",
        help="Deal one random 14-tile hand and analyze it (replacement for --hand).",
    )
    parser.add_argument(
        "--topk",
        type=int,
        default=3,
        help="How many top discard options to print. default=3",
    )
    parser.add_argument(
        "--samples",
        type=int,
        default=50,
        help="Random sample count when --hand is not provided. default=50",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=None,
        help="Random seed for reproducible sampling.",
    )
    parser.add_argument(
        "--show-reduce-draws",
        action="store_true",
        help="Show draw tiles that can reduce shanten for each shown discard option.",
    )
    args = parser.parse_args()

    if args.topk <= 0:
        raise SystemExit("--topk must be >= 1")

    if args.hand or args.deal:
        counts = random_hand_14(random.Random(args.seed)) if args.deal else parse_hand(args.hand)
        n = total_tiles(counts)
        if n != 14:
            raise SystemExit(f"--hand must be 14 tiles, got {n}")
        ranked = rank_discard_options(counts)
        print(f"hand={hand_to_pretty(counts)}")
        for i, row in enumerate(ranked[: args.topk], 1):
            waits = ",".join(index_to_tile(w) for w in row["waits"]) or "-"
            extra = ""
            if args.show_reduce_draws:
                nxt13 = list(counts)
                nxt13[row["discard"]] -= 1
                rdraws = reducing_draws_for_13(tuple(nxt13))
                rtext = ",".join(index_to_tile(x) for x in rdraws) or "-"
                extra = f" reduce_draws={rtext}"
            print(
                f"{i:02d}. discard={index_to_tile(row['discard'])} "
                f"shanten={row['shanten']} ukeire={row['ukeire']} waits={waits}{extra}"
            )
        return

    if args.samples <= 0:
        raise SystemExit("--samples must be >= 1")
    rng = random.Random(args.seed)
    for s in range(1, args.samples + 1):
        counts = random_hand_14(rng)
        ranked = rank_discard_options(counts)
        print(f"sample={s:02d} hand={hand_to_pretty(counts)}")
        for i, row in enumerate(ranked[: args.topk], 1):
            waits = ",".join(index_to_tile(w) for w in row["waits"]) or "-"
            extra = ""
            if args.show_reduce_draws:
                nxt13 = list(counts)
                nxt13[row["discard"]] -= 1
                rdraws = reducing_draws_for_13(tuple(nxt13))
                rtext = ",".join(index_to_tile(x) for x in rdraws) or "-"
                extra = f" reduce_draws={rtext}"
            print(
                f"  {i}. discard={index_to_tile(row['discard'])} "
                f"shanten={row['shanten']} ukeire={row['ukeire']} waits={waits}{extra}"
            )


if __name__ == "__main__":
    main()
