# 任务 16：按 seed 一件一件推队伍

规则见 [计划](计划.md)「定下来的规则」「引用方向」，这里只写这个任务自己的。开工前先按当时的代码核对「照旧代码哪里搬」里的函数还在不在、有没有变。

## 目标

`Walker` 搬过来，不再碰 `Lair` 的私有成员。

## 前提

任务 13、14。

## 新文件和接口

- `services/scoring/walker.py`：`Walker(lair, data, boss, path, team, events)`，`catch(take)`、`scientist(take)`、`backpacker()`、`offer()`、`replay(choices)`、`side_events(decide)`、`next_event()`、`copy()`、`skip()`（跳过路线上记着但没遇到的那一件，现在是外面直接改 `index`）。

## 照旧代码哪里搬

- `upstream.py` 的 `Walker`。

## 要注意的

- 随机数的起点用 `Lair.after()`，用过的宝可梦用 `Lair.picked()`，洗牌用 `Lair.first`。
- `copy` 现在用 `object.__new__` 加 `__dict__`，改成正常地复制每个字段。
- 不搬只有测试用的 `left`。
- 组队时 NPC 不满三个，抓到后和研究员那里随机数怎么抽还没测：这个任务只做 NPC 是三个的，组队的在任务 62。

## 写测试

- 固定 seed：一路 `catch`、`scientist`、`backpacker` 之后的队伍和旧 `Walker` 一样；`replay` 推到下一个要决定的地方；`offer` 不改状态。

## 什么算完

- `make lint`（ruff 和引用方向检查）、`uv run pyright src/control_switch` 通过。
- 新代码不引用 `games/swsh/lair/`。
- 这个任务的测试通过。
