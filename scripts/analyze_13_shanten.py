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
    parse_hand,
    tile_to_index,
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


def _deal_13_with_wall() -> tuple[tuple[int, ...], list[int]]:
    deck: list[int] = []
    for i in range(TILE_TYPES):
        deck.extend([i] * MAX_COPIES)
    random.shuffle(deck)

    hand = [0] * TILE_TYPES
    wall = [0] * TILE_TYPES
    for x in deck[:13]:
        hand[x] += 1
    for x in deck[13:]:
        wall[x] += 1
    return tuple(hand), wall


def _draw_from_wall(wall: list[int]) -> int | None:
    total = sum(wall)
    if total <= 0:
        return None
    r = random.randrange(total)
    acc = 0
    for i, c in enumerate(wall):
        if c <= 0:
            continue
        acc += c
        if r < acc:
            wall[i] -= 1
            return i
    return None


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


@lru_cache(maxsize=None)
def _base_harbin_score_13(state: Tuple[int, ...]) -> tuple[int, int]:
    mj_hand = _counts_to_mjgb_hand(state)
    py_shanten, py_useful_codes = RegularShanten(hand=mj_hand)
    py_useful_idx = tuple(sorted({_mjgb_code_to_idx(x) for x in py_useful_codes}))
    if py_shanten != 0:
        return py_shanten, _remaining_count(state, py_useful_idx)

    waits = tuple(sorted(tile_to_index(t) for t in waiting_tiles_for_13(state)))
    if not waits:
        # RegularShanten says tenpai but Harbin cannot win on any draw: treat as iishanten.
        return 1, 0
    return 0, _remaining_count(state, waits)


@lru_cache(maxsize=None)
def _harbin_waits_13(state: Tuple[int, ...]) -> tuple[int, ...]:
    return tuple(sorted(tile_to_index(t) for t in waiting_tiles_for_13(state)))


@lru_cache(maxsize=None)
def _best_discard_after_draw_cached(
    counts13: Tuple[int, ...], draw: int
) -> tuple[int, int, int, int, int]:
    hand14 = list(counts13)
    hand14[draw] += 1
    best = None
    for discard in range(TILE_TYPES):
        if hand14[discard] == 0:
            continue
        nxt13 = hand14.copy()
        nxt13[discard] -= 1
        s, uc = _base_harbin_score_13(tuple(nxt13))
        score = (s, -uc, discard)
        if best is None or score < best[0]:
            best = (score, discard, s, uc, 0, 0)
    if best is None:
        return draw, 99, 0, 9, 0
    return best[1], best[2], best[3], best[4], best[5]


def _best_discard_after_draw(
    counts13: Sequence[int], draw: int
) -> tuple[int, int, int, int, int]:
    return _best_discard_after_draw_cached(tuple(counts13), draw)


@lru_cache(maxsize=None)
def _effective_harbin_metrics_13(state: Tuple[int, ...]) -> tuple[int, tuple[int, ...], int]:
    base_s, base_uc = _base_harbin_score_13(state)
    if base_s == 0:
        waits = _harbin_waits_13(state)
        return 0, waits, _remaining_count(state, waits)

    useful_idx: list[int] = []
    base_key = (base_s, -base_uc)
    for draw in range(TILE_TYPES):
        if state[draw] >= MAX_COPIES:
            continue
        _discard, s, uc, _x, _y = _best_discard_after_draw_cached(state, draw)
        if (s, -uc) < base_key:
            useful_idx.append(draw)

    useful_tuple = tuple(useful_idx)
    useful_count = _remaining_count(state, useful_tuple)
    return base_s, useful_tuple, useful_count


def _analyze_line(counts: Sequence[int], explain: bool) -> str:
    py_shanten, final_useful_idx, final_useful_count = _effective_harbin_metrics_13(tuple(counts))

    base = (
        f"hand={_counts_to_compact(counts)} | "
        f"shanten={py_shanten} | "
        f"useful_count={final_useful_count} | "
        f"useful_draws={_idxs_to_compact(final_useful_idx)}"
    )
    next_rule, by_discard_metrics = _next_discard_rule(counts, final_useful_idx)
    if next_rule == "-":
        return base + " | next_discard=-"

    explain_parts = []
    for group in next_rule.split(","):
        draw_compact, _, discard_tile = group.partition(">")
        if explain:
            discard = _cn_tile_to_idx(discard_tile)
            metrics = by_discard_metrics[discard]
            s_vals = [x[0] for x in metrics]
            uc_vals = [x[1] for x in metrics]
            s_part = f"{min(s_vals)}-{max(s_vals)}" if min(s_vals) != max(s_vals) else f"{s_vals[0]}"
            uc_part = (
                f"{min(uc_vals)}-{max(uc_vals)}"
                if min(uc_vals) != max(uc_vals)
                else f"{uc_vals[0]}"
            )
            explain_parts.append(f"{draw_compact}>{discard_tile}(s={s_part},uc={uc_part})")

    out = base + " | next_discard=" + next_rule
    if explain:
        out += " | explain=policy=harbin_filtered;score_by(s asc,uc desc,tile asc);" + ",".join(explain_parts)
    return out


