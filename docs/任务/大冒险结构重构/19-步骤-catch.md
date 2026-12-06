# 任务 19：步骤 catch

## 目标

新脚本 `swsh/max-lair` 加上第五步 `catch`：打赢之后抓当前这只。首领抓完返回 `"select_pokemon"`；普通对手抓完在换不换的界面决定换不换，返回 `"path"`。

旧的 `lair/steps/catch.py`（150 行）把选球扔球、读界面、算换不换写在一起。新的拆开：选球扔球是 `games/swsh/actions/` 里的一个操作，看画面调任务 12 的 `verify`，读数据调 `sw.reader`，换不换调 `sw.planner.decide_catch`，`steps/catch.py` 只组合。破解和没破解的机器走同一段代码。

行为和旧脚本一样。旧脚本不动。

## 开始前的状态

任务 00～18 已完成。这个任务用得到的（路径都在 `src/control_switch/` 下）：

**通用的**：`control_switch.actions` 的 `press_until(sw, action, condition, what, interval=0.3, timeout=60) -> ImageChecker`、`wait_until(sw, condition, what, interval=0.0, timeout=60) -> ImageChecker`。

**游戏这一层（`games/swsh/`）**：

- `actions/press_until_black.py`（任务 14）：`press_until_black(sw, button: str, what: str, *, timeout: float | None = None) -> None`，一直按 `button` 到整屏变黑。
- `verify`（任务 12）：
  - `catch_option_shown(image) -> bool`：「捕捉 / 不捕捉」菜单在；
  - `ball_picker_shown(image) -> bool`：选球界面在（有「使用」按钮）；
  - `ball_name(image) -> str`：选球界面上现在选中的球的名字，没有是空字符串；
  - `ball_count(image) -> int | None`：这种球还有几个，读不出是 `None`。

**大冒险这一层（`games/swsh/max_lair/`）**：

- `config.MaxLairConfig`：`base_ball`、`legendary_ball`（球的中文名）。
- `types`：`UNKNOWN_POKEMON = "不知道"`、`MapNode`（字典：`col`、`type`、`encounter`）、`SwapScreen`（`hps: list[float] | None`、`caught: str | None`）、`Decision`（`take: bool`、`planned`：重算了后面的选择时是改好的整局选择，没重算是 `None`）。
- `session.MaxLairSession`，步骤里叫 `sw`：状态 `boss`、`team`、`num_caught`、`caught`、`fielded`、`choices`、`planned`；属性 `in_boss_battle`；`current_node() -> MapNode | None`；`record_ball(ball: str, count: int) -> None`；`view()`、`save()`。
  - `sw.reader.read_hps_after_battle() -> list[tuple[str, float]] | None`：「捕捉 / 不捕捉」界面上我方四只打完的血量；读不到是 `None`（读内存没读出来时它自己写警告）。
  - `sw.reader.read_swap_screen(image, stage_type: str | None) -> SwapScreen | None`：换不换的界面上四只的血量和刚抓到的那只；不用读是 `None`。血量没读全时它自己写警告「换不换的界面上队伍的血量没读全，用原来的」，`hps` 是 `None`。
  - `sw.planner.decide_catch(view, caught: str | None) -> Decision`：换不换。日志它自己写。
- `verify.swap_option_shown(image) -> bool`：换不换的界面在。
- `steps/battle.py` 打赢返回 `"catch"`；`STEPS` 现在有 `initialize`、`join`、`path`、`battle`。

**旧代码**：`games/swsh/lair/steps/catch.py`；`games/swsh/lair/readers.py` 124–148 行（`record_hps_after_battle`、`record_swap_screen`）；`games/swsh/lair/run_plan.py` 400–458 行（已经是 `Planner.decide_catch`）。

**旧测试**：`tests/games/swsh/lair/steps/test_catch.py`、`test_catch_screen.py`。

## 约定

### 每个任务都要照做的

