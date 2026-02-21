from __future__ import annotations

from functools import lru_cache
from typing import Dict, List, Sequence, Tuple

from engine.tiles import MAX_COPIES, TILE_TYPES


def has_yaojiu_or_zhong(counts: Sequence[int]) -> bool:
    return any(counts[i] > 0 for i in (0, 8, 9, 17, 18, 26, 27))


@lru_cache(maxsize=None)
def _can_form_melds_with_triplet(state: Tuple[int, ...], has_triplet: bool) -> bool:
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
        if _can_form_melds_with_triplet(tuple(nxt), True):
            return True

    if first < 27 and first % 9 <= 6:
        if state[first + 1] > 0 and state[first + 2] > 0:
            nxt = list(state)
            nxt[first] -= 1
            nxt[first + 1] -= 1
            nxt[first + 2] -= 1
            if _can_form_melds_with_triplet(tuple(nxt), has_triplet):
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
            if _can_form_melds_with_triplet(tuple(rest), False):
                return True
    return False


@lru_cache(maxsize=None)
def _winning_tiles_for_13_cached(state: Tuple[int, ...]) -> Tuple[int, ...]:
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


def winning_tiles_for_13(counts: Sequence[int]) -> Tuple[int, ...]:
    return _winning_tiles_for_13_cached(tuple(counts))


@lru_cache(maxsize=None)
def _shanten_to_win_from_13_cached(state: Tuple[int, ...]) -> int:
    if sum(state) != 13:
        raise ValueError("shanten_to_win_from_13 expects 13 tiles")
    if _winning_tiles_for_13_cached(state):
        return 0

    # Quick 1-shanten check: draw one, discard one, then in tenpai.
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
            if _winning_tiles_for_13_cached(tuple(nxt13)):
                return 1

    # Coarse bucket for farther states.
    return 2


def shanten_to_win_from_13(counts: Sequence[int]) -> int:
    return _shanten_to_win_from_13_cached(tuple(counts))


@lru_cache(maxsize=None)
def _reducing_draws_for_13_cached(state: Tuple[int, ...]) -> Tuple[int, ...]:
    """
    For a 13-tile state, return draw tiles that can reduce shanten
    after draw + optimal discard.
    """
    base = _shanten_to_win_from_13_cached(state)
    out: List[int] = []
    for draw in range(TILE_TYPES):
        if state[draw] >= MAX_COPIES:
            continue
        hand14 = list(state)
        hand14[draw] += 1
        best = 99
        for discard in range(TILE_TYPES):
            if hand14[discard] == 0:
                continue
            nxt13 = hand14.copy()
            nxt13[discard] -= 1
            s2 = _shanten_to_win_from_13_cached(tuple(nxt13))
            if s2 < best:
                best = s2
                if best == 0:
                    break
        if best < base:
            out.append(draw)
    return tuple(out)


def reducing_draws_for_13(counts: Sequence[int]) -> Tuple[int, ...]:
    return _reducing_draws_for_13_cached(tuple(counts))


def evaluate_discard_options_14(counts14: Sequence[int]) -> List[Dict[str, object]]:
    if sum(counts14) != 14:
        raise ValueError("evaluate_discard_options_14 expects 14 tiles")

    options: List[Dict[str, object]] = []
    for discard in range(TILE_TYPES):
        if counts14[discard] == 0:
            continue
        nxt13 = list(counts14)
        nxt13[discard] -= 1
        waits = winning_tiles_for_13(nxt13)
        ukeire = sum(MAX_COPIES - nxt13[w] for w in waits)
        options.append(
            {
                "discard": discard,
                "shanten": shanten_to_win_from_13(nxt13),
                "ukeire": ukeire,
                "waits": waits,
                "wait_count": len(waits),
            }
        )
    return options
