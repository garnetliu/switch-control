# 任务 08：initialize 只在脚本开始时跑一次

流程和各角色的规则见 `docs/任务/流程.md`，开始前先读其中写给你这个角色的那一节。

## 目标

`initialize` 只在脚本开始时跑一次；每一局都要做的事挪到 `join` 开头。一局结束后 `select_pokemon` 返回 `"join"`，不再回到 `initialize`。
每一局实际按的键、读的数、写的日志和现在一样。

## 开始前的状态

- `lair/__init__.py`：`START = "initialize"`，步骤 `initialize → join → path → battle → catch → … → select_pokemon → initialize`。
- `steps/initialize.py` 的 `initialize`，每一局都跑：
  1. `new_log(sw, "start")`：每一局一个日志文件。
  2. `sw.frames.clear()`：上一局没出错，截图丢掉。
  3. 一直按 A 到开场白的菜单（最后一项「还是先算了」）出现：中途退出的罚款提醒、其它提示都过掉。
  4. 一直按 B 到对话框消失。
  5. 读极矿石（`sw.game.dynite_ore = sw.ore_count()`，存档），日志「极矿石还有 N 个」；读球的数量，日志「抓宝可梦用的…还有 N 个」，不知道道具编号的记警告。
  6. `_clean_logs(sw)`：清空日志目录里 `start`、`failed` 以外的东西，日志「清空 … 的日志，删掉 N 个文件」。
- `steps/join.py` 的 `join`：`sw.game.start_run()` → `_read_legends` → `_select_target`（按 A 开始对话）→ …
- `steps/select_pokemon.py` 的 `select_pokemon`：两个分支都返回 `"initialize"`。锁定这张图时先 `restart(sw)`。
- 日志目录里的图（`maps/` 下每种地图类型存的路线图、闪光和战果截图）在 `log_dir` 下，`_clean_logs` 每局都会清一次。

## 约定

### `initialize`

只做脚本开始时一次的事：

1. `_clean_logs(sw)`（原样）。
2. 返回 `"join"`。

文档字符串写清楚：只在脚本开始时跑一次，每一局的准备在 `join` 开头。

### `join`

开头加一个私有函数 `_prepare_run(sw)`，在 `sw.game.start_run()` 之前调，按原来的顺序做「开始前的状态」里 `initialize` 的 1～5，日志文字不变。

### `select_pokemon`

两个分支都返回 `"join"`，文档字符串跟着改。

### 清日志

`_clean_logs` 只在脚本开始时清一次：一次跑很多局时，后面几局的闪光、战果截图不会再被下一局清掉。这是有意的。

## 写测试

1. `initialize`：只清日志、返回 `"join"`；一次按键都没有，内存一次都没读。
2. `join`：开头按原来 `initialize` 的顺序按键（先 A 到「还是先算了」，再 B 到对话框消失）、开新日志、清截图、读极矿石和球；这些发生在 `start_run` 之前。
3. `select_pokemon`：一只没抓到、有闪光、没闪光锁定、没闪光不锁定，四种都返回 `"join"`。
4. 原来 `test_initialize.py` 里测按键、读极矿石、读球的用例挪到 `test_join.py`，断言不变。

## 实现

不能改 `tests/`。

1. 照「约定」改 `initialize.py`、`join.py`、`select_pokemon.py`。
2. `lair/README.md` 的步骤表跟着改：initialize 是「脚本开始时清日志」，join 加上「过掉科学家的对话、读极矿石和球」。

## 测试

1. `make test` 全过。
2. `make typecheck` 0 报错。
3. `make lint` 没有新增。
4. `grep -n '"initialize"' src/control_switch/games/swsh/lair/steps/*.py` 没有结果。

## 要在真机上确认的

机器 living，剑盾停在科学家面前。

- `make start script=swsh/lair switch=living` 连着打两局：
  - 「清空 … 的日志」只在开头出现一次。
  - 每一局开头都有「极矿石还有」「抓宝可梦用的…还有」，每一局一个新的日志文件。
  - 第二局正常开始（锁定了这张图时，重启游戏后的罚款提醒也被过掉）。
- 停的条件：日志里第二局的战报之后，又出现第三局的「极矿石还有」。