- `AGENTS.md`「代码要求」逐条照做，reviewer 逐条查。
- `verify/`（swsh 层和 `max_lair` 里的都一样）的文件只能引用 `ImageChecker`、`control_switch.types`、`control_switch.verify.text` 和同一层的判断；`max_lair/verify/` 可以引用 `swsh/verify/`，反过来不行。要图标库、名字表的由调用方传进来。
- `steps/` 里不出现坐标、颜色、`has_memory` 判断、算分。
- 只被一个函数用的常数写成那个函数的局部变量；`config.py` 里不放坐标、阈值、内存地址；运行时不往 config 里写。
- 行为和旧脚本一样：每个新函数照下面写明的旧代码哪个函数哪几行搬。
- 不改 `games/swsh/lair/`、`tests/games/swsh/lair/`，也不改 `games/swsh/` 下旧的 `field.py`、`pokemon.py`、`scoring.py`、`pk8.py` 和它们的测试；新代码不引用这些旧文件。

### 这个任务的

- 一个文件一个操作。这个任务只有一个操作 `throw_ball`，放 `games/swsh/actions/`，第一个参数是 `sw: SwshSession`：普通的极巨团体战打赢之后也是这个「捕捉」菜单和选球界面（任务 12 的判断也因此放在 `swsh/verify/`）。照任务 14 给这一层定的规矩：只引用 `control_switch.actions`、`control_switch.verify`、`control_switch.games.swsh.session`、`control_switch.games.swsh.verify`；看画面写成 `verify.xxx(image)`（文件开头 `from control_switch.games.swsh import verify`）；不读、不写大冒险的状态。`swsh/actions/__init__.py` 加导出。
- `steps/catch.py` 只组合，不判断机器能不能读内存。调用的写法（测试靠它替换）：`from .. import verify`，`from control_switch.games.swsh import actions as swsh_actions, verify as swsh_verify`，用 `swsh_actions.xxx(sw)`、`swsh_verify.xxx(image)`、`verify.swap_option_shown(image)`。
- 日志的文字照旧代码，除了下面「和旧脚本有意不一样的」写明的那一句。

### 新文件

| 文件 | 签名 |
|---|---|
| `swsh/actions/throw_ball.py` | `throw_ball(sw: SwshSession, ball: str) -> tuple[str, int \| None]` |
| `max_lair/steps/catch.py` | `catch(sw: MaxLairSession) -> str` |

另外：`max_lair/__init__.py` 的 `STEPS` 加 `"catch": catch`；`max_lair/steps/__init__.py` 导出 `catch`。

### 旧代码每一段去哪

| 旧代码 | 新的去处 |
|---|---|
| `catch.py` `catch` 12–34 | `steps/catch.py` 的 `catch` |
| `catch` 19–23 | 步骤：`wait_until` 等 `swsh_verify.catch_option_shown` |
| `catch` 30、`readers.record_hps_after_battle` 124–133 | 步骤：`sw.reader.read_hps_after_battle()`，不是 `None` 写进 `sw.team` |
| `_stage_encounter` 37–42 | 步骤：`sw.current_node()` 的 `encounter` |
| `_caught_name` 45–49 | 步骤里的一句：`这一关记着的 or 界面上读到的` |
| `_decide` 52–59 | 步骤：`sw.planner.decide_catch(sw.view(), caught)`，结果写进 session |
| `_catch_pokemon` 64–65 | 步骤：按是不是首领选球、写「抓第 … 只」 |
| `_catch_pokemon` 66–97、102–107 | `swsh/actions/throw_ball` |
| `_catch_pokemon` 98–100、108 | 步骤：`sw.record_ball`、`sw.num_caught += 1` |
| `_swap_pokemon` 111–128 | 步骤的私有函数 `_swap_pokemon` |
| `_swap_pokemon` 118、`readers.record_swap_screen` 136–148 | 步骤：`sw.reader.read_swap_screen(...)`，血量写进 `sw.team` |
| `_apply_swap` 131–150 | 步骤；按到黑屏用 `swsh_actions.press_until_black` |

