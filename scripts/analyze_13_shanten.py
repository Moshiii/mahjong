#!/usr/bin/env python3
from __future__ import annotations

import argparse
import os
import random
import sys
from functools import lru_cache
from typing import Iterable, Sequence, Tuple

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from rules.harbin_official import (  # noqa: E402
    MAX_COPIES,
    TILE_TYPES,
    hand_to_text,
    parse_hand,
    waiting_tiles_for_13,
)

try:
    from MahjongGB import RegularShanten
except Exception as exc:  # pragma: no cover
    raise SystemExit(f"PyMahjongGB import failed: {exc}")


def _idx_to_mjgb_code(i: int) -> str:
    if i == 27:
        return "J1"
    if i < 9:
        return f"W{i + 1}"
    if i < 18:
        return f"T{i - 8}"
    return f"B{i - 17}"


def _mjgb_code_to_idx(code: str) -> int:
    code = code.strip().upper()
    if code == "J1":
        return 27
    suit = code[0]
    rank = int(code[1:])
    if suit == "W":
        return rank - 1
    if suit == "T":
        return 9 + rank - 1
    if suit == "B":
        return 18 + rank - 1
    raise ValueError(f"unsupported tile code for Harbin pool: {code}")


def _counts_to_mjgb_hand(counts: Sequence[int]) -> Tuple[str, ...]:
    tiles: list[str] = []
    for i, c in enumerate(counts):
        tiles.extend([_idx_to_mjgb_code(i)] * c)
    return tuple(tiles)


def _remaining_count(counts: Sequence[int], idx_list: Sequence[int]) -> int:
    return sum(MAX_COPIES - counts[i] for i in idx_list)


def _random_13() -> tuple[int, ...]:
    deck: list[int] = []
    for i in range(TILE_TYPES):
        deck.extend([i] * MAX_COPIES)
    picked = random.sample(deck, 13)
    counts = [0] * TILE_TYPES
    for x in picked:
        counts[x] += 1
    return tuple(counts)


def _counts_to_compact(counts: Sequence[int]) -> str:
    w = "".join(str(i + 1) * counts[i] for i in range(0, 9))
    t = "".join(str(i - 8) * counts[i] for i in range(9, 18))
    b = "".join(str(i - 17) * counts[i] for i in range(18, 27))
    z = "中" * counts[27]
    out = ""
    if w:
        out += f"{w}万"
    if t:
        out += f"{t}条"
    if b:
        out += f"{b}饼"
    out += z
    return out or "-"


def _idxs_to_compact(idxs: Sequence[int]) -> str:
    s = set(idxs)
    w = "".join(str(i + 1) for i in range(0, 9) if i in s)
    t = "".join(str(i - 8) for i in range(9, 18) if i in s)
    b = "".join(str(i - 17) for i in range(18, 27) if i in s)
    has_z = 27 in s
    out = ""
    if w:
        out += f"{w}万"
    if t:
        out += f"{t}条"
    if b:
        out += f"{b}饼"
    if has_z:
        out += "中"
    return out or "-"


def _idx_to_cn_tile(i: int) -> str:
    if i == 27:
        return "中"
    if i < 9:
        return f"{i + 1}万"
    if i < 18:
        return f"{i - 8}条"
    return f"{i - 17}饼"


def _fast_harbin_iishanten_check(counts13: Sequence[int], py_useful_idx: Sequence[int]) -> tuple[int, ...]:
    """
    Fast check for 13-tile iishanten (py_shanten==1):
    only traverse PyMahjongGB useful draws, and test whether there exists
    draw+discard leading to Harbin tenpai.
    """
    hb_draws: set[int] = set()
    for draw in py_useful_idx:
        if counts13[draw] >= MAX_COPIES:
            continue

        hand14 = list(counts13)
        hand14[draw] += 1

        for discard in range(TILE_TYPES):
            if hand14[discard] == 0:
                continue
            nxt13 = hand14.copy()
            nxt13[discard] -= 1
            waits = waiting_tiles_for_13(tuple(nxt13))
            if waits:
                hb_draws.add(draw)
                break

    return tuple(sorted(hb_draws))


@lru_cache(maxsize=None)
def _effective_regular_metrics_13(state: Tuple[int, ...]) -> tuple[int, tuple[int, ...], int]:
    mj_hand = _counts_to_mjgb_hand(state)
    py_shanten, py_useful_codes = RegularShanten(hand=mj_hand)
    py_useful_idx = tuple(sorted({_mjgb_code_to_idx(x) for x in py_useful_codes}))
    final_useful_idx = py_useful_idx
    if py_shanten == 1:
        hb_draws_idx = _fast_harbin_iishanten_check(state, py_useful_idx)
        if hb_draws_idx:
            final_useful_idx = hb_draws_idx
    return py_shanten, final_useful_idx, _remaining_count(state, final_useful_idx)


