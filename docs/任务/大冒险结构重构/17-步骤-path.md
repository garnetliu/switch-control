# 任务 17：步骤 path

## 目标

新脚本 `swsh/max-lair` 加上第三步 `path`：处理路线上的岔路口、背包客、研究员、树果，直到进入战斗，返回 `"battle"`。

旧的 `lair/steps/path.py` 把按键、读画面、算换不换写在一起。新的拆开：按键加确认是 `actions/` 里一个文件一个操作，看画面调任务 09、10 的 `verify`，`steps/path.py` 只组合。研究员那里换不换调 `sw.planner.decide_scientist`，破解和没破解的机器走同一段代码。

行为和旧脚本一样。旧脚本不动。

## 开始前的状态

任务 00～16 已完成。这个任务用得到的（路径都在 `src/control_switch/` 下）：

**通用的**：`control_switch.actions` 的 `press_until(sw, action, condition, what, interval=0.3, timeout=60) -> ImageChecker`、`wait_until(sw, condition, what, interval=0.0, timeout=60) -> ImageChecker`；`control_switch.verify.text.contains(found, text) -> bool`（模糊找字）。

**游戏这一层（`games/swsh/`）**：

- `actions/move_cursor.py`：`move_cursor(sw, read: Callable[[ImageChecker], int], target: int, press: Callable[[], None], what: str, *, max_presses: int = 4) -> None`，先等 `read` 读到不是 -1，再一下一下按到等于 `target`；按了 `max_presses` 下还没到抛 `RuntimeError`。
- `clients/message_log.py`：`MessageLog(label: str)`，`read(lines: tuple[str, str]) -> None`：面板上的两行字一句话显示完了就写进日志，`label` 是日志那一行开头写什么。
- `verify/battle_text_lines.py`：`battle_text_lines(image) -> tuple[str, str]`，底部占满左右的黑色面板的两行字。

**大冒险这一层（`games/swsh/max_lair/`）**：

- `types`：`UNKNOWN_POKEMON = "不知道"`、`Maps`（字典：`type`、`layout`、`rows`、`route`、`current_index`）、`ScientistChoice`（`take`、`who`、`score_text`、`own_after`、`record`、`expected_team`、`planned`）。
- `session.MaxLairSession`，步骤里叫 `sw`：状态 `maps`、`team`、`choices`、`planned`、`expected_team`；`view() -> RunView`、`save()`；`sw.config.wait.stick_tick`、`sw.controller.STICK_MAX`。
  - `sw.data.record_lair_events(map_type, layout, position, events)`：把一段路上遇到的事件记进表里。
  - `sw.planner.missing_layout(view) -> int | None`、`sw.planner.decide_scientist(view) -> ScientistChoice`。
- `clients.Routes(map_type)`：`next_columns(row, col) -> tuple[int, ...]`，从这个节点能走到下一层的哪几列，从小到大。
- `verify`：
  - `path_panel_lines(image) -> tuple[str, str]`：底部中间黑色面板的两行字；
  - `fork_cursor(image, map_type, row, col) -> int`：岔路口的光标在能走到的第几个节点上（顺序和 `next_columns` 一样），认不出是 -1；`row`、`col` 是现在站着的节点；
  - `backpacker_shown(image) -> bool`、`backpacker_items(image) -> list[str]`。
- `actions/save_map_picture.py`（任务 16）：`save_map_picture(sw, image, map_type, layout, index=None) -> None`，文件已经在就不存。
- `steps/join.py` 返回 `"path"`；`__init__.py` 的 `STEPS` 现在有 `initialize`、`join`。

**旧代码**：`games/swsh/lair/steps/path.py`（266 行）；`games/swsh/lair/steps/battle.py` 51–70 行的 `Messages`（已经是 `MessageLog`）；`games/swsh/lair/run_plan.py` 476–543 行（已经是 `Planner.decide_scientist`）、601–610 行（已经是 `Planner.missing_layout`）。

