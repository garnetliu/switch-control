# 任务 01：剑盾共用的类型、配置和 Session

规则见 [计划](计划.md)「定下来的规则」「引用方向」，这里只写这个任务自己的。开工前先按当时的代码核对「照旧代码哪里搬」里的函数还在不在、有没有变。

## 目标

`games/swsh/` 这一层照 `games/sv/` 的样子放整个游戏共用的东西。这个任务做类型、配置、Session 三个文件，原来的 `pokemon.py`、`field.py` 挪进来之后删掉。

## 前提

无。

## 新文件和接口

- `swsh/types.py`：`Move`、`Pokemon`、`Field`。`Move.name(language)`、`Pokemon.name(language)`、`Pokemon.ability(language)` 的语言必须传，没有默认值。
- `swsh/config.py`：`SwshConfig(BaseConfig)`，只有 `language`、`data_dir` 两项。
- `swsh/session.py`：`SwshSession(Session)`，`config: SwshConfig`、`CONFIG = SwshConfig`，不另写构造函数。

## 照旧代码哪里搬

- `pokemon.py` 的 `Move`、`Pokemon`：字段、默认值、方法原样搬。`Match` 没人用，不搬。`LANGUAGE` 不搬。
- `field.py` 的 `Field`：字段、`TERRAINS`、`WEATHERS`、`change`、`update` 原样搬。
- `game_config.py` 的 `data_dir`、`language` 两项的值。

## 要注意的

- `pokemon.py`、`field.py` 删掉；`games/swsh/lair/` 和 `scripts/` 里引用它们的地方改成引用 `swsh.types`，别的不动。
- `Field.update` 里有一句日志，照搬。
- 游戏的语言只写一处：`SwshConfig.language`。`types.py` 里不再有 `LANGUAGE`，也不出现 `"zh-Hans"`；旧代码里没传语言的 `name()`、`ability()` 调用改成传配置里的语言（`sw.config.language`，拿不到 `sw` 的地方由调用方传进来）。旧脚本 `GameConfig.language` 那一处不动，任务 67 删旧脚本时一起消失。

## 写测试

- `Move`、`Pokemon`、`Field` 的用例从旧测试搬过来改引用，期望值不变。
- `SwshConfig` 是 `BaseConfig` 的子类，`data_dir` 存在。

## 什么算完

- `make lint`（ruff 和引用方向检查）、`uv run pyright src/control_switch` 通过。
- 新代码不引用 `games/swsh/lair/`。
- 这个任务的测试通过。
