#!/usr/bin/env python3
"""
Count Harbin Mahjong "jihu" winning hand patterns (14 tiles).

Rule used:
- 14 tiles = 1 pair (jiang) + 4 melds
- Among 4 melds, at least 1 must be a triplet (kezi)
- Other melds can be triplet or sequence

This script focuses on counting only (no full hand enumeration output).
It also supports suit-equivalence deduplication (条/饼/万 color-isomorphic hands).
"""

from __future__ import annotations

import argparse
import random
from dataclasses import dataclass
from typing import List, Sequence, Tuple

TILE_TYPES = 28
MAX_COPIES = 4

# Index mapping:
# 0..8   = 1-9条
# 9..17  = 1-9饼
# 18..26 = 1-9万
# 27     = 红中


@dataclass(frozen=True)
class Meld:
    delta: Tuple[int, ...]
    is_triplet: bool
    suit: str  # "wan" | "other" | "honor"
    start_rank: int  # triplet: tile rank(1-9), sequence: start rank(1-7), honor: 0


def format_hand_pretty_wan_first(hand: Sequence[int]) -> str:
    out: List[str] = []
    for base, suit in ((18, "万"), (0, "条"), (9, "饼")):
        for rank in range(9):
            c = hand[base + rank]
            if c:
                out.extend([f"{rank + 1}{suit}"] * c)
    if hand[27]:
        out.extend(["红中"] * hand[27])
    return " ".join(out)


def build_melds(include_hongzhong: bool) -> List[Meld]:
    melds: List[Meld] = []

    # Triplets
    upper = TILE_TYPES if include_hongzhong else 27
    for i in range(upper):
        d = [0] * TILE_TYPES
        d[i] = 3
        if i == 27:
            suit = "honor"
            rank = 0
        elif 18 <= i <= 26:
            suit = "wan"
            rank = i - 17
        else:
            suit = "other"
            rank = (i % 9) + 1
        melds.append(Meld(tuple(d), True, suit, rank))

    # Sequences (suited only)
    for base in (0, 9, 18):
        for r in range(7):
            d = [0] * TILE_TYPES
            d[base + r] += 1
            d[base + r + 1] += 1
            d[base + r + 2] += 1
            suit = "wan" if base == 18 else "other"
            melds.append(Meld(tuple(d), False, suit, r + 1))

    return melds


def has_yaojiu_or_zhong(hand: Sequence[int]) -> bool:
    # 1/9 of any suit or 红中
    yaojiu_indices = (0, 8, 9, 17, 18, 26)
    return any(hand[i] > 0 for i in yaojiu_indices) or hand[27] > 0


def canonicalize_suits_wan_primary(hand: Sequence[int]) -> Tuple[int, ...]:
    """
    Suit-equivalence canonicalization.

    We treat 条/饼/万 as color-permutable and keep one canonical representative,
    using Wan-primary ordering: 万 >= 条 >= 饼 (lexicographic block compare).
    """
    tiao = tuple(hand[0:9])
    bing = tuple(hand[9:18])
    wan = tuple(hand[18:27])
    sorted_blocks = sorted((tiao, bing, wan), reverse=True)

    # Reassign to satisfy wan >= tiao >= bing
    can_wan = sorted_blocks[0]
    can_tiao = sorted_blocks[1]
    can_bing = sorted_blocks[2]

    out = [0] * TILE_TYPES
    out[0:9] = can_tiao
    out[9:18] = can_bing
    out[18:27] = can_wan
    out[27] = hand[27]
    return tuple(out)


def enumerate_winning_hands(
    include_hongzhong: bool,
) -> set[Tuple[int, ...]]:
    melds = build_melds(include_hongzhong)
    raw_hands: set[Tuple[int, ...]] = set()

    pair_upper = TILE_TYPES if include_hongzhong else 27

    for pair_idx in range(pair_upper):
        base = [0] * TILE_TYPES
        base[pair_idx] = 2

        def dfs(start: int, depth: int, has_triplet: bool, counts: List[int]) -> None:
            if depth == 4:
                if has_triplet and has_yaojiu_or_zhong(counts):
                    raw_hands.add(tuple(counts))
                return

            for m_idx in range(start, len(melds)):
                m = melds[m_idx]

                ok = True
                for i, add in enumerate(m.delta):
                    if add and counts[i] + add > MAX_COPIES:
                        ok = False
                        break
                if not ok:
                    continue

                for i, add in enumerate(m.delta):
                    if add:
                        counts[i] += add
                dfs(m_idx, depth + 1, has_triplet or m.is_triplet, counts)
                for i, add in enumerate(m.delta):
                    if add:
                        counts[i] -= add

        dfs(0, 0, False, base)

    return raw_hands