**旧测试**：`tests/games/swsh/lair/steps/test_path.py`、`test_path_screen.py`。

## 约定

### 每个任务都要照做的

- `AGENTS.md`「代码要求」逐条照做，reviewer 逐条查。
- `verify/`（swsh 层和 `max_lair` 里的都一样）的文件只能引用 `ImageChecker`、`control_switch.types`、`control_switch.verify.text` 和同一层的判断；`max_lair/verify/` 可以引用 `swsh/verify/`，反过来不行。要图标库、名字表的由调用方传进来。
- `steps/` 里不出现坐标、颜色、`has_memory` 判断、算分。
- 只被一个函数用的常数写成那个函数的局部变量；`config.py` 里不放坐标、阈值、内存地址；运行时不往 config 里写。
- 行为和旧脚本一样：每个新函数照下面写明的旧代码哪个函数哪几行搬。
- 不改 `games/swsh/lair/`、`tests/games/swsh/lair/`，也不改 `games/swsh/` 下旧的 `field.py`、`pokemon.py`、`scoring.py`、`pk8.py` 和它们的测试；新代码不引用这些旧文件。

### 这个任务的

- 一个文件一个操作，文件名和函数名一样，第一个参数是 `sw: MaxLairSession`。这个任务的 5 个操作都只在大冒险的路线上出现，都放 `games/swsh/max_lair/actions/`；`actions/__init__.py` 只加自己的几行。
- 操作里不写坐标、颜色：看画面一律调 `verify` 的函数。
- `steps/path.py` 只组合，不判断机器能不能读内存。
- 调用的写法（测试靠它替换）：步骤里写 `from .. import actions, verify`，用 `actions.xxx(sw)`、`verify.xxx(image)`；游戏那一层写 `from control_switch.games.swsh import actions as swsh_actions, verify as swsh_verify`。操作里看画面同样写 `verify.xxx(image)`、`swsh_verify.xxx(image)`。
- 日志的文字照旧代码，一个字不改。

### 新文件

| 文件 | 签名 |
|---|---|
| `max_lair/actions/wait_path_event.py` | `wait_path_event(sw, states: Sequence[str], messages: MessageLog) -> tuple[str, ImageChecker]` |
| `max_lair/actions/pass_berry.py` | `pass_berry(sw) -> None` |
| `max_lair/actions/choose_fork.py` | `choose_fork(sw, map_type: str, current: tuple[int, int], target: tuple[int, int]) -> None` |
| `max_lair/actions/pass_backpacker.py` | `pass_backpacker(sw) -> None` |
| `max_lair/actions/answer_scientist.py` | `answer_scientist(sw, take: bool, line: str) -> None` |
| `max_lair/steps/path.py` | `path(sw: MaxLairSession) -> str` |

另外：`max_lair/__init__.py` 的 `STEPS` 加 `"path": path`；`max_lair/steps/__init__.py` 导出 `path`。

### 旧代码每一段去哪

| 旧代码（`lair/steps/path.py`） | 新的去处 |
|---|---|
| `path` 26–34、52–75 | `steps/path.py` 的 `path` |
| `path` 29 `fill_missing_layout` | 步骤：`sw.planner.missing_layout(sw.view())`，不是 `None` 就写进 `sw.maps["layout"]` |
| `path` 36–41 `Messages`、`found` | `MessageLog("路上的文字")` 由步骤建，交给 `actions.wait_path_event` |
| `path` 44–50、`_match_state` 109–127 | `actions.wait_path_event` |
| `_save_map` 78–87 | 步骤调 `actions.save_map_picture`（任务 16 已经写了） |
| `_record_events` 90–106 | 步骤里的私有函数 |
| `_handle_berry` 130–137 | `actions.pass_berry` |
| `_handle_fork` 142–146、157–158 | 步骤：取现在的节点和下一个节点，走完改 `current_index`、存盘 |
| `_handle_fork` 147–156、`_move_fork_cursor` 161–192 | `actions.choose_fork` |
| `_path_cursor_index` 195–202 | `verify.fork_cursor`（任务 09） |
| `_handle_backpacker` 205–220、`_backpacker_shown` 257–266 | `actions.pass_backpacker`；面板在不在是 `verify.backpacker_shown` |
| `_handle_scientist` 231 | 步骤：`sw.planner.decide_scientist(sw.view())` |
| `_handle_scientist` 232–246 | `actions.answer_scientist` |
| `_handle_scientist` 247–254 | 步骤：把结果写进 session、存盘 |

