#!/usr/bin/env python3
"""
Enumerate 13-tile hands for Harbin Mahjong strategy research.

Win rule (14 tiles):
1) Exactly one pair (jiang)
2) Remaining tiles are 4 melds (triplet or sequence)
3) At least one meld is a triplet (kezi)

Strategy filter (13 tiles):
- There exists (draw_tile, discard_tile) such that:
  after drawing one tile and discarding one tile, the new 13-hand is in ting
  (i.e., has at least one winning draw under the win rule above).

Optional constraints:
- minimum number of Wan tiles (default 5)
- single-wait ting only
- suit-equivalence dedup (Wan-primary canonical representative)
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


def idx_to_tile(idx: int) -> str:
    if idx < 9:
        return f"{idx + 1}条"
    if idx < 18:
        return f"{idx - 8}饼"
    if idx < 27:
        return f"{idx - 17}万"
    return "红中"


def format_hand_pretty(counts: Sequence[int]) -> str:
    order = ((18, "万"), (0, "条"), (9, "饼"))
    out: List[str] = []
    for base, suit_name in order:
        for n in range(9):
            c = counts[base + n]
            if c:
                out.extend([f"{n + 1}{suit_name}"] * c)
    if counts[27]:
        out.extend(["红中"] * counts[27])
    return " ".join(out)


def wan_count(counts: Sequence[int]) -> int:
    return sum(counts[18:27])


def is_wan_primary_canonical(counts: Sequence[int]) -> bool:
    tiao = tuple(counts[0:9])
    bing = tuple(counts[9:18])
    wan = tuple(counts[18:27])
    return wan >= tiao >= bing


@lru_cache(maxsize=None)
def can_form_melds_with_kezi(state: Tuple[int, ...], has_kezi: bool) -> bool:
    # Find first non-zero tile.
    first = -1
    for i, c in enumerate(state):
        if c:
            first = i
            break
    if first == -1:
        # All tiles consumed: valid only if at least one triplet exists.
        return has_kezi

    c = state[first]
    # Try triplet.
    if c >= 3:
        nxt = list(state)
        nxt[first] -= 3
        if can_form_melds_with_kezi(tuple(nxt), True):
            return True

    # Try sequence (only suited tiles, rank <= 7).
    if first < 27 and first % 9 <= 6:
        i1, i2 = first + 1, first + 2
        if state[i1] > 0 and state[i2] > 0:
            nxt = list(state)
            nxt[first] -= 1
            nxt[i1] -= 1
            nxt[i2] -= 1
            if can_form_melds_with_kezi(tuple(nxt), has_kezi):
                return True

    return False


@lru_cache(maxsize=None)
def is_harbin_win_14(state: Tuple[int, ...]) -> bool:
    if sum(state) != 14:
        return False
    for i, c in enumerate(state):
        if c >= 2:
            rest = list(state)
            rest[i] -= 2
            if can_form_melds_with_kezi(tuple(rest), False):
                return True
    return False


def winning_tiles_for_13(state: Tuple[int, ...]) -> Tuple[int, ...]:
    if sum(state) != 13:
        return tuple()
    wins: List[int] = []
    for i in range(TILE_TYPES):
        if state[i] >= MAX_COPIES:
            continue
        nxt = list(state)
        nxt[i] += 1
        if is_harbin_win_14(tuple(nxt)):
            wins.append(i)
    return tuple(wins)


def one_step_to_ting_actions(
    hand13: Tuple[int, ...], single_wait_only: bool
) -> List[Tuple[int, int, Tuple[int, ...]]]:
    actions: List[Tuple[int, int, Tuple[int, ...]]] = []
    for draw in range(TILE_TYPES):
        if hand13[draw] >= MAX_COPIES:
            continue
        hand14 = list(hand13)
        hand14[draw] += 1
        for discard in range(TILE_TYPES):
            if hand14[discard] == 0:
                continue
            nxt13 = hand14.copy()
            nxt13[discard] -= 1
            wins = winning_tiles_for_13(tuple(nxt13))
            if not wins:
                continue
            if single_wait_only and len(wins) != 1:
                continue
            actions.append((draw, discard, wins))
    return actions


def enumerate_13hands(min_wan: int) -> Iterable[Tuple[int, ...]]:
    counts: List[int] = [0] * TILE_TYPES

    def dfs(i: int, left: int):
        rem = TILE_TYPES - i
        if left < 0 or left > rem * MAX_COPIES:
            return
        if i == TILE_TYPES:
            if left == 0 and wan_count(counts) >= min_wan and is_wan_primary_canonical(counts):
                yield tuple(counts)
            return
        up = min(MAX_COPIES, left)
        for k in range(up, -1, -1):
            counts[i] = k
            yield from dfs(i + 1, left - k)
        counts[i] = 0

    yield from dfs(0, HAND_SIZE)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Enumerate 13-tile strategy hands for Harbin Mahjong."
    )
    parser.add_argument(
        "-o",
        "--output",
        default="harbin_strategy_hands.txt",
        help="Output file path.",
    )
    parser.add_argument(
        "--min-wan",
        type=int,
        default=5,
        help="Minimum number of Wan tiles in 13-hand. default: 5",
    )
    parser.add_argument(
        "--single-wait-only",
        action="store_true",
        help="Keep only actions where resulting ting waits exactly 1 tile.",
    )
    parser.add_argument(
        "--max-results",
        type=int,
        default=100000,
        help="Stop after writing this many hands (0 means no limit). default: 100000",
    )
    parser.add_argument(
        "--no-progress",
        action="store_true",
        help="Disable tqdm progress bar.",
    )
    args = parser.parse_args()

    iterable: Iterable[Tuple[int, ...]] = enumerate_13hands(args.min_wan)
    if not args.no_progress:
        iterable = tqdm(iterable, desc="Scanning hands", unit="hand", mininterval=0.5)

    kept = 0
    checked = 0
    with open(args.output, "w", encoding="utf-8") as f:
        for hand in iterable:
            checked += 1
            actions = one_step_to_ting_actions(hand, args.single_wait_only)
            if not actions:
                continue
            kept += 1
            draw, discard, wins = actions[0]
            waits = ",".join(idx_to_tile(x) for x in wins)
            f.write(
                f"{format_hand_pretty(hand)}\t| 上:{idx_to_tile(draw)} 打:{idx_to_tile(discard)} 听:{waits}\n"
            )
            if args.max_results > 0 and kept >= args.max_results:
                break

        f.write(f"# checked={checked}\n")
        f.write(f"# kept={kept}\n")

    print(f"Done. checked={checked}, kept={kept}")
    print(f"Output: {args.output}")


if __name__ == "__main__":
    main()