def pair_symbol(idx: int) -> str:
    if 18 <= idx <= 26:
        r = idx - 17
        return f"W{r}{r}"
    if idx == 27:
        return "KY"
    r = (idx % 9) + 1
    return "KY" if r in (1, 9) else "YY"


def meld_symbol(m: Meld) -> str:
    if m.suit == "wan":
        if m.is_triplet:
            r = m.start_rank
            return f"W{r}{r}{r}"
        s = m.start_rank
        return f"W{s}{s+1}{s+2}"

    if m.suit == "honor":
        return "KXX"

    if m.is_triplet:
        return "KXX" if m.start_rank in (1, 9) else "XXX"
    return "KBC" if m.start_rank in (1, 7) else "ABC"


def count_symbolic_equiv_classes(include_hongzhong: bool) -> int:
    """
    Count equivalence classes with user's symbolic rules:
    - Wan melds/pair keep exact ranks (Wan-based)
    - Non-Wan triplet -> XXX, sequence -> ABC, pair -> YY
    - If non-Wan meld/pair contains terminal(1/9) or honor(中), use KXX/KBC/KY
    - Win must include at least one (1/9 or 中)
    """
    melds = build_melds(include_hongzhong)
    symbol_keys: set[str] = set()
    pair_upper = TILE_TYPES if include_hongzhong else 27

    for pair_idx in range(pair_upper):
        base = [0] * TILE_TYPES
        base[pair_idx] = 2
        pair_tok = pair_symbol(pair_idx)

        def dfs(start: int, depth: int, has_triplet: bool, counts: List[int], toks: List[str]) -> None:
            if depth == 4:
                if has_triplet and has_yaojiu_or_zhong(counts):
                    key = pair_tok + "|" + ",".join(sorted(toks))
                    symbol_keys.add(key)
                return

            for m_idx in range(start, len(melds)):
                m = melds[m_idx]
                ok = True
                for i, add in enumerate(m.delta):
                    if add and counts[i] + add > MAX_COPIES:
                        ok = False
                        break
                if not ok:
                    continue
                for i, add in enumerate(m.delta):
                    if add:
                        counts[i] += add
                toks.append(meld_symbol(m))
                dfs(m_idx, depth + 1, has_triplet or m.is_triplet, counts, toks)
                toks.pop()
                for i, add in enumerate(m.delta):
                    if add:
                        counts[i] -= add

        dfs(0, 0, False, base, [])

    return len(symbol_keys)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Count Harbin Mahjong 14-tile jihu winning hand combinations."
    )
    parser.add_argument(
        "--no-suit-dedup",
        action="store_true",
        help="Disable suit-equivalence dedup (条/饼/万异色等效去重).",
    )
    parser.add_argument(
        "--no-hongzhong",
        action="store_true",
        help="Exclude 红中 from tile set.",
    )
    parser.add_argument(
        "--sample-size",
        type=int,
        default=0,
        help="Print random sample hands (default: 0, no sample output).",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=None,
        help="Random seed for reproducible sampling.",
    )
    parser.add_argument(
        "--symbolic-only",
        action="store_true",
        help="Only print count under Wan-based symbolic equivalence rules.",
    )
    args = parser.parse_args()

    symbolic_count = count_symbolic_equiv_classes(include_hongzhong=not args.no_hongzhong)
    print("rule_update=enabled (must contain at least one of 1/9/红中)")
    print("symbolic_equiv=enabled (Wan-based + XXX/ABC/YY + KXX/KBC/KY)")
    print(f"symbolic_count={symbolic_count}")

    if not args.symbolic_only:
        raw_hands = enumerate_winning_hands(include_hongzhong=not args.no_hongzhong)
        raw_count = len(raw_hands)
        print(f"raw_unique_count={raw_count}")
        if args.no_suit_dedup:
            final_hands = raw_hands
        else:
            final_hands = {canonicalize_suits_wan_primary(h) for h in raw_hands}
        if args.no_suit_dedup:
            print("suit_dedup=disabled")
        else:
            print("suit_dedup=enabled (Wan-primary canonical: 万>=条>=饼)")
        final_count = len(final_hands)
        print(f"final_count={final_count}")

        if args.sample_size > 0:
            pool = list(final_hands)
            rng = random.Random(args.seed)
            k = min(args.sample_size, len(pool))
            sampled = rng.sample(pool, k)
            print(f"sample_size={k}")
            for i, hand in enumerate(sampled, 1):
                print(f"{i:02d}. {format_hand_pretty_wan_first(hand)}")


if __name__ == "__main__":
    main()
