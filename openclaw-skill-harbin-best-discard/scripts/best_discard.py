#!/usr/bin/env python3
from __future__ import annotations

import argparse
from functools import lru_cache
from typing import Dict, List, Sequence, Tuple

TILE_TYPES = 28
MAX_COPIES = 4


def tile_to_index(token: str) -> int:
    token = token.strip().lower()
    if token == "z":
        return 27
    if len(token) != 2:
        raise ValueError(f"Invalid tile token: {token}")
    rank_ch, suit = token[0], token[1]
    if rank_ch < "1" or rank_ch > "9":
        raise ValueError(f"Invalid rank in token: {token}")
    rank = ord(rank_ch) - ord("1")
    if suit == "t":
        return rank
    if suit == "b":
        return 9 + rank
    if suit == "w":
        return 18 + rank
    raise ValueError(f"Invalid suit in token: {token}")


def index_to_tile(idx: int) -> str:
    if idx == 27:
        return "z"
    rank = (idx % 9) + 1
    if idx < 9:
        return f"{rank}t"
    if idx < 18:
        return f"{rank}b"
    return f"{rank}w"


def parse_hand(text: str) -> Tuple[int, ...]:
    s = text.strip().lower().replace(" ", "")
    tokens: List[str] = []
    i = 0
    while i < len(s):
        if s[i] == "z":
            tokens.append("z")
            i += 1
        else:
            if i + 1 >= len(s):
                raise ValueError("Hand parse failed")
            tokens.append(s[i : i + 2])
            i += 2

    counts = [0] * TILE_TYPES
    for tok in tokens:
        idx = tile_to_index(tok)
        counts[idx] += 1
        if counts[idx] > MAX_COPIES:
            raise ValueError(f"Too many copies: {tok}")
    if sum(counts) != 14:
        raise ValueError(f"Hand must be 14 tiles, got {sum(counts)}")
    return tuple(counts)


def has_yaojiu_or_zhong(counts: Sequence[int]) -> bool:
    return any(counts[i] > 0 for i in (0, 8, 9, 17, 18, 26, 27))


@lru_cache(maxsize=None)
def can_form_melds_with_triplet(state: Tuple[int, ...], has_triplet: bool) -> bool:
    first = -1
    for i, c in enumerate(state):
        if c:
            first = i
            break
    if first == -1:
        return has_triplet

    if state[first] >= 3:
        nxt = list(state)
        nxt[first] -= 3
        if can_form_melds_with_triplet(tuple(nxt), True):
            return True

    if first < 27 and first % 9 <= 6:
        if state[first + 1] > 0 and state[first + 2] > 0:
            nxt = list(state)
            nxt[first] -= 1
            nxt[first + 1] -= 1
            nxt[first + 2] -= 1
            if can_form_melds_with_triplet(tuple(nxt), has_triplet):
                return True

    return False


def is_win_14(counts: Sequence[int]) -> bool:
    if sum(counts) != 14:
        return False
    if not has_yaojiu_or_zhong(counts):
        return False
    for i, c in enumerate(counts):
        if c >= 2:
            rest = list(counts)
            rest[i] -= 2
            if can_form_melds_with_triplet(tuple(rest), False):
                return True
    return False


@lru_cache(maxsize=None)
def winning_tiles_for_13(state: Tuple[int, ...]) -> Tuple[int, ...]:
    if sum(state) != 13:
        return tuple()
    wins: List[int] = []
    for i in range(TILE_TYPES):
        if state[i] >= MAX_COPIES:
            continue
        nxt = list(state)
        nxt[i] += 1
        if is_win_14(nxt):
            wins.append(i)
    return tuple(wins)


@lru_cache(maxsize=None)
def shanten_to_win_from_13(state: Tuple[int, ...]) -> int:
    if winning_tiles_for_13(state):
        return 0
    for draw in range(TILE_TYPES):
        if state[draw] >= MAX_COPIES:
            continue
        hand14 = list(state)
        hand14[draw] += 1
        for discard in range(TILE_TYPES):
            if hand14[discard] == 0:
                continue
            nxt13 = hand14.copy()
            nxt13[discard] -= 1
            if winning_tiles_for_13(tuple(nxt13)):
                return 1
    return 2


