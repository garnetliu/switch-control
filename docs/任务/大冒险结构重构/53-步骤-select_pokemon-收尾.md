# 任务 53：select_pokemon：记胜负、锁不锁图、战报、收尾

规则见 [计划](计划.md)「定下来的规则」「引用方向」，这里只写这个任务自己的。开工前先按当时的代码核对「照旧代码哪里搬」里的函数还在不在、有没有变。

## 目标

一局结束：记账、定锁不锁、发战报、带走或重启或回到科学家面前。

## 前提

任务 52、22、23。

## 新文件和接口

- `max_lair/steps/select_pokemon.py` 的后半；`max_lair/actions/take_pokemon.py`、`back_to_scientist.py`。

## 照旧代码哪里搬

- `steps/select_pokemon.py` 的 `select_pokemon`、`_no_catch`、`_decide_next_run`、`_take`、`_back_to_scientist`、`_press_until_black`；`game_state.py` 的 `finish_run` 里记账的那一半。

## 要注意的

- 步骤的规矩：只组合操作、画面判断和服务；读到的数据、做的决定由步骤记进状态并存盘；不出现坐标、颜色、`has_memory`、算分。全队的数据只有房主读、写进共用数据，别的机器从共用数据取。
- 记胜负、抓到的数量、闪光是记账，在步骤里做；锁不锁调任务 22 的服务。
- 战报先发，再按键收尾：收尾卡住也不影响战报。
- 闪光不止一只时不替人选：发通知后退出程序，照旧。
- 不带走时每一下都用 `press_until_changed`（原因见旧代码的注释，照搬）。
- 选的是「不指定」只打这一局。
- 锁不锁、重启只有房主做。

## 写测试

- 把用到的画面判断、操作、服务换成假的，核对按键顺序、记进状态的内容；房主和加入的机器各一条用例。
- 带走闪光、锁定重启、不锁定回科学家、一只都没抓到四种。

## 什么算完

- `make lint`（ruff 和引用方向检查）、`uv run pyright src/control_switch` 通过。
- 新代码不引用 `games/swsh/lair/`。
- 这个任务的测试通过。
- 真机：在 `living` 上打完一整局，战报和旧脚本的格式一样。
