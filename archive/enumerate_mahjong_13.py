#!/usr/bin/env python3
"""
Exhaustively enumerate all unique 13-tile Mahjong hands from:
- 1-9 Tiao, 1-9 Bing, 1-9 Wan (4 copies each)
- Red Dragon (Hong Zhong) x4

Dedup rules:
1) Hand order/permutation duplicates are removed by count-vector representation.
2) Equivalent color-swaps (Tiao/Bing/Wan suit permutations) are removed by
   keeping only the canonical suit order: Tiao >= Bing >= Wan (lexicographic).
"""

from __future__ import annotations

import argparse
from functools import lru_cache
from typing import Iterable, List, Sequence, Tuple

try:
    from tqdm import tqdm
except ImportError as exc:
    raise SystemExit("Missing dependency: tqdm. Install with: pip install tqdm") from exc

TILE_TYPES = 28
HAND_SIZE = 13
MAX_COPIES = 4


def is_color_canonical(counts: Sequence[int]) -> bool:
    """Keep one representative among suit-permutation equivalents (Wan-primary)."""
    tiao = tuple(counts[0:9])
    bing = tuple(counts[9:18])
    wan = tuple(counts[18:27])
    # Wan-primary canonical representative:
    # after suit relabeling, keep only wan >= tiao >= bing (lexicographic).
    return wan >= tiao >= bing


def enumerate_unique_13hands() -> Iterable[Tuple[int, ...]]:
    """Yield deduplicated 13-tile hands as a 28-length count vector."""
    counts: List[int] = [0] * TILE_TYPES

    def dfs(i: int, left: int):
        rem = TILE_TYPES - i
        if left < 0 or left > rem * MAX_COPIES:
            return
        if left == 0:
            # Remaining tiles are all 0 from here.
            for j in range(i, TILE_TYPES):
                counts[j] = 0
            if is_color_canonical(counts):
                yield tuple(counts)
            return
        if i == TILE_TYPES:
            if left == 0 and is_color_canonical(counts):
                yield tuple(counts)
            return

        upper = min(MAX_COPIES, left)
        # Fill larger counts first so progress bar moves earlier.
        for k in range(upper, -1, -1):
            counts[i] = k
            yield from dfs(i + 1, left - k)
        counts[i] = 0

    yield from dfs(0, HAND_SIZE)


@lru_cache(maxsize=None)
def count_vectors(i: int, left: int) -> int:
    """Count all count-vectors (without suit-equivalence dedup)."""
    rem = TILE_TYPES - i
    if left < 0 or left > rem * MAX_COPIES:
        return 0
    if left == 0:
        return 1
    if i == TILE_TYPES:
        return 0
    upper = min(MAX_COPIES, left)
    return sum(count_vectors(i + 1, left - k) for k in range(upper + 1))


def count_suit_equiv_orbits_estimate() -> int:
    """
    Exact orbit count under suit permutation group S3 via Burnside.
    This equals unique hands after removing tiao/bing/wan color-equivalent sets.
    """

    @lru_cache(maxsize=None)
    def ways_9vars_sum(s: int) -> int:
        if s < 0 or s > 36:
            return 0

        @lru_cache(maxsize=None)
        def f(i: int, left: int) -> int:
            if left < 0:
                return 0
            if i == 9:
                return 1 if left == 0 else 0
            return sum(f(i + 1, left - v) for v in range(5))

        return f(0, s)

    n_id = count_vectors(0, HAND_SIZE)

    # One transposition (e.g. tiao<->bing) fixed count.
    n_swap = 0
    for z in range(5):
        target = HAND_SIZE - z
        for a in range(37):
            b = target - 2 * a
            n_swap += ways_9vars_sum(a) * ways_9vars_sum(b)

    # One 3-cycle fixed count.
    n_cycle = 0
    for z in range(5):
        target = HAND_SIZE - z
        if target % 3 == 0:
            n_cycle += ways_9vars_sum(target // 3)

    return (n_id + 3 * n_swap + 2 * n_cycle) // 6


def format_compact(counts: Sequence[int]) -> str:
    """Compact machine-friendly line."""
    return ",".join(str(x) for x in counts)


def format_pretty(counts: Sequence[int]) -> str:
    """Human-readable tile list line."""
    # Display Wan first to match wan-primary canonicalization.
    suit_order = (
        (18, "万"),
        (0, "条"),
        (9, "饼"),
    )
    out: List[str] = []
    for base, suit_name in suit_order:
        for n in range(9):
            c = counts[base + n]
            if c:
                out.extend([f"{n + 1}{suit_name}"] * c)
    if counts[27]:
        out.extend(["红中"] * counts[27])
    return " ".join(out)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Enumerate all deduplicated 13-tile Mahjong hands."
    )
    parser.add_argument(
        "-o",
        "--output",
        default="mahjong_13_unique_hands.txt",
        help="Output file path.",
    )
    parser.add_argument(
        "--format",
        choices=("compact", "pretty", "both"),
        default="pretty",
        help="Line output format. default: pretty",
    )
    parser.add_argument(
        "--count-only",
        action="store_true",
        help="Only count and print total; do not write hand lines.",
    )
    parser.add_argument(
        "--no-progress",
        action="store_true",
        help="Disable tqdm progress bar.",
    )
    parser.add_argument(
        "--max-hands",
        type=int,
        default=0,
        help="Stop after writing this many hands (0 means no limit).",
    )
    args = parser.parse_args()

    total = 0
    rough_total = count_vectors(0, HAND_SIZE)
    orbit_total = count_suit_equiv_orbits_estimate()
    print(f"Total count-vectors before suit dedup: {rough_total}")
    print(f"Unique hands after suit-equivalence dedup: {orbit_total}")
    print("Note: full export can be very large and take a very long time.")

    iterable = enumerate_unique_13hands()
    if not args.no_progress:
        iterable = tqdm(
            iterable,
            desc="Enumerating",
            unit="hand",
            mininterval=0.5,
        )

    if args.count_only:
        print(f"Total unique hands: {orbit_total}")
        return

    with open(args.output, "w", encoding="utf-8") as f:
        for hand in iterable:
            total += 1
            if args.format == "compact":
                line = format_compact(hand)
            elif args.format == "both":
                line = f"{format_compact(hand)}\t{format_pretty(hand)}"
            else:
                line = format_pretty(hand)
            f.write(line + "\n")
            if args.max_hands > 0 and total >= args.max_hands:
                break

        f.write(f"# total={total}\n")

    print(f"Done. Total unique hands: {total}")
    print(f"Output written to: {args.output}")


if __name__ == "__main__":
    main()