### 操作 `throw_ball(sw, ball)`

照旧 66–107 行。在「捕捉 / 不捕捉」的界面上调：选「捕捉」，在选球界面向左翻到 `ball`，扔出去。返回（扔出去的球的名字，扔之前这种球还有几个；没读到是 `None`）。

1. `press_until` 按 `A` 到 `not verify.catch_option_shown(screen)`，`what` 是 `「捕捉」消失`。
2. `image = wait_until` 等 `verify.ball_picker_shown`，`what` 是 `选球界面`。
3. 最多翻 30 下（30 写成局部变量）：`name = verify.ball_name(image)`；`ball in name` 就停；否则 `press_until` 按 `DLEFT` 到 `verify.ball_name(screen)` 不是空的也不是 `name`，`what` 是 `换到左边那种球`，`image` 换成它返回的截图。
4. 翻完 30 下还没找到：`name = verify.ball_name(image)`，写警告 `翻了 30 下也没找到{ball}，扔现在选中的{name}`，`ball = name`。
5. `count = verify.ball_count(image)`；写日志 `选好了{ball}，还有 {count} 个`，`count` 是 `None` 时写 `选好了{ball}，还有几个没读到`。
6. `press_until` 按 `A` 到 `verify.ball_name(screen)` 是空的，`what` 是 `扔出球，选球界面消失`。
7. 返回 `(ball, count)`。

### 步骤 `catch(sw)`

照旧 `catch`（12–34）：

1. `boss = sw.in_boss_battle`（要在抓之前取：抓完 `num_caught` 就变了）。`wait_until` 等 `swsh_verify.catch_option_shown`，`what` 是 `「捕捉 / 不捕捉」`。
2. 首领：抓（见下，用 `sw.config.legendary_ball`）；`sw.caught.append(sw.boss)`；`sw.save()`；写日志 `抓了首领，这一局结束`；返回 `"select_pokemon"`。
3. 普通对手：`hps = sw.reader.read_hps_after_battle()`，不是 `None` 就 `sw.team = hps`；抓（用 `sw.config.base_ball`）；`_swap_pokemon(sw)`；`sw.save()`；返回 `"path"`。

**抓**（旧 `_catch_pokemon` 64–65、98–100、108）：写日志 `抓第 {sw.num_caught + 1} 只`；`thrown, count = swsh_actions.throw_ball(sw, ball)`；`count` 不是 `None` 时 `sw.record_ball(thrown, count - 1)`；`sw.num_caught += 1`。

**`_swap_pokemon(sw)`**（旧 111–150）：

1. `image = wait_until` 等 `verify.swap_option_shown`，`what` 是 `换不换的界面`。
2. `node = sw.current_node()`（这里一定有路线图，是 `None` 抛 `RuntimeError("没有路线图，不知道现在是哪一关")`）。`screen = sw.reader.read_swap_screen(image, node["type"] or None)`。
3. `screen` 不是 `None` 并且 `screen.hps` 不是 `None`：`sw.team = [(name, hp) for (name, _), hp in zip(sw.team, screen.hps)]`。
4. `read = screen.caught if screen else None`；`recorded = node["encounter"] or None`；`caught = recorded or read`。`recorded`、`read` 都有并且不一样：写警告 `换不换的界面上读到刚抓到的是 {read}，路线图上这一关记的是 {recorded}，用后一个`。
5. `sw.caught.append(caught or "")`；`sw.fielded.append(sw.team[0][0])`（这一关是自己现在这只打的）。
6. `decision = sw.planner.decide_catch(sw.view(), caught)`；`sw.choices.append(decision.take)`；`decision.planned` 不是 `None` 时 `sw.planned = decision.planned`。这里不存盘（和旧代码一样，最后一起存）。
7. `own_name = sw.team[0][0]`，`new_name = caught or UNKNOWN_POKEMON`；写日志 `决定换成 {new_name}` 或 `决定不换，继续用 {own_name}`。
8. `swsh_actions.press_until_black(sw, "A" if decision.take else "B", "换不换之后的黑屏")`。
9. 换了：`sw.team[0] = (new_name, 1.0)`，`sw.save()`。队友换没换这里看不到，等下一场战斗重新读队伍。

