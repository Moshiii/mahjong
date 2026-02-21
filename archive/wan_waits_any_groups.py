#!/usr/bin/env python3
"""
From a Wan-only deck (1-9, four copies each), draw 2-13 tiles and
compute waiting tiles that make the hand fully decomposable into:
- pair (jiang): AA
- sequence (shunzi): ABC
- triplet (kezi): AAA

Number of groups is unrestricted (0 or more), as long as all tiles are consumed.
"""

from __future__ import annotations

import argparse
import random
from functools import lru_cache
from typing import List, Sequence, Tuple

MAX_COPIES = 4
RANKS = 9


def format_wan_counts(counts: Sequence[int]) -> str:
    out: List[str] = []
    for i, c in enumerate(counts, 1):
        out.extend([f"{i}万"] * c)
    return " ".join(out) if out else "(空)"


@lru_cache(maxsize=None)
def can_fully_decompose(state: Tuple[int, ...]) -> bool:
    first = -1
    for i, c in enumerate(state):
        if c:
            first = i
            break
    if first == -1:
        return True

    c = state[first]

    # Pair
    if c >= 2:
        nxt = list(state)
        nxt[first] -= 2
        if can_fully_decompose(tuple(nxt)):
            return True

    # Triplet
    if c >= 3:
        nxt = list(state)
        nxt[first] -= 3
        if can_fully_decompose(tuple(nxt)):
            return True

    # Sequence
    if first <= 6 and state[first + 1] > 0 and state[first + 2] > 0:
        nxt = list(state)
        nxt[first] -= 1
        nxt[first + 1] -= 1
        nxt[first + 2] -= 1
        if can_fully_decompose(tuple(nxt)):
            return True

    return False


def waits_for_hand(counts: Sequence[int]) -> List[int]:
    waits: List[int] = []
    for i in range(RANKS):
        if counts[i] >= MAX_COPIES:
            continue
        nxt = list(counts)
        nxt[i] += 1
        if can_fully_decompose(tuple(nxt)):
            waits.append(i + 1)
    return waits


def random_hand(size: int, rng: random.Random) -> List[int]:
    deck: List[int] = []
    for rank in range(1, 10):
        deck.extend([rank] * MAX_COPIES)
    picked = rng.sample(deck, size)
    counts = [0] * RANKS
    for r in picked:
        counts[r - 1] += 1
    return counts


def parse_hand_digits(s: str) -> List[int]:
    counts = [0] * RANKS
    for ch in s.strip():
        if ch < "1" or ch > "9":
            raise ValueError("`--hand` 只允许 1-9，例如 112233567")
        idx = ord(ch) - ord("1")
        counts[idx] += 1
        if counts[idx] > MAX_COPIES:
            raise ValueError(f"`{idx + 1}万` 超过4张")
    total = sum(counts)
    if total < 2 or total > 13:
        raise ValueError("手牌张数必须在 2 到 13 之间")
    return counts


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Wan-only random draw (2-13 tiles) and waiting-tile analysis."
    )
    parser.add_argument(
        "--size",
        type=int,
        default=None,
        help="随机抽牌张数 (2-13). 不传则随机一个 2-13。",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=None,
        help="随机种子（可复现）。",
    )
    parser.add_argument(
        "--hand",
        type=str,
        default=None,
        help="直接指定手牌数字串（仅万子），如: 112233567",
    )
    parser.add_argument(
        "--trials",
        type=int,
        default=50,
        help="抽样次数（仅随机抽牌模式生效）。默认: 50",
    )
    args = parser.parse_args()

    rng = random.Random(args.seed)

    if args.hand:
        counts = parse_hand_digits(args.hand)
        waits = waits_for_hand(counts)
        waits_text = ",".join(f"{x}万" for x in waits) if waits else "无"
        print(f"hand={format_wan_counts(counts)} | waits={waits_text}")
    else:
        if args.trials <= 0:
            raise SystemExit("--trials 必须 >= 1")
        size = args.size if args.size is not None else None
        if size is not None and (size < 2 or size > 13):
            raise SystemExit("--size 必须在 2 到 13")
        for i in range(1, args.trials + 1):
            pick_size = size if size is not None else rng.randint(2, 13)
            counts = random_hand(pick_size, rng)
            waits = waits_for_hand(counts)
            waits_text = ",".join(f"{x}万" for x in waits) if waits else "无"
            print(f"{i:02d}: hand={format_wan_counts(counts)} | waits={waits_text}")


if __name__ == "__main__":
    main()
