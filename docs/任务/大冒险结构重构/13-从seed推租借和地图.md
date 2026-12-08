# 任务 13：从 seed 推租借、地图和对手

规则见 [计划](计划.md)「定下来的规则」「引用方向」，这里只写这个任务自己的。开工前先按当时的代码核对「照旧代码哪里搬」里的函数还在不在、有没有变。

## 目标

`Xoroshiro` 和 `Lair` 搬过来。`Lair` 的 NPC 只数改成参数（组队时不是 3），并给出推完对手之后的随机数状态，别的服务不用再碰它的私有成员。

## 前提

任务 10。

## 新文件和接口

- `services/seed/xoroshiro.py`：`Xoroshiro`，加 `copy()`。
- `services/seed/lair.py`：`Lair(data, seed, legends, extra=0, partners=3)`，`candidates()`、`encounters()`、`map_type()`、`layout()`、`boss()`、`teammates(starter)`、`picked()`（抽到的每一行）、`after()`（推完对手之后的随机数，给一份复制）、`first(rows, seed, used)`（洗牌取第一只，原来的 `_first`）。

## 照旧代码哪里搬

- `xoroshiro.py`；`lair.py` 的 `MAP_TYPES`、`_mt19937`、`_first`、`Lair`（不搬 `fate`，它只有旧打分在用）。

## 要注意的

- `partners`：现在 `_picks` 里写死 3。开头抽首领的那个数只在 `partners > 2` 时抽，分给队友的 `draw(2)` 有几个 NPC 抽几次，逻辑已经在，只是把 3 换成参数。
- `legends` 是现在还能遇到的神兽名单（`GameData.lair_legends` 的结果），由调用方传。
- 用固定 seed 和旧代码的结果对：单人的图、`partners = 2` 的那张图（`大冒险重构/计划.md`「实测结果」里的 seed 14512783112561112702，六只是千针鱼、樱花儿、地幔岩、阿勃梭鲁、巴大蝶、咚咚鼠）。

## 写测试

- 几个固定 seed 的租借、对手、地图类型、布局和旧 `Lair` 一样。
- `partners = 2` 的那张图。
- `extra` 多取随机数。

## 什么算完

- `make lint`（ruff 和引用方向检查）、`uv run pyright src/control_switch` 通过。
- 新代码不引用 `games/swsh/lair/`。
- 这个任务的测试通过。
