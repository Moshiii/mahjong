from __future__ import annotations

from typing import Iterable, List, Sequence, Tuple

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
    tokens: List[str] = []
    i = 0
    s = text.strip().lower().replace(" ", "")
    while i < len(s):
        ch = s[i]
        if ch == "z":
            tokens.append("z")
            i += 1
            continue
        if i + 1 >= len(s):
            raise ValueError("Hand parse failed: dangling character")
        tokens.append(s[i : i + 2])
        i += 2

    counts = [0] * TILE_TYPES
    for tok in tokens:
        idx = tile_to_index(tok)
        counts[idx] += 1
        if counts[idx] > MAX_COPIES:
            raise ValueError(f"Too many copies for tile {tok}")
    return tuple(counts)


def hand_to_pretty(counts: Sequence[int]) -> str:
    out: List[str] = []
    for base, suit in ((18, "w"), (0, "t"), (9, "b")):
        for r in range(9):
            out.extend([f"{r + 1}{suit}"] * counts[base + r])
    out.extend(["z"] * counts[27])
    return " ".join(out)


def expanded_tiles(counts: Sequence[int]) -> List[int]:
    out: List[int] = []
    for i, c in enumerate(counts):
        out.extend([i] * c)
    return out


def total_tiles(counts: Sequence[int]) -> int:
    return sum(counts)

