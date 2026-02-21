---
name: harbin-best-discard
description: Recommend the best discard for a 14-tile Harbin Mahjong hand (1-9 wan/tiao/bing + hongzhong) using a shanten-first heuristic. Trigger when user asks what to discard from a 14-tile hand.
---

# Harbin Best Discard

Use this skill when the user asks: "这14张打哪张最好" or similar.

## What this skill does
- Accepts a 14-tile hand string, e.g. `1w1w2w3w4w5t6t7t3b4b5b7b7bz`
- Evaluates every possible discard
- Ranks options by:
1. Lower shanten first
2. Higher ukeire second
3. More waits third
- Returns the best discard and top candidates
- Optional: show draws that can reduce shanten and their estimated total count

## Tile format
- `w` = 万, `t` = 条, `b` = 饼, `z` = 红中
- Examples: `1w`, `9t`, `3b`, `z`

## Run
```bash
python3 scripts/best_discard.py --hand "1w1w2w3w4w5t6t7t3b4b5b7b7bz" --topk 3
```

With reduce-draw details:
```bash
python3 scripts/best_discard.py --hand "2w 3w 6w 7w 8w 5b 5b 5b 8b 9b 6b 4w 5w z" --topk 3 --show-reduce-draws
```

## Output meaning
- `discard`: recommended tile to discard
- `shanten`: distance to tenpai (0 means already tenpai)
- `ukeire`: number of effective incoming tiles
- `waits`: winning tiles if tenpai
- `reduce_draws` (optional): draws that can reduce shanten; fallback to heuristic useful draws when strict result is empty
- `reduce_ukeire` (optional): estimated total remaining copies for `reduce_draws`
