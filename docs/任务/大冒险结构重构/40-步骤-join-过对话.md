# 任务 40：join：过科学家的对话，读极矿石和球

规则见 [计划](计划.md)「定下来的规则」「引用方向」，这里只写这个任务自己的。开工前先按当时的代码核对「照旧代码哪里搬」里的函数还在不在、有没有变。

## 目标

一局开头：开新日志、过掉科学家的对话、读极矿石和球、读存档里的神兽。

## 前提

任务 24、32、35、38。

## 新文件和接口

- `max_lair/session.py`：创建时照 `config.host_reader` 建读数据的服务挂在 Session 上。房主：`"memory"` 用 `MemoryReader`，`"screen"` 用 `ScreenReader`（`"both"` 在任务 54 加）；加入的机器一律 `ScreenReader`。选哪个只在这一处写，步骤里不判断。
- `max_lair/steps/join.py` 的第一段；`max_lair/actions/skip_opening_dialog.py`：一直按 A 到开场白的菜单，再按 B 到对话框消失，过程中看到带极矿石的那张截图就留下返回。

## 照旧代码哪里搬

- `steps/join.py` 的 `_prepare_run`、`_read_legends`；`game_state.py` 的 `start_run`、`clear_run_readings`。

## 要注意的

- 步骤的规矩：只组合操作、画面判断和服务；读到的数据、做的决定由步骤记进状态并存盘；不出现坐标、颜色、`has_memory`、算分。全队的数据只有房主读、写进共用数据，别的机器从共用数据取。
- 读到的神兽名单记进状态，不往配置里写；读不出抓过哪些就用配置里手写的，记一条警告。
- 极矿石：操作把那张截图交回来，步骤照 `ore_shots` 传给读数据的服务。
- 每一局开头调 `sw.log.new_round()`、清掉上一局的截图。
- 只有房主读神兽和极矿石（锁图要看极矿石，地图是房主的）。

## 写测试

- 把用到的画面判断、操作、服务换成假的，核对按键顺序、记进状态的内容；房主和加入的机器各一条用例。

## 什么算完

- `make lint`（ruff 和引用方向检查）、`uv run pyright src/control_switch` 通过。
- 新代码不引用 `games/swsh/lair/`。
- 这个任务的测试通过。
- 真机：在 `living` 上跑到这一步结束，对照截图和日志，和旧脚本同一步的日志比。