### 和旧脚本有意不一样的

- 「选好了…」的日志：旧的把界面上读到的字原样写出来（比如 `还有 ×808`），新的 `ball_count` 只给数字，写成 `还有 808 个`；没读到写 `还有几个没读到`。
- 按到黑屏的间隔：旧的 0.3 秒，新的是 `wait.press_interval`（也是 0.3）。

## 写测试

一个测试文件测一个操作或一个步骤。测试不引用旧的 `lair`。

替换的规矩：替换打在被调用的那个地方（操作里是 `verify.xxx`，就替换 `control_switch.games.swsh.verify` 这个包上的 `xxx`；步骤里是 `swsh_actions.xxx`，就替换 `control_switch.games.swsh.actions` 这个包上的 `xxx`）；每个换上去的假函数都要断言它被调用过。

**`tests/games/swsh/actions/test_throw_ball.py`**：用任务 14 在 `tests/games/swsh/actions/conftest.py` 写的假 session、假时钟、画面模型；`verify` 的函数换成读画面模型的假函数。

- 现在选中的就是要的球：按 A 到「捕捉」消失、等选球界面、不按左、按 A 到选球界面消失；返回（球名，数量）。
- 要的球在左边第 3 种：按 3 下左，每下等球名变了才按下一下；返回的是那种球和它的数量。
- 球名里带别的字（`ball in name`）也算找到。
- 翻 30 下没找到：有那条警告，扔现在选中的，返回的球名是现在选中的。
- 数量读不出：返回 `None`，日志是「还有几个没读到」；读得出：日志是「还有 N 个」。
- 「捕捉」一直不消失、选球界面一直不出来、按左球名一直不变、选球界面一直不消失各抛 `TimeoutError`。
- `test_package.py` 加：`__all__` 里有 `throw_ball`。

**`tests/games/swsh/max_lair/steps/test_catch.py`**：`swsh_actions.throw_ball`、`swsh_actions.press_until_black`、`swsh_verify.catch_option_shown`、`verify.swap_option_shown` 换成假的；`sw.reader`、`sw.planner` 换成会记下调用的假对象。

- 首领：`throw_ball` 收到 `legendary_ball`；`sw.caught` 加的是 `sw.boss`；`num_caught` 加 1；存盘；返回 `"select_pokemon"`；没有调 `read_hps_after_battle`、`read_swap_screen`、`decide_catch`、`press_until_black`。
- 普通对手、不换：`throw_ball` 收到 `base_ball`；按 B 到黑屏；`sw.team[0]` 不变；`sw.choices` 加 `False`；返回 `"path"`。
- 普通对手、换：按 A 到黑屏；`sw.team[0]` 是（刚抓到的，1.0）；刚抓到的不知道是谁时是（`UNKNOWN_POKEMON`，1.0）；`sw.choices` 加 `True`。
- 先后：`read_hps_after_battle` 在 `throw_ball` 之前；`read_swap_screen`、`decide_catch` 在 `throw_ball` 之后、`press_until_black` 之前。
- 打完的血量：`read_hps_after_battle` 返回队伍时写进 `sw.team`，`decide_catch` 那时 `sw.view()` 里是它；返回 `None` 时 `sw.team` 不动。
- 换不换的界面：`read_swap_screen` 收到那张截图和这一关的属性；返回 `None` 时 `sw.team` 不动、`caught` 用这一关记着的；`hps` 有时按顺序更新四只的血量、名字不变；`hps` 是 `None` 时血量不动。
- 刚抓到的是谁：这一关记着的优先；没记着用界面上读到的；都没有时 `sw.caught` 加空字符串、`decide_catch` 收到 `None`；两个不一样时有那条警告、用记着的。
- `sw.fielded` 加的是换之前自己那只。
- `decision.planned` 不是 `None` 才写进 `sw.planned`。
- 球的数量：`throw_ball` 返回数量时 `record_ball(球, 数量 - 1)`；返回 `None` 时不调；没找到要的球时记的是实际扔的那种。
- 日志：「抓第 N 只」「决定换成 …」「决定不换，继续用 …」「抓了首领，这一局结束」。
- 「捕捉 / 不捕捉」一直不出来、换不换的界面一直不出来各抛 `TimeoutError`；`press_until_black` 抛的 `TimeoutError` 往外抛。
- 步骤文件的源码里没有 `has_memory`、`color_ratio`、`read_text`、`has_text`。
- `tests/games/swsh/max_lair/test_package.py`：`STEPS` 里有 `catch`。