def approx_useful_draws_13(state: Tuple[int, ...]) -> Tuple[int, ...]:
    cand = set()
    for i, c in enumerate(state):
        if c <= 0:
            continue
        cand.add(i)
        if i == 27:
            continue
        base = (i // 9) * 9
        r = i % 9
        for d in (-2, -1, 1, 2):
            rr = r + d
            if 0 <= rr < 9:
                cand.add(base + rr)
    out = [x for x in cand if state[x] < MAX_COPIES]
    out.sort()
    return tuple(out)


@lru_cache(maxsize=None)
def reducing_draws_for_13(state: Tuple[int, ...]) -> Tuple[int, ...]:
    base = shanten_to_win_from_13(state)
    out: List[int] = []
    for draw in range(TILE_TYPES):
        if state[draw] >= MAX_COPIES:
            continue
        hand14 = list(state)
        hand14[draw] += 1
        improved = False
        for discard in range(TILE_TYPES):
            if hand14[discard] == 0:
                continue
            nxt13 = hand14.copy()
            nxt13[discard] -= 1
            if shanten_to_win_from_13(tuple(nxt13)) < base:
                improved = True
                break
        if improved:
            out.append(draw)
    if out:
        return tuple(out)
    return approx_useful_draws_13(state)


def reducing_ukeire_for_13(state: Tuple[int, ...]) -> int:
    draws = reducing_draws_for_13(state)
    return sum(MAX_COPIES - state[d] for d in draws)


def evaluate_discard_options_14(counts14: Sequence[int]) -> List[Dict[str, object]]:
    options: List[Dict[str, object]] = []
    for discard in range(TILE_TYPES):
        if counts14[discard] == 0:
            continue
        nxt13 = list(counts14)
        nxt13[discard] -= 1
        waits = winning_tiles_for_13(tuple(nxt13))
        ukeire = sum(MAX_COPIES - nxt13[w] for w in waits)
        options.append(
            {
                "discard": discard,
                "shanten": shanten_to_win_from_13(tuple(nxt13)),
                "ukeire": ukeire,
                "waits": waits,
                "wait_count": len(waits),
            }
        )

    options.sort(
        key=lambda x: (
            x["shanten"],
            -x["ukeire"],
            -x["wait_count"],
            x["discard"],
        )
    )
    return options


def main() -> None:
    parser = argparse.ArgumentParser(description="Harbin best discard recommender")
    parser.add_argument("--hand", required=True, help="14 tiles, e.g. 1w1w2w3w4w5t6t7t3b4b5b7b7bz")
    parser.add_argument("--topk", type=int, default=3)
    parser.add_argument(
        "--show-reduce-draws",
        action="store_true",
        help="Show draws that can reduce shanten (with heuristic fallback) and reduce_ukeire.",
    )
    args = parser.parse_args()

    counts = parse_hand(args.hand)
    ranked = evaluate_discard_options_14(counts)
    for i, row in enumerate(ranked[: args.topk], 1):
        waits = ",".join(index_to_tile(w) for w in row["waits"]) or "-"
        extra = ""
        if args.show_reduce_draws:
            nxt13 = list(counts)
            nxt13[row["discard"]] -= 1
            rdraws = reducing_draws_for_13(tuple(nxt13))
            rtext = ",".join(index_to_tile(x) for x in rdraws) or "-"
            rukeire = reducing_ukeire_for_13(tuple(nxt13))
            extra = f" reduce_draws={rtext} reduce_ukeire={rukeire}"
        print(
            f"{i:02d}. discard={index_to_tile(row['discard'])} "
            f"shanten={row['shanten']} ukeire={row['ukeire']} waits={waits}{extra}"
        )


if __name__ == "__main__":
    main()