### 每个操作

**`wait_path_event(sw, states, messages)`**：照旧 39–50、109–127 行。等路线上出现 `states` 里的一种画面，返回（哪一种，那张截图）。

- `wait_until`，`what` 是 `路线上的界面`。每看一张截图：先 `messages.read(verify.path_panel_lines(image))`，再认是哪一种。
- 认法：`first = verify.path_panel_lines(image)[0]`。按 `states` 里的顺序（跳过 `"battle"`）用 `contains(first, 关键词)` 比，对上就是它；都没对上并且 `"battle"` 在 `states` 里，`contains(swsh_verify.battle_text_lines(image)[0], "出现了")` 就是 `"battle"`；都不是接着等。
- 关键词写成函数里的局部变量：`backpacker` 是 `遇到了背包客`，`scientist` 是 `遇到了研究员`，`berry` 是 `树果`，`fork` 是 `要走哪条路`。

**`pass_berry(sw)`**：照旧 130–137 行。`press_until` 一直按 `A`，直到 `verify.path_panel_lines(image)[0]` 里没有 `树果`（用 `contains`），`what` 是 `树果的对话结束`。

**`choose_fork(sw, map_type, current, target)`**：照旧 147–156、161–192 行。`current`、`target` 是（层，列）：现在站着的节点和要去的节点。

1. `columns = Routes(map_type).next_columns(*current)`。`target` 的列不在里面抛 `RuntimeError(f"路线目标第 {层} 层第 {列 + 1} 列不在当前节点能走到的 {list(columns)} 里")`（报错里照旧代码印成列表）。
2. 读光标的函数是 `lambda image: verify.fork_cursor(image, map_type, *current)`。`wait_until` 等它读到不是 -1，`what` 是 `岔路口光标`，记下现在在第几个。
3. 目标是第 `columns.index(列)` 个。不在目标上：目标在右边就往右推左摇杆，在左边就往左推（`sw.stick("LEFT", ±sw.controller.STICK_MAX, 0, sw.config.wait.stick_tick)`，右是正），用 `swsh_actions.move_cursor(sw, 读光标的函数, 目标, 推一下摇杆, "岔路口光标", max_presses=len(columns))` 移过去。
4. 写日志 `岔路口光标从第 {开始时的列 + 1} 列移到第 {目标列 + 1} 列`，再 `sw.click("A", 0)`。

**`pass_backpacker(sw)`**：照旧 205–220 行。`wait_until` 等 `verify.backpacker_shown`，`what` 是 `背包客的道具面板`；写日志 `背包客的道具: {verify.backpacker_items(image)}`；`sw.click("A", 0)`；`wait_until` 等 `verify.backpacker_shown` 是假，`what` 是 `背包客的道具面板消失`。

**`answer_scientist(sw, take, line)`**：照旧 232–246 行。`wait_until` 等 `verify.path_panel_lines(image)[0]` 里有 `希望交换成`，`what` 是 `研究员问换不换`；`logging.info(line)`；`sw.click("A" if take else "B", 0)`；`wait_until` 等那行字里没有 `希望交换成`，`what` 是 `研究员问话消失`。换之前画面上看不到要换成哪只，所以不核对画面。

### 步骤 `path(sw)`

照旧 `path`（18–75）：

