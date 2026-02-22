import pathlib
import sys
import importlib.util
import random
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from rules.harbin_official import (
    MAX_COPIES,
    TILE_TYPES,
    ZHONG,
    check_win_14,
    parse_hand,
    waiting_tiles_for_13,
)

SPEC = importlib.util.spec_from_file_location(
    "analyze_13_shanten_local", ROOT / "scripts" / "analyze_13_shanten.py"
)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError("cannot load scripts/analyze_13_shanten.py")
analyze = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(analyze)


class HarbinNextDiscardTests(unittest.TestCase):
    def _counts_to_compact(self, counts: tuple[int, ...]) -> str:
        w = "".join(str(i + 1) * counts[i] for i in range(0, 9))
        t = "".join(str(i - 8) * counts[i] for i in range(9, 18))
        b = "".join(str(i - 17) * counts[i] for i in range(18, 27))
        z = "z" * counts[27]
        return f"{w}w{t}t{b}b{z}"

    def _random_13(self, rnd: random.Random) -> tuple[int, ...]:
        deck: list[int] = []
        for i in range(TILE_TYPES):
            deck.extend([i] * MAX_COPIES)
        picked = rnd.sample(deck, 13)
        counts = [0] * TILE_TYPES
        for x in picked:
            counts[x] += 1
        return tuple(counts)

    def test_check_win_14_positive_examples(self) -> None:
        cases = [
            "123456789w111tzz",
            "123w123t123b999w11t",
            "123w789w123t111b99t",
            "123t123b789b111wzz",
        ]
        for hand in cases:
            with self.subTest(hand=hand):
                detail = check_win_14(parse_hand(hand))
                self.assertTrue(detail.ok, msg=detail.reason)

    def test_check_win_14_negative_examples(self) -> None:
        # Covers each major rejection reason and invalid tile count.
        cases = [
            ("23434545667888w", "no_terminal_or_zhong"),
            ("12312312345677w", "single_suit_disallowed"),
            ("11122233344455w", "single_suit_disallowed"),
            ("12312345645677w", "single_suit_disallowed"),
            ("12312345645677t", "single_suit_disallowed"),
            ("12312345645677b", "single_suit_disallowed"),
            ("1112223334445w", "invalid_tile_count"),
            ("111222333444555w", "invalid_tile_count"),
        ]
        for hand, reason in cases:
            with self.subTest(hand=hand, reason=reason):
                detail = check_win_14(parse_hand(hand))
                self.assertFalse(detail.ok)

    def test_waiting_tiles_known_examples(self) -> None:
        cases = [
            ("123456789w111tz", ("z",)),
            ("1112223334445w", ()),
            ("123456w123t123b1w", ()),
            ("22w233445t12344b", ("2w", "4b")),
        ]
        for hand, expected in cases:
            with self.subTest(hand=hand):
                waits = waiting_tiles_for_13(parse_hand(hand))
                self.assertEqual(waits, expected)

    def test_fake_tenpai_is_downgraded(self) -> None:
        counts = parse_hand("1112223334445w")
        shanten, useful_idx, useful_count = analyze._effective_harbin_metrics_13(counts)
        self.assertEqual(shanten, 1)
        self.assertGreater(len(useful_idx), 0)
        self.assertGreater(useful_count, 0)

    def test_real_tenpai_keeps_harbin_waits(self) -> None:
        counts = parse_hand("123456789w111tz")
        shanten, useful_idx, useful_count = analyze._effective_harbin_metrics_13(counts)
        self.assertEqual(shanten, 0)
        self.assertEqual(useful_idx, (ZHONG,))
        self.assertEqual(useful_count, 3)

    def test_analyze_line_reports_filtered_policy(self) -> None:
        counts = parse_hand("123456789w111tz")
        out = analyze._analyze_line(counts, explain=True)
        self.assertIn("shanten=0", out)
        self.assertIn("useful_draws=中", out)
        self.assertIn("next_discard=-", out)

    def test_no_triplet_cannot_tenpai_under_strict_profile(self) -> None:
        counts = parse_hand("345w45689t345bzz")
        out = analyze._analyze_line(counts, explain=False)
        self.assertNotIn("shanten=0", out)

    def test_next_discard_rule_format_and_membership(self) -> None:
        cases = [
            "123456789w111tz",
            "1569w2599t236bzz",
            "11147w258t369bzz",
            "1112345678999w",
            "123345567t7899b",
        ]
        for hand in cases:
            with self.subTest(hand=hand):
                counts = parse_hand(hand)
                _s, useful_idx, _uc = analyze._effective_harbin_metrics_13(counts)
                rule, _ = analyze._next_discard_rule(counts, useful_idx)
                if not useful_idx:
                    self.assertEqual(rule, "-")
                    continue
                self.assertNotEqual(rule, "-")
                groups = rule.split(",")
                self.assertGreaterEqual(len(groups), 1)
                for group in groups:
                    self.assertIn(">", group)
                    _, _, discard_tile = group.partition(">")
                    discard_idx = analyze._cn_tile_to_idx(discard_tile)
                    self.assertGreaterEqual(discard_idx, 0)
                    self.assertLess(discard_idx, TILE_TYPES)

    def test_tenpai_waits_are_all_harbin_wins(self) -> None:
        # Build tenpai candidates by removing one tile from known winning 14-tile hands.
        winners = [
            "123456789w111tzz",
            "123w123t123b999w11t",
            "123w789w123t111b99t",
            "123t123b789b111wzz",
        ]
        checked = 0
        for w in winners:
            counts14 = parse_hand(w)
            for i in range(TILE_TYPES):
                if counts14[i] == 0:
                    continue
                c13 = list(counts14)
                c13[i] -= 1
                counts = tuple(c13)
                if sum(counts) != 13:
                    continue
                shanten, useful_idx, useful_count = analyze._effective_harbin_metrics_13(counts)
                if shanten != 0:
                    continue
                checked += 1
                self.assertGreater(useful_count, 0)
                self.assertGreater(len(useful_idx), 0)
                for draw in useful_idx:
                    with self.subTest(hand=self._counts_to_compact(counts), draw=draw):
                        h14 = list(counts)
                        h14[draw] += 1
                        detail = check_win_14(tuple(h14))
                        self.assertTrue(detail.ok, msg=detail.reason)
        self.assertGreaterEqual(checked, 4)

    def test_random_no_waits_never_report_tenpai(self) -> None:
        # Focus on fake-tenpai downgrades: if no waits, analyze should not return shanten=0.
        rnd = random.Random(22022026)
        checked = 0
        for _ in range(120):
            counts = self._random_13(rnd)
            waits = waiting_tiles_for_13(counts)
            shanten, _useful_idx, _ = analyze._effective_harbin_metrics_13(counts)
            if not waits:
                checked += 1
                self.assertNotEqual(shanten, 0)
        self.assertGreaterEqual(checked, 20)

    def test_random_next_discard_never_discards_absent_tile(self) -> None:
        rnd = random.Random(202621)
        checked = 0
        for _ in range(80):
            counts = self._random_13(rnd)
            _s, useful_idx, _uc = analyze._effective_harbin_metrics_13(counts)
            for draw in useful_idx:
                checked += 1
                discard, _best_s, _best_uc, _x, _y = analyze._best_discard_after_draw(counts, draw)
                h14 = list(counts)
                h14[draw] += 1
                self.assertGreater(h14[discard], 0)
        self.assertGreaterEqual(checked, 10)

    def test_multi_fake_tenpai_examples(self) -> None:
        fake_tenpai_hands = [
            "1112223334445w",
            "1112223334445t",
            "1112223334445b",
            "1231231234445w",
            "2343454567778w",
            "2223334445556t",
        ]
        for hand in fake_tenpai_hands:
            with self.subTest(hand=hand):
                counts = parse_hand(hand)
                waits = waiting_tiles_for_13(counts)
                self.assertEqual(waits, ())
                shanten, useful_idx, useful_count = analyze._effective_harbin_metrics_13(counts)
                self.assertNotEqual(shanten, 0)
                self.assertGreater(len(useful_idx), 0)
                self.assertGreater(useful_count, 0)


if __name__ == "__main__":
    unittest.main()