def _best_discard_after_draw(counts13: Sequence[int], draw: int) -> tuple[int, int, int]:
    hand14 = list(counts13)
    hand14[draw] += 1
    best = None
    for discard in range(TILE_TYPES):
        if hand14[discard] == 0:
            continue
        nxt13 = hand14.copy()
        nxt13[discard] -= 1
        s, _u, uc = _effective_regular_metrics_13(tuple(nxt13))
        # lower shanten better, higher useful_count better, then smaller idx
        score = (s, -uc, discard)
        if best is None or score < best[0]:
            best = (score, discard, s, uc)
    if best is None:
        return draw, 99, 0
    return best[1], best[2], best[3]


def _analyze_line(counts: Sequence[int], explain: bool) -> str:
    mj_hand = _counts_to_mjgb_hand(counts)
    py_shanten, py_useful_codes = RegularShanten(hand=mj_hand)
    py_useful_idx = tuple(sorted({_mjgb_code_to_idx(x) for x in py_useful_codes}))

    final_useful_idx = py_useful_idx
    # Fast Harbin-side filtering only when iishanten in regular model.
    if py_shanten == 1:
        hb_draws_idx = _fast_harbin_iishanten_check(counts, py_useful_idx)
        if hb_draws_idx:
            final_useful_idx = hb_draws_idx

    base = (
        f"hand={_counts_to_compact(counts)} | "
        f"shanten={py_shanten} | "
        f"useful_count={_remaining_count(counts, final_useful_idx)} | "
        f"useful_draws={_idxs_to_compact(final_useful_idx)}"
    )
    if not final_useful_idx:
        return base + " | next_discard=-"

    by_discard: dict[int, list[int]] = {}
    by_discard_metrics: dict[int, list[tuple[int, int]]] = {}
    for d in final_useful_idx:
        best_discard, best_s, best_uc = _best_discard_after_draw(counts, d)
        by_discard.setdefault(best_discard, []).append(d)
        by_discard_metrics.setdefault(best_discard, []).append((best_s, best_uc))

    plans = []
    explain_parts = []
    for discard in sorted(by_discard):
        draw_compact = _idxs_to_compact(sorted(by_discard[discard]))
        plans.append(f"{draw_compact}>{_idx_to_cn_tile(discard)}")
        if explain:
            metrics = by_discard_metrics[discard]
            s_vals = [x[0] for x in metrics]
            uc_vals = [x[1] for x in metrics]
            s_part = f"{min(s_vals)}-{max(s_vals)}" if min(s_vals) != max(s_vals) else f"{s_vals[0]}"
            uc_part = (
                f"{min(uc_vals)}-{max(uc_vals)}"
                if min(uc_vals) != max(uc_vals)
                else f"{uc_vals[0]}"
            )
            explain_parts.append(f"{draw_compact}>{_idx_to_cn_tile(discard)}(s={s_part},uc={uc_part})")

    out = base + " | next_discard=" + ",".join(plans)
    if explain:
        out += " | explain=score_by(s asc,uc desc,tile asc);" + ",".join(explain_parts)
    return out


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Fast 13-tile analysis: RegularShanten/useful + Harbin iishanten check"
    )
    mode = parser.add_mutually_exclusive_group(required=False)
    mode.add_argument("--hand", required=False, help='13 tiles like "1w 2w 3w 4w 5w 6w 7w 8w 9w 1t 1t 1t z"')
    mode.add_argument("--deal", action="store_true", help="Deal one random 13-tile hand and analyze it")
    parser.add_argument("--demo", action="store_true", help="Run random 13-tile demo samples")
    parser.add_argument("--samples", type=int, default=5, help="Sample count for --demo (default: 5)")
    parser.add_argument("--explain", action="store_true", help="Print scoring rationale for next_discard")
    args = parser.parse_args()

    if args.demo:
        if args.samples <= 0:
            raise SystemExit("--samples must be >= 1")
        for _ in range(args.samples):
            print(_analyze_line(_random_13(), explain=args.explain))
        return

    if args.deal:
        print(_analyze_line(_random_13(), explain=args.explain))
        return

    if not args.hand:
        raise SystemExit("use --hand / --deal for single analysis, or --demo for random samples")
    counts = parse_hand(args.hand)
    if sum(counts) != 13:
        raise SystemExit("--hand must contain exactly 13 tiles")
    print(_analyze_line(counts, explain=args.explain))


if __name__ == "__main__":
    main()