1. `sw.maps` 不能是 `None`。`layout = sw.planner.missing_layout(sw.view())`，不是 `None` 就 `sw.maps["layout"] = layout`。
2. 记下这一段从哪个节点出发：`start = maps["route"][maps["current_index"]]`；`before`、`after` 两个列表记选岔路之前、之后遇到的事件；`forked = False`；`messages = MessageLog("路上的文字")`；还要认的画面 `states = ("battle", "backpacker", "scientist", "berry", "fork")`。
3. 循环：`state, image = actions.wait_path_event(sw, states, messages)`。
   - `"battle"`：记事件（见下），返回 `"battle"`。
   - `"backpacker"`：`actions.pass_backpacker(sw)`。
   - `"scientist"`：处理研究员（见下）。
   - `"berry"`：`actions.pass_berry(sw)`。
   - `"fork"`：`maps.get("layout")` 不是 `None` 时 `actions.save_map_picture(sw, image, maps["type"], maps["layout"], maps["current_index"])`；走岔路（见下）；`forked = True`。
   - 背包客、研究员、树果处理完，把名字加进 `after`（已经过了岔路）或 `before`。
   - 处理过的那一种从 `states` 里去掉：一次 `path` 里同一种只处理一次。
4. 走岔路：`index = maps["current_index"]`；`index + 1 >= len(maps["route"])` 抛 `RuntimeError("路线规划里没有下一个节点")`；`actions.choose_fork(sw, maps["type"], 现在的节点, 下一个节点)`；`maps["current_index"] = index + 1`；`sw.save()`。
5. 处理研究员（照旧 `_handle_scientist` 223–254）：
   - `choice = sw.planner.decide_scientist(sw.view())`（在等问话之前算，和旧代码一样）。
   - `line = f"研究员：{choice.who}，{'换' if choice.take else '不换'}{choice.score_text}，现在是 {sw.team[0][0]}"`；`actions.answer_scientist(sw, choice.take, line)`。
   - `choice.record` 是真：`sw.choices.append(choice.take)`。
   - `choice.own_after` 不是 `None`：`sw.team[0] = (choice.own_after, 1.0)`；是 `UNKNOWN_POKEMON` 时再写日志 `换了以后自己是谁不知道，等下一场战斗读队伍时再认`。
   - `sw.expected_team = choice.expected_team`；`choice.planned` 不是 `None` 时 `sw.planned = choice.planned`；`sw.save()`。
6. 记事件（照旧 `_record_events` 90–106）：`maps["type"]` 或 `maps.get("layout")` 是 `None` 不记。否则 `sw.data.record_lair_events(类型, 布局, f"{row}-{col}", before)`（`row`、`col` 是 `start`）；`forked` 是真再记一条，位置是 `f"{row}-{col}>{下一层}-{下一列}"`（`maps["route"][maps["current_index"]]`），事件是 `after`；`before` 或 `after` 不是空的写日志 `路上的事件：选岔路之前 {before}，之后 {after}`。

旧 70–71 行「未知的路线分支状态」的分支不搬：`wait_path_event` 只会返回 `states` 里的名字。

## 写测试

一个测试文件测一个操作或一个步骤。测试不引用旧的 `lair`。假时钟、假设备、造 session 的夹具用任务 16 的测试已经有的。`sw.planner`、`sw.data.record_lair_events` 换成会记下调用的假对象。

替换的规矩：替换打在被调用的那个地方（操作里看画面是 `verify.xxx`，就替换 `max_lair.verify` 或 `swsh.verify` 这个包上的 `xxx`；步骤里调操作是 `actions.xxx`，就替换 `max_lair.actions` 这个包上的 `xxx`）；每个换上去的假函数都要断言它被调用过。

**`tests/games/swsh/max_lair/actions/`**：

