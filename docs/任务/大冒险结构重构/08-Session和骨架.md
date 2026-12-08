# 任务 08：Session、脚本骨架和 initialize

规则见 [计划](计划.md)「定下来的规则」「引用方向」，这里只写这个任务自己的。开工前先按当时的代码核对「照旧代码哪里搬」里的函数还在不在、有没有变。

## 目标

建 `MaxLairSession`，注册 `swsh/max-lair`，只有 `initialize` 一步，能在一台机器上跑起来、跑完就结束。

## 前提

任务 05、06、07。

## 新文件和接口

- `max_lair/session.py`：`MaxLairSession(SwshSession)`，`CONFIG = MaxLairConfig`，构造函数 `(switch, devices, log)`。挂着：`board`（共用数据）、`run`（自己的 `MachineRun`）、`record`（房主才有的 `HostRecord`）、`state_file`、`is_host`。
- `max_lair/__init__.py`：`STEPS`、`SESSION`、`REQUIRES`、`TITLE_IDS`；`games/registry.py` 加 `swsh/max-lair`。
- `max_lair/steps/initialize.py`：清这台机器日志目录里的文件夹，留 `start` 和 `failed`。

## 照旧代码哪里搬

- `lair/session.py`、`lair/__init__.py`、`lair/steps/initialize.py`。

## 要注意的

- 读数据的服务、规划的服务这个任务里先不建：任务 40 在 Session 里建读数据的服务，任务 41 建规划的服务，任务 54 加上两种都读。
- Session 里不含流程，不判定；改状态的方法只做记账。
- `is_host`：这台机器是不是 `config.machines` 的第一台。

## 写测试

- 没有状态文件时每个字段是默认值；有的时候读回来。
- `load_script("swsh/max-lair")` 有 `STEPS`（只有 `initialize`）、`SESSION`、`REQUIRES`、`TITLE_IDS`。
- `initialize`：只删自己目录下 `start`、`failed` 以外的文件夹。

## 什么算完

- `make lint`（ruff 和引用方向检查）、`uv run pyright src/control_switch` 通过。
- 新代码不引用 `games/swsh/lair/`。
- 这个任务的测试通过。
- 真机：`make start script=swsh/max-lair switch=living` 能启动、跑完 `initialize` 就结束。
