# 任务 20：按 seed 算的规划

规则见 [计划](计划.md)「定下来的规则」「引用方向」，这里只写这个任务自己的。开工前先按当时的代码核对「照旧代码哪里搬」里的函数还在不在、有没有变。

## 目标

房主读到 seed 时用的实现。

## 前提

任务 13、16、17、19。

## 新文件和接口

- `services/planner/seed_planner.py`：`SeedPlanner(data, events, scorer 的建法)`，实现 `Planner`。

## 照旧代码哪里搬

- `run_plan.py` 的 `plan_run`、`assign_lair`、`plan_route`、`decide_step`、`replan_from_now`、`current_hps`、`walker_by_seed`、`walker_now`、`_decide_catch_by_seed`、`_decide_scientist_by_seed`、`_select_route_by_seed` 里算的部分、`check_candidates`、`matching_lair`、`fill_missing_layout`。

## 要注意的

- 这些函数现在一边算一边改 `sw.game`、存盘、写日志、存截图：只留算的部分，要记的东西放在返回值里，由步骤记。
- 读 seed 不在这里：步骤读好传进来。
- 和算好的对不上时的三种情况（照用、按当前血量重算、从现在重算）照旧。
- 路线上记着的研究员没遇到按没有算，照旧。

## 写测试

- 固定 seed：开局算出的首发、路线、整局的选择和旧代码一样。
- 三种对不上的情况；候选和界面上的不一样时多取随机数重算；都对不上抛错。

## 什么算完

- `make lint`（ruff 和引用方向检查）、`uv run pyright src/control_switch` 通过。
- 新代码不引用 `games/swsh/lair/`。
- 这个任务的测试通过。