- `test_wait_path_event.py`：五种画面各认得出；按 `states` 的顺序比；`states` 里没有的那一种出现了不认、接着等；「出现了」读的是整行的黑色面板、别的读的是中间的面板；每张截图的两行字都交给了 `messages.read`；一直没有认得的画面抛 `TimeoutError`。
- `test_pass_berry.py`：按 A 到「树果」没了；一直不消失抛 `TimeoutError`。
- `test_choose_fork.py`：目标在右边往右推、在左边往左推（摇杆的方向和幅度）；光标已经在目标上不推；到了以后按一下 A；日志里的两个列号；目标列走不到抛 `RuntimeError`（不按键）；光标一直认不出、一直不动各抛 `TimeoutError`。
- `test_pass_backpacker.py`：等面板、日志里有五个道具、按一下 A、等面板消失；面板一直不出来、一直不消失各抛 `TimeoutError`。
- `test_answer_scientist.py`：等到问话才写 `line`、才按键；换按 A、不换按 B；按完等问话消失；问话一直不出现、一直不消失各抛 `TimeoutError`。

**`tests/games/swsh/max_lair/steps/test_path.py`**：操作换成假的。

- 直接是战斗：返回 `"battle"`，不调别的操作。
- 背包客、树果、研究员在岔路之前、之后各记进 `before`、`after`；`record_lair_events` 的调用（没走岔路只记节点；走了岔路记节点和那段路；布局是 `None` 不记）；有事件时那条日志。
- 同一种画面处理一次以后，第二次调 `wait_path_event` 的 `states` 里没有它。
- 岔路口：`save_map_picture` 的参数，布局是 `None` 时不调；`choose_fork` 收到现在的节点和下一个节点；走完 `current_index` 加 1、存盘；路线里没有下一个节点抛 `RuntimeError`。
- `missing_layout` 返回数字时写进 `sw.maps["layout"]`，返回 `None` 时不动。
- 研究员：`decide_scientist` 在 `answer_scientist` 之前调；`line` 的文字（换和不换各一条，带 `score_text`）；`record` 是真才加进 `sw.choices`；`own_after` 写进 `sw.team[0]`、是「不知道」时多一条日志；`expected_team` 写进去（是 `None` 也写）；`planned` 不是 `None` 才写；存了盘。
- 步骤文件的源码里没有 `has_memory`、`color_ratio`、`read_text`、`sw.stick`。
- `tests/games/swsh/max_lair/test_package.py`：`STEPS` 里有 `path`。

旧测试里的这些情况，上面要一样覆盖到：`test_path.py` 的整个步骤（7 条）、背包客和树果的超时（3 条）、岔路口（7 条）、存路线图（2 条，在任务 16 的 `test_save_map_picture.py` 和这里步骤的测试里）、记事件（3 条）、研究员的按键和超时。研究员那里怎么算换不换的用例（`test_path.py` 里按 seed 的十几条、`test_path_screen.py` 的 4 条）是任务 05 `Planner.decide_scientist` 的，不在这里；这里只测步骤拿到结果以后做了什么。

## 实现

不能改 `tests/`。

1. 按「约定」建 5 个操作和 `steps/path.py`。
2. `STEPS` 加 `path`。
3. 旧的 `lair` 一行不动。

## 测试

1. `make test` 全过。
2. `make typecheck` 0 报错。
3. `make lint` 没有新增。

## 要在真机上确认的

机器 living，真机命令由主会话跑。游戏停在科学家面前开始，`make start script=swsh/max-lair switch=living`。这个任务做完 `STEPS` 里没有 `battle`，`path` 返回后脚本自己结束，游戏停在第一场战斗开头。只能走到第一个岔路口；后面的岔路口、背包客、研究员、树果要等任务 18、19 做完才走得到，到时在那两个任务的真机里一起看。

- 对照日志：「岔路口光标从第 … 列移到第 … 列」和算好的路线一致；「路上的文字」有内容。
- 对照截图：按 A 之前光标在目标节点上。
- 顺手采（任务 09 里还缺图的），放进 `tests/games/swsh/max_lair/verify/fork_cursor/` 下对应测试函数的文件夹：2x3、3x2 地图的岔路口各一张，记下地图类型、站在第几层第几列、光标在哪个节点。采集卡那台机器（1080p）的「要走哪条路？」一张，放进 `path_panel_lines/` 下。
