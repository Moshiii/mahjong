# PyMahjongGB API 简略使用说明

更新时间：2026-02-21

## 1. 安装与版本
```bash
pip install PyMahjongGB
```

本机已安装版本（当前环境）：`PyMahjongGB 1.3.0`。

## 2. 可用核心 API
`from MahjongGB import ...`

- `RegularShanten(hand=...)`
  - 作用：基本胡型（4面子+1将）向听
  - 手牌张数：`1/4/7/10/13`
  - 返回：`(shanten, useful_tiles)`
- `MahjongShanten(pack=..., hand=...)`
  - 作用：综合国标多胡型向听
  - 返回：`shanten`
- `MahjongFanCalculator(...)`
  - 作用：国标番种计算
  - 返回：`((fan_count, fan_name), ...)`

其他向听函数（特化胡型）：
- `ThirteenOrphansShanten(hand=...)`
- `SevenPairsShanten(hand=...)`
- `HonorsAndKnittedTilesShanten(hand=...)`
- `KnittedStraightShanten(hand=...)`

## 3. 牌编码（tileCode）
- 万：`W1..W9`
- 条：`T1..T9`
- 饼：`B1..B9`
- 风：`F1..F4`
- 箭牌：`J1..J3`（`J1` 可表示红中）
- 花牌：`H1..H8`

## 4. 最小示例
```python
from MahjongGB import RegularShanten, MahjongShanten, MahjongFanCalculator

hand13 = (
    "W1", "W2", "W3",
    "W4", "W5", "W6",
    "T2", "T3", "T4",
    "B7", "B8", "B9",
    "J1",
)

# 基本胡型向听 + 有效进张
shanten_reg, useful = RegularShanten(hand=hand13)
print("RegularShanten:", shanten_reg, useful)

# 国标综合向听
shanten_all = MahjongShanten(pack=(), hand=hand13)
print("MahjongShanten:", shanten_all)

# 国标算番示例（假设胡 J1）
fans = MahjongFanCalculator(
    pack=(),
    hand=hand13,
    winTile="J1",
    flowerCount=0,
    isSelfDrawn=True,
    is4thTile=False,
    isAboutKong=False,
    isWallLast=False,
    seatWind=0,
    prevalentWind=0,
)
print("Fans:", fans)
```

`pack` 参数格式（用于 `MahjongShanten` / `MahjongFanCalculator`）：
- 结构：`((packType, tileCode, offer), ...)`
- `packType`：`"PENG"` / `"GANG"` / `"CHI"`
- `tileCode`：碰/杠填该牌；吃填中张
- `offer`：供牌相对方位（按官方定义）

## 5. 和哈尔滨规则怎么配合
PyMahjongGB 是“国标内核”，建议这样用：
1. 用 `RegularShanten` 做基础向听与有效进张计算（快）。
2. 用你自己的哈尔滨规则引擎做二次过滤（例如：至少一刻、含幺九/红中、是否允许清一色等）。
3. 最终以地方规则判定结果为准。

也就是：`PyMahjongGB = 通用计算层`，`你的规则引擎 = 地方规则判定层`。

## 6. 参考
- GitHub: https://github.com/ailab-pku/PyMahjongGB
- PyPI: https://pypi.org/project/PyMahjongGB/