旧测试里的这些情况，上面要一样覆盖到：`test_catch.py` 的整步（换、不换、首领、先后、血量，10 条）、超时（6 条）、翻球（2 条）；`test_catch_screen.py` 的「不在捕捉界面读血量」「换不换的界面读到的血量记下来」（2 条）。怎么算换不换的用例（`test_catch.py` 的 `test_decide_*`、`test_walker_now_*` 十几条，`test_catch_screen.py` 按血量最低换的 3 条）是任务 05 `Planner.decide_catch` 的；`test_screen_readers_read_balls_*` 是任务 15 的。这里只测步骤拿到结果以后做了什么。

## 实现

不能改 `tests/`。

1. 按「约定」建 `throw_ball` 和 `steps/catch.py`。
2. `swsh/actions/__init__.py` 加导出；`STEPS` 加 `catch`。
3. 旧的 `lair` 一行不动。

## 测试

1. `make test` 全过。
2. `make typecheck` 0 报错。
3. `make lint` 没有新增。

## 要在真机上确认的

机器 living，真机命令由主会话跑。游戏停在科学家面前开始，`make start script=swsh/max-lair switch=living`。这个任务做完，`join → path → battle → catch → path → …` 能一直打到首领；抓完首领（或者输了）返回 `"select_pokemon"`，`STEPS` 里还没有它，脚本自己结束，游戏停在带走宝可梦的界面之前。至少跑 2 局。

- 对照日志：每场「抓第 N 只」「选好了究极球，还有 N 个」和画面上的数量一样；「决定换成 … / 不换 …」和 `decide_catch` 写的分数一致；换了以后下一场「队伍: …」的第一只是换来的那只。
- 对照截图：扔的是要的球；换按的是 A、不换按的是 B。
- 任务 17 里走不到的也在这里看：第二、第三个岔路口，背包客、研究员、树果（遇到了的）。日志里「岔路口光标从第 … 列移到第 … 列」「背包客的道具: …」「研究员：…」和画面一致。
- 顺手采（任务 12 里「等图」的，三个界面现在一张截图都没有），放进对应测试函数的文件夹（`tests/games/swsh/verify/<判断名>/<测试函数名>/`，换不换的界面的放 `tests/games/swsh/max_lair/verify/<判断名>/<测试函数名>/`）：
  - 「捕捉 / 不捕捉」菜单，光标在「捕捉」上；
  - 选球界面：选中究极球一张、按一下左换到另一种球一张，记下图上的球名和数量；
  - 换不换的界面：四只都不是满血的一张、有一只 0 血的一张（遇到了的话）、刚抓到的名字只有两个字的一张（遇到了的话），记下每行的血量和新卡片的名字。
- 任务 09 里还缺的研究员问话、背包客面板的图，遇到了也采。