def _cn_tile_to_idx(t: str) -> int:
    if t == "中":
        return 27
    if t.endswith("万"):
        return int(t[:-1]) - 1
    if t.endswith("条"):
        return 9 + int(t[:-1]) - 1
    if t.endswith("饼"):
        return 18 + int(t[:-1]) - 1
    raise ValueError(f"invalid cn tile: {t}")


def _next_discard_rule(
    counts: Sequence[int], useful_idx: Sequence[int]
) -> tuple[str, dict[int, list[tuple[int, int]]]]:
    if not useful_idx:
        return "-", {}
    by_discard: dict[int, list[int]] = {}
    by_discard_metrics: dict[int, list[tuple[int, int]]] = {}
    for d in useful_idx:
        best_discard, best_s, best_uc, _x, _y = _best_discard_after_draw(counts, d)
        by_discard.setdefault(best_discard, []).append(d)
        by_discard_metrics.setdefault(best_discard, []).append((best_s, best_uc))
    plans = []
    for discard in sorted(by_discard):
        draw_compact = _idxs_to_compact(sorted(by_discard[discard]))
        plans.append(f"{draw_compact}>{_idx_to_cn_tile(discard)}")
    return ",".join(plans), by_discard_metrics


def _simulate_once(sim_id: int, max_steps: int = 300) -> None:
    hand, wall = _deal_13_with_wall()
    s0, u0, uc0 = _effective_harbin_metrics_13(tuple(hand))
    n0, _ = _next_discard_rule(hand, u0)
    print(
        f"[sim={sim_id}] start hand={_counts_to_compact(hand)} "
        f"shanten={s0} useful_count={uc0} useful_draws={_idxs_to_compact(u0)} next_discard={n0}"
    )

    for step in range(1, max_steps + 1):
        s, useful_idx, uc = _effective_harbin_metrics_13(tuple(hand))
        if s == 0:
            print(
                f"[sim={sim_id}] stop=tenpai step={step - 1} hand={_counts_to_compact(hand)} "
                f"shanten={s} useful_count={uc} useful_draws={_idxs_to_compact(useful_idx)} "
                f"waits={_idxs_to_compact(useful_idx)}"
            )
            return

        draw = _draw_from_wall(wall)
        if draw is None:
            print(f"[sim={sim_id}] stop=wall_empty step={step - 1} hand={_counts_to_compact(hand)} shanten={s}")
            return

        draw_is_useful = draw in set(useful_idx)
        discard, _, _, _, _ = _best_discard_after_draw(hand, draw)
        hand14 = list(hand)
        hand14[draw] += 1
        hand14[discard] -= 1
        hand = tuple(hand14)

        ns, nuseful_idx, nuc = _effective_harbin_metrics_13(tuple(hand))
        nrule, _ = _next_discard_rule(hand, nuseful_idx)
        print(
            f"[sim={sim_id}] step={step} draw={_idx_to_cn_tile(draw)} "
            f"draw_useful={'Y' if draw_is_useful else 'N'} "
            f"discard={_idx_to_cn_tile(discard)} hand={_counts_to_compact(hand)} "
            f"shanten={ns} useful_count={nuc} useful_draws={_idxs_to_compact(nuseful_idx)} "
            f"next_discard={nrule}"
        )

    print(f"[sim={sim_id}] stop=max_steps hand={_counts_to_compact(hand)}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Fast 13-tile analysis: RegularShanten/useful + Harbin tenpai filter"
    )
    mode = parser.add_mutually_exclusive_group(required=False)
    mode.add_argument("--hand", required=False, help='13 tiles like "1w 2w 3w 4w 5w 6w 7w 8w 9w 1t 1t 1t z"')
    mode.add_argument("--deal", action="store_true", help="Deal one random 13-tile hand and analyze it")
    parser.add_argument("--demo", action="store_true", help="Run random 13-tile demo samples")
    parser.add_argument("--sim", type=int, default=0, help="Run N simulations: deal -> random draw -> rule discard until shanten=0")
    parser.add_argument("--samples", type=int, default=5, help="Sample count for --demo (default: 5)")
    parser.add_argument("--explain", action="store_true", help="Print scoring rationale for next_discard")
    args = parser.parse_args()

    if args.sim > 0:
        if args.hand or args.deal or args.demo:
            raise SystemExit("--sim cannot be used with --hand/--deal/--demo")
        for i in range(1, args.sim + 1):
            _simulate_once(i)
        return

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
