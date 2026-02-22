from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from typing import List, Sequence, Tuple

# Tile set: 1-9W, 1-9T, 1-9B, Z(zhong)
# Internal index: W1..W9 => 0..8, T1..T9 => 9..17, B1..B9 => 18..26, Z => 27
TILE_TYPES = 28
MAX_COPIES = 4
ZHONG = 27

@dataclass(frozen=True)
class WinDetail:
    ok: bool
    reason: str
    pair_tile: str = ""
    triplet_melds: int = 0
    sequence_melds: int = 0


def tile_to_index(tok: str) -> int:
    s = tok.strip().lower()
    if s in {"z", "j1", "zhong"}:
        return ZHONG
    if len(s) == 2 and s[0] in "wtb" and s[1].isdigit():
        suit = s[0]
        rank = int(s[1])
    elif len(s) == 2 and s[1] in "wtb" and s[0].isdigit():
        rank = int(s[0])
        suit = s[1]
    else:
        raise ValueError(f"invalid tile token: {tok}")

    if rank < 1 or rank > 9:
        raise ValueError(f"invalid rank in tile token: {tok}")

    base = {"w": 0, "t": 9, "b": 18}[suit]
    return base + rank - 1


def index_to_tile(i: int) -> str:
    if i == ZHONG:
        return "z"
    rank = i % 9 + 1
    suit = "w" if i < 9 else "t" if i < 18 else "b"
    return f"{rank}{suit}"


def parse_hand(text: str) -> Tuple[int, ...]:
    raw = text.strip().lower()
    if not raw:
        raise ValueError("empty hand")
    compact = raw.replace(" ", "").replace(",", "")
    tokens: List[str] = []

    i = 0
    while i < len(compact):
        ch = compact[i]
        if ch == "z":
            tokens.append("z")
            i += 1
            continue
        if ch == "j" and i + 1 < len(compact) and compact[i + 1] == "1":
            tokens.append("z")
            i += 2
            continue
        if ch.isdigit():
            j = i
            while j < len(compact) and compact[j].isdigit():
                j += 1
            if j >= len(compact) or compact[j] not in "wtb":
                raise ValueError(f"Invalid compact hand near: {compact[i:]}")
            suit = compact[j]
            for d in compact[i:j]:
                if d < "1" or d > "9":
                    raise ValueError(f"Invalid rank in compact hand: {d}")
                tokens.append(f"{d}{suit}")
            i = j + 1
            continue
        if ch in "wtb":
            raise ValueError(f"Invalid compact hand near: {compact[i:]}")
        raise ValueError(f"Invalid character in hand: {ch}")

    counts = [0] * TILE_TYPES
    for tok in tokens:
        idx = tile_to_index(tok)
        counts[idx] += 1
        if counts[idx] > MAX_COPIES:
            raise ValueError(f"too many copies for {tok}")
    return tuple(counts)


def hand_to_text(counts: Sequence[int]) -> str:
    out: List[str] = []
    for i, c in enumerate(counts):
        out.extend([index_to_tile(i)] * c)
    return " ".join(out)


def _has_terminal_or_zhong(counts: Sequence[int]) -> bool:
    terminal_idx = {0, 8, 9, 17, 18, 26, ZHONG}
    return any(counts[i] > 0 for i in terminal_idx)


def _suit_variety_ok(counts: Sequence[int]) -> bool:
    suit_used = 0
    if any(counts[i] > 0 for i in range(0, 9)):
        suit_used += 1
    if any(counts[i] > 0 for i in range(9, 18)):
        suit_used += 1
    if any(counts[i] > 0 for i in range(18, 27)):
        suit_used += 1
    return suit_used >= 2


@lru_cache(maxsize=None)
def _meld_search(state: Tuple[int, ...]) -> Tuple[Tuple[int, int], ...]:
    # Return all feasible (sequence_count, triplet_count) combinations.
    first = -1
    for i, c in enumerate(state):
        if c:
            first = i
            break
    if first == -1:
        return ((0, 0),)

    out: set[Tuple[int, int]] = set()

    # Triplet
    if state[first] >= 3:
        nxt = list(state)
        nxt[first] -= 3
        for s_cnt, t_cnt in _meld_search(tuple(nxt)):
            out.add((s_cnt, t_cnt + 1))

    # Sequence (only suited tiles)
    if first < 27 and first % 9 <= 6 and state[first + 1] > 0 and state[first + 2] > 0:
        nxt = list(state)
        nxt[first] -= 1
        nxt[first + 1] -= 1
        nxt[first + 2] -= 1
        for s_cnt, t_cnt in _meld_search(tuple(nxt)):
            out.add((s_cnt + 1, t_cnt))

    return tuple(sorted(out))


def check_win_14(counts: Sequence[int]) -> WinDetail:
    if sum(counts) != 14:
        return WinDetail(False, "hand must contain 14 tiles")

    if not _has_terminal_or_zhong(counts):
        return WinDetail(False, "hand must contain at least one terminal (1/9) or zhong")

    if not _suit_variety_ok(counts):
        return WinDetail(False, "qingyise/hunyise disallowed: must use >=2 suits")

    # Try every pair choice.
    for p in range(TILE_TYPES):
        if counts[p] < 2:
            continue
        rest = list(counts)
        rest[p] -= 2
        combos = _meld_search(tuple(rest))
        for seq_cnt, trip_cnt in combos:
            if seq_cnt + trip_cnt != 4:
                continue
            # JJ: at least one sequence
            if seq_cnt < 1:
                continue
            # JJ: at least one triplet; waived if zhong is pair.
            if p != ZHONG and trip_cnt < 1:
                continue
            return WinDetail(
                True,
                "ok",
                pair_tile=index_to_tile(p),
                triplet_melds=trip_cnt,
                sequence_melds=seq_cnt,
            )

    return WinDetail(False, "cannot form valid 4 melds + 1 pair under Harbin constraints")


def waiting_tiles_for_13(counts13: Sequence[int]) -> Tuple[str, ...]:
    if sum(counts13) != 13:
        raise ValueError("hand must contain 13 tiles")

    waits: List[str] = []
    for d in range(TILE_TYPES):
        if counts13[d] >= MAX_COPIES:
            continue
        nxt = list(counts13)
        nxt[d] += 1
        detail = check_win_14(tuple(nxt))
        if detail.ok:
            waits.append(index_to_tile(d))
    return tuple(waits)
