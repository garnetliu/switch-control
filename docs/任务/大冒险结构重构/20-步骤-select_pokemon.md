# 任务 20：步骤 select_pokemon

## 目标

新脚本 `swsh/max-lair` 加上最后一步 `select_pokemon`：一局结束，逐只查抓到的是不是闪光、存截图、发战报，然后带走闪光、重启游戏保留这张图、或者不带走回到科学家面前。这一局选的是「不指定」返回 `"done"`（不在 `STEPS` 里，入口的循环结束），否则返回 `"join"`。

旧的 `lair/steps/select_pokemon.py`（441 行）把按键、看画面、锁不锁、115 行的战报写在一起。新的拆开：

- 按键加确认是 `max_lair/actions/` 里一个文件一个操作；
- 看画面调任务 13 的 `verify`；
- 锁不锁调 `sw.planner.decide_lock`；
- 战报的文字放进 `RunTexts`（任务 16 建的 `clients/run_texts.py`），发出去是一个操作，两件事分开；
- `steps/select_pokemon.py` 只组合。

行为和旧脚本一样，除了「和旧脚本有意不一样的」写明的几处。旧脚本不动。

## 开始前的状态

任务 00～19 已完成。这个任务用得到的（路径都在 `src/control_switch/` 下）：

**通用的**：

- `control_switch.actions`（包）：`capture(sw, what)`、`press_until(sw, action, condition, what, interval=0.3, timeout=60) -> ImageChecker`、`wait_until(sw, condition, what, interval=0.0, timeout=60) -> ImageChecker`、`restart(sw) -> None`（关掉游戏再重新打开进到游戏里）。`restart` 的实现在 `control_switch/actions/restart.py`，里面先后调同一个文件里的 `restart_to_title`、`enter_game`，会按 HOME。
- `control_switch.verify.text.contains(found, text) -> bool`。
- `BaseConfig.shiny_dir`（`runs/shinys`）。

**游戏这一层（`games/swsh/`）**：

- `actions`：
  - `press_until_black(sw, button: str, what: str, *, timeout: float | None = None) -> None`（任务 14）；
  - `move_cursor(sw, read: Callable[[ImageChecker], int], target: int, press: Callable[[], None], what: str, *, max_presses: int = 4) -> None`（任务 14）：先等 `read` 读到不是 -1，再一下一下按到等于 `target`；
  - `move_menu_cursor(sw, image, options: Sequence[tuple[str, Rect]], target: int | str, what: str) -> int`（任务 16）：竖排菜单上按方向键下把光标移到第 `target` 项，`image` 是菜单的截图。
- `verify`（任务 13、08）：
  - `summary_name(image) -> str`：能力页上的名字，读不出是空字符串；
  - `summary_sprite_drawn(image) -> bool`：能力页右边的宝可梦画出来了；
  - `shiny_value(image) -> float`：闪光标志那一小块的数值（0 到 255）；`is_shiny(image) -> bool`；
  - `yes_no_cursor(image) -> int`：「是 / 否」的光标，0 是「是」，1 是「否」，认不出 -1；
  - `white_dialog_line(image) -> str`：白色对话框第一行的字。

**大冒险这一层（`games/swsh/max_lair/`）**：

- `config.MaxLairConfig`：`shiny_dir`、`language`。
- `session.MaxLairSession.log_folder(name: str) -> Path`：日志目录下这台机器自己的文件夹（`log_dir / name / 机器名`）。不是闪光的战果截图存 `sw.log_folder("results")`，几台机器同时跑不混在一起。
- `types`：`UNKNOWN_POKEMON = "不知道"`、`Maps`（`rows`：`{"层": [节点, ...]}`，节点有 `encounter`；`route`：`[(层, 列), ...]`，第一个是起点、最后一个是首领）、`LockDecision`（`lock: bool`、`text: str`、`path_results: list[bool]`）。
- `session.MaxLairSession`，步骤里叫 `sw`：
  - 状态 `boss`、`maps`、`candidates`、`lock_pokemon_index`、`lock_results`、`lock_path`、`path_results`、`route_score`、`num_caught`、`caught`、`faints`、`started`（这一局开始的时间戳）、`unspecified`；属性 `lives`；
  - `record_result(shinies: Sequence[int]) -> bool`：一局结束记账（`lock_results` 加一项、`caught_total`、闪光记录），不改 `lock_path`、`path_results`，不存盘；
  - `view()`、`save()`；`sw.data`（`pokemon_object(name_id)` 有 `name(language)`、`types`）；`sw.notifier.send(text, files=...)`、`sw.notifier.send_everyone(text, files=...)`；
  - `sw.planner.decide_lock(view, took_shiny: bool, minutes: float) -> LockDecision`：锁不锁。那条「倒下 … 次，用时 … 分钟，…」的日志它自己写；
  - `sw.texts`：`RunTexts(data, language)`（任务 16），现在有 `name`、`rentals_line`、`path_diagram`、静态的 `display_width(text) -> int`。
- `actions/read_supplies.py`（任务 16）：`read_supplies(sw) -> tuple[int | None, dict[str, int]]`，读极矿石和球的数量（读到极矿石时它自己调 `sw.samples.ore`）。
- `verify`（任务 13）：
  - `result_title_shown(image) -> bool`：带走宝可梦的列表在；
  - `result_cursor(image, count: int) -> int`：列表的光标在第几只上，认不出 -1；`count` 是 1 时一直是 -1（只有一行，画面上分不出）；
  - `result_preview_drawn(image) -> bool`：列表左边的宝可梦画出来了；
  - `result_option_menu(image) -> list[tuple[str, Rect]]`：列表上按 A 弹出的「选择 / 查看能力 / 取消」画完了返回三项，没画完返回空列表；
  - `view_ability_shown(image) -> bool`：弹出的菜单里「查看能力」那一项在。
- `steps/catch.py`、`steps/battle.py` 会返回 `"select_pokemon"`；`STEPS` 现在有 `initialize`、`join`、`path`、`battle`、`catch`。

**旧代码**：`games/swsh/lair/steps/select_pokemon.py`；`games/swsh/lair/game_state.py` 196–246 行 `finish_run`（前一半已经是 `record_result`，后一半是 `Planner.decide_lock`）。

**旧测试**：`tests/games/swsh/lair/steps/test_select_pokemon.py`。

## 约定

### 每个任务都要照做的

- `AGENTS.md`「代码要求」逐条照做，reviewer 逐条查。
- `verify/`（swsh 层和 `max_lair` 里的都一样）的文件只能引用 `ImageChecker`、`control_switch.types`、`control_switch.verify.text` 和同一层的判断；`max_lair/verify/` 可以引用 `swsh/verify/`，反过来不行。要图标库、名字表的由调用方传进来。
- `steps/` 里不出现坐标、颜色、`has_memory` 判断、算分。
- 只被一个函数用的常数写成那个函数的局部变量；`config.py` 里不放坐标、阈值、内存地址；运行时不往 config 里写。
- 行为和旧脚本一样：每个新函数照下面写明的旧代码哪个函数哪几行搬。
- 不改 `games/swsh/lair/`、`tests/games/swsh/lair/`，也不改 `games/swsh/` 下旧的 `field.py`、`pokemon.py`、`scoring.py`、`pk8.py` 和它们的测试；新代码不引用这些旧文件。

### 这个任务的

- 一个文件一个操作，文件名和函数名一样，第一个参数是 `sw: MaxLairSession`。这个任务的 8 个操作都放 `games/swsh/max_lair/actions/`：带走宝可梦的列表、战果截图的目录、战报都只有大冒险有。能力页别处也有，但这里是「在大冒险的战果里逐只翻、存图、发通知」，所以也在这一层；看能力页用的判断是 `swsh/verify/` 的。
- 操作里不写坐标、颜色：看画面一律调 `verify` 的函数。
- 调用的写法（测试靠它替换）：步骤里 `from .. import actions, verify`，`from control_switch import actions as common_actions`，`from control_switch.games.swsh import actions as swsh_actions`；用 `actions.xxx(sw)`、`verify.xxx(image)`、`swsh_actions.xxx(sw, ...)`、`common_actions.restart(sw)`。操作里看画面写 `verify.xxx(image)`、`swsh_verify.xxx(image)`；调游戏那一层的操作写 `swsh_actions.xxx`；调同一个文件夹里的操作写 `from .xxx import xxx`。
- 重启只能写成 `common_actions.restart(sw)`，不能 `from control_switch.actions import restart`：后一种写法测试替换不到，会真的去跑重启的按键。
- 不在 `max_lair/` 根目录加新文件。战报的文字加进 `clients/run_texts.py`，战报用的数据类加进 `types.py`。
- 日志和战报的文字照旧代码，除了「和旧脚本有意不一样的」写明的。

### 新文件和要改的文件

| 文件 | 签名 |
|---|---|
| `max_lair/actions/open_summary.py` | `open_summary(sw) -> None` |
| `max_lair/actions/check_summaries.py` | `check_summaries(sw, names: Sequence[str]) -> list[tuple[float, bool]]` |
| `max_lair/actions/back_to_result_list.py` | `back_to_result_list(sw) -> None` |
| `max_lair/actions/save_result_picture.py` | `save_result_picture(sw, image: ImageChecker, kind: str, shiny: bool) -> Path` |
| `max_lair/actions/save_list_pictures.py` | `save_list_pictures(sw, results: Sequence[bool]) -> None` |
| `max_lair/actions/move_result_cursor.py` | `move_result_cursor(sw, index: int, count: int) -> None` |
| `max_lair/actions/decline_all.py` | `decline_all(sw) -> None` |
| `max_lair/actions/send_report.py` | `send_report(sw, report: str) -> None` |
| `max_lair/steps/select_pokemon.py` | `select_pokemon(sw: MaxLairSession) -> str` |
| `max_lair/types.py`（加） | `RunReport`，见下 |
| `max_lair/clients/run_texts.py`（加） | `RunTexts.report(run: RunReport) -> str`、静态的 `RunTexts.pad(text: str, width: int) -> str` |

另外：`max_lair/__init__.py` 的 `STEPS` 加 `"select_pokemon": select_pokemon`；`max_lair/steps/__init__.py` 导出 `select_pokemon`；`actions/__init__.py` 加这 8 个。

### 旧代码每一段去哪

| 旧代码（`lair/steps/select_pokemon.py`） | 新的去处 |
|---|---|
| `select_pokemon` 23–36 | `steps/select_pokemon.py` 的 `select_pokemon` |
| `_no_catch` 39–47 | 步骤的私有函数 `_no_catch` |
| `_check_shiny` 50–70 | 步骤的私有函数 `_check_shiny` |
| `_check_shiny` 55–59 | 步骤：`wait_until` 等 `verify.result_title_shown` |
| `_check_shiny` 63–68 | `actions.back_to_result_list` |
| `_save_list_screenshots` 73–99 | `actions.save_list_pictures`；84–96 行的条件是 `verify.result_preview_drawn` |
| `_save_screenshot` 102–114 | `actions.save_result_picture` |
| `_decide_next_run` 117–135 | 步骤的私有函数 `_finish_run`（记账、锁不锁、战报）和 `_leave`（按键收尾） |
| `finish_run`（`game_state.py` 196–246） | 步骤：`sw.record_result(...)`、`sw.planner.decide_lock(...)`，结果写进 session |
| `_report` 158–240（拼文字） | `RunTexts.report`；要的数据由步骤的私有函数 `_run_report` 装进 `RunReport` |
| `_report` 236、238（读极矿石和球） | 步骤：`actions.read_supplies(sw)`（任务 16） |
| `_report` 242–252（写日志、找截图、发通知） | `actions.send_report` |
| `_display_width` 255–257 | `RunTexts.display_width`（任务 16 已经有，这里不再写一份） |
| `_pad` 260–262 | `RunTexts.pad` |
| `_take` 265–280 | 步骤的私有函数 `_take` |
| `_move_list_cursor` 283–297 | `actions.move_result_cursor`；读光标是 `verify.result_cursor` |
| `_find_shiny` 303–328 | `actions.open_summary` |
| `_find_shiny` 329–364 | `actions.check_summaries`；330 行取名字留在步骤 |
| `_option_menu_drawn` 367–375 | `verify.result_option_menu`（任务 13） |
| `_summary_name` 378–383、`_shiny_value` 410–421、`_is_shiny` 424–426 | `swsh_verify.summary_name`、`shiny_value`、`is_shiny`（任务 13） |
| `_back_to_scientist` 386–407 | `actions.decline_all` |
| `_press_until_black` 429–441 | `swsh_actions.press_until_black(sw, "A", "转场黑屏", timeout=sw.config.wait.timeout * 2)` |

### 每个操作

**`open_summary(sw)`**：照旧 303–328 行。在带走列表上（光标在第一只）调，打开第一只的能力页。

1. `press_until` 按 `A` 到 `verify.view_ability_shown`，`what` 是 `「选择 / 查看能力 / 取消」`。
2. `image = wait_until` 等 `verify.result_option_menu(screen)` 不是空的，`what` 是 `「选择 / 查看能力 / 取消」画完`。旧 310–311 行的注释搬过来。
3. `swsh_actions.move_menu_cursor(sw, image, verify.result_option_menu(image), 1, "战果菜单")`：目标传第几项（1 是中间的「查看能力」），不传文字，OCR 会认错字。
4. `press_until` 按 `A` 到 `not verify.view_ability_shown(screen)`，`what` 是 `进资料页`。

**`check_summaries(sw, names)`**：照旧 331–364 行。在第一只的能力页上调，`names` 是按抓到的顺序每只的名字（写日志用，不拿来比画面）。返回每只的（闪光标志的数值，是不是闪光）。

对每一只（`index` 从 0 数）：

1. `image = wait_until` 等 `swsh_verify.summary_name(screen)` 不是空的，`what` 是 `资料页上第 {index + 1} 只（{name}）的名字`；`shown = swsh_verify.summary_name(image)`；`value = swsh_verify.shiny_value(image)`；`shiny = swsh_verify.is_shiny(image)`。
2. 是闪光：写警告 `闪光！第 {index + 1} 只 {name}`；`image = wait_until` 等 `swsh_verify.summary_sprite_drawn`，`what` 是 `资料页右边的宝可梦`；`path = save_result_picture(sw, image, "summary", True)`；`sw.notifier.send_everyone(f"闪光！第 {index + 1} 只 {name}", files=[path])`。
3. 不是：写日志 `第 {index + 1} 只「{name}」不是闪光`。
4. 记下 `(value, shiny)`。
5. 只有 1 只就结束（翻页名字不会变，会一直等到超时）。多只时每只之后（最后一只也翻，绕回第一只）：`press_until` 往下推左摇杆（`sw.stick("LEFT", 0, -sw.controller.STICK_MAX, sw.config.wait.stick_tick)`）到 `swsh_verify.summary_name(screen)` 不是空的也不是 `shown`，`what` 是 `资料页换到下一只`。

**`back_to_result_list(sw)`**：照旧 63–68 行。`press_until` 按 `B` 到 `verify.result_title_shown`，`what` 是 `回到带走宝可梦的界面`。

**`save_result_picture(sw, image, kind, shiny)`**：照旧 102–114 行。`kind` 是 `"summary"`（资料页）或 `"list"`（带走列表）。闪光的存进 `sw.config.shiny_dir`、文件名是 `{时间}-shiny-{kind}.jpg`；不是的存进 `sw.log_folder("results")`、文件名是 `{时间}-{kind}.jpg`；时间是 `time.strftime("%Y%m%d-%H%M%S")`。建目录、`image.save(str(path))`、写日志 `战果截图: {path}`；闪光的再 `sw.click("CAPTURE", 0)`（Switch 自己也截一张）。返回 `path`。

**`save_list_pictures(sw, results)`**：照旧 73–99 行。在带走列表上（光标在第一只）调，`results` 是每只是不是闪光。从第一只往下：是闪光的或者是最后一只，`image = wait_until` 等 `verify.result_preview_drawn`（`what` 是 `列表左边的宝可梦`），`save_result_picture(sw, image, "list", shiny)`；不是最后一只就 `move_result_cursor(sw, index + 1, len(results))`。

**`move_result_cursor(sw, index, count)`**：照旧 283–297 行。把带走列表的光标移到第 `index` 只，`count` 是列表里有几只。

1. `count == 1`：直接返回。只有一只时光标只能在它上面，而 `verify.result_cursor` 这时一直读成 -1（旧代码在这里会等到超时）。
2. 读光标的函数是 `lambda image: verify.result_cursor(image, count)`。`wait_until` 等它不是 -1，`what` 是 `带走列表的光标`，记下现在的位置。
3. 已经在 `index` 上：返回。目标在上面往上推左摇杆（`+sw.controller.STICK_MAX`），在下面往下推（`-STICK_MAX`），`swsh_actions.move_cursor(sw, 读光标的函数, index, 推一下, "带走列表的光标", max_presses=count)`。

**`decline_all(sw)`**：照旧 386–407 行。

1. `image = press_until` 按 `B` 到 `contains(swsh_verify.white_dialog_line(screen), "不带宝可梦回去") and swsh_verify.yes_no_cursor(screen) >= 0`，`what` 是 `不带走的确认`。
2. `swsh_verify.yes_no_cursor(image) != 0`：`press_until` 按 `DUP` 到光标是 0，`what` 是 `不带走的确认的光标在「是」上`。旧 389 行的注释（为什么一定要在「是」上）搬过来。

**`send_report(sw, report)`**：照旧 242–252 行。`logging.info("\n" + report)`；这一局存下的战果截图是 `sw.config.shiny_dir`、`sw.log_folder("results")` 两个目录（不存在的跳过）里修改时间不早于 `sw.started` 的 `*.jpg`，排好序；`sw.notifier.send("```\n" + report + "\n```", files=files)`。

### `RunReport` 和 `RunTexts.report`

`types.py` 加（不可变的数据类）：

```python
@dataclass(frozen=True)
class RunReport:
    """写一局战报要的数据。"""
    round: int                           # 第几轮：lock_results 的长度
    num_caught: int
    lives: int
    minutes: float
    stages: Sequence[str]                # 路线上三关对手的 name_id，没记着是空字符串；没有路线是空的
    boss: str                            # 首领的 name_id，不知道是空字符串
    starter: tuple[str, int] | None      # 首发的 name_id 和它是候选里第几只（从 0 数）；不知道是 None
    route_score: float
    faints: Sequence[int]                # 每场倒下几次
    checks: Sequence[tuple[float, bool]] # 每只抓到的：闪光标志的数值、是不是闪光
    restart: bool                        # 要不要重启游戏保留路线
    lock_text: str                       # LockDecision.text
    ore: int | None
    balls: Mapping[str, int]
```

`RunTexts.report(run) -> str`：照旧 `_report` 158–240 行拼出整份战报（多行，用 `"\n"` 连），只拼文字。和旧代码的对应：

- 宝可梦的名字、属性用旧 162–172 行那三个小函数的写法（写成这个 class 的私有方法）：name_id 是空字符串或 `UNKNOWN_POKEMON` 时是 `?`；名字是 `data.pokemon_object(name_id).name(language)`，不是 `RunTexts.name`（那个给地区形态加括号，是开局日志用的）。
- 第 1、2 行：`第 {round} 轮战报：`；`won = num_caught == 4`，`overtime = not won and lives > 0`，`{胜 / 负（超回合） / 负}，倒下 {4 - lives} 次，{minutes:.1f} 分钟，抓到 {num_caught}/4`。
- `路线：` 是 `stages` 的名字用 ` → ` 连，空的写 `?`。
- `得分：{route_score:.3f}，首发 {名字}（第 {序号 + 1} 位）`，`starter` 是 `None` 时首发写 `?`。
- `逐关：` 照旧 196–223 行，对手是 `[*stages, boss]`；对齐用 `RunTexts.display_width`、`RunTexts.pad`。闪光那一行见下面「不一样的」。
- `处理：` 照旧 225–234 行，闪光的序号从 `checks` 里是闪光的那几只得出。
- `锁定：{lock_text}`；`剩余：` 照旧 237–240 行。

`RunTexts.pad(text, width)`：照旧 260–262 行。

### 步骤 `select_pokemon(sw)`

照旧 23–36 行：`sw.num_caught == 0` 走 `_no_catch(sw)`，否则 `checks = _check_shiny(sw)`、`decision = _finish_run(sw, checks)`、`_leave(sw, checks, decision)`。最后 `sw.unspecified` 是真：写日志 `选的是不指定，只打这一局，停止`，返回 `"done"`；否则返回 `"join"`。

**`_check_shiny(sw) -> list[tuple[float, bool]]`**（旧 50–70）：

1. `wait_until` 等 `verify.result_title_shown`，`what` 是 `带走宝可梦的界面`。
2. `actions.open_summary(sw)`；`names = [sw.data.pokemon_object(name_id).name(sw.config.language) for name_id in sw.caught]`；`checks = actions.check_summaries(sw, names)`。
3. `actions.back_to_result_list(sw)`；`actions.save_list_pictures(sw, [shiny for _, shiny in checks])`；返回 `checks`。

**`_finish_run(sw, checks) -> LockDecision`**（旧 125–126、`finish_run`）：记账、算锁不锁、发战报。战报要在收尾的按键之前发：按键卡住或出错不影响战报。

1. `shinies` 是 `checks` 里是闪光的那几只的序号；`sw.record_result(shinies)`。
2. `minutes = (time.time() - sw.started) / 60`；`decision = sw.planner.decide_lock(sw.view(), bool(shinies), minutes)`（要在 `record_result` 之后取 `view()`）。
3. `sw.lock_path = decision.lock`；`sw.path_results = decision.path_results`；`sw.save()`。
4. `ore, balls = actions.read_supplies(sw)`；`report = sw.texts.report(_run_report(sw, checks, decision, minutes, ore, balls))`；`actions.send_report(sw, report)`。
5. 返回 `decision`。

**`_run_report(...) -> RunReport`**：从 session 取数装进 `RunReport`。`round = len(sw.lock_results)`；`stages`：`sw.maps` 不是 `None` 并且 `route` 不是空的时是 `[maps["rows"][str(row)][col]["encounter"] for row, col in maps["route"][1:-1]]`，否则空列表；`starter`：`sw.lock_pokemon_index` 不是 `None` 并且小于 `len(sw.candidates)` 时是 `(sw.candidates[序号], 序号)`，否则 `None`；`restart = decision.lock`；`lock_text = decision.text`；别的同名照抄。

**`_no_catch(sw)`**（旧 39–47）：写日志 `一只都没抓到`；`decision = _finish_run(sw, [])`；`decision.lock` 是真：写日志 `重启游戏，keep path`，`common_actions.restart(sw)`。不按别的键（打完直接回到了科学家面前，后面交给 `join`）。

**`_leave(sw, checks, decision)`**（旧 127–135）：

- 有闪光：`_take(sw, shinies)`，再 `swsh_actions.press_until_black(sw, "A", "转场黑屏", timeout=sw.config.wait.timeout * 2)`。
- 没有闪光、`decision.lock` 是真：写日志 `重启游戏，keep path`，`common_actions.restart(sw)`。
- 都不是：`actions.decline_all(sw)`，再同样按 A 到转场黑屏。

**`_take(sw, shinies)`**（旧 265–280）：不止一只：`text = f"这一局有 {len(shinies)} 只闪光（第 {用「、」连的序号} 只），程序停在带走宝可梦的列表上，等你来选"`，写警告、`sw.notifier.send_everyone(text)`、`raise SystemExit(text)`（不是出错：一局只能带走一只，程序不替人选）。只有一只：`actions.move_result_cursor(sw, index, sw.num_caught)`，写日志 `带走了第 {index + 1} 只 {sw.caught[index]}`。

### 和旧脚本有意不一样的

- 战报里闪光那一行：旧的是 `闪光（12.34 / 阈值 10）`，新的是 `闪光（12.34）`、`非闪（03.20）`。阈值现在是 `swsh_verify.is_shiny` 里的局部变量，战报拿不到，也不该再抄一份。是不是闪光用 `checks` 里的结果，不再拿数值重算。
- 战报的得分那一行不再有 `（三关 …，首领 …）`：`stage_score`、`boss_score` 任务 01 已经去掉了（旧代码里永远是 0，从来没印出来过）。
- 只抓到 1 只并且是闪光：旧的 `_move_list_cursor` 会一直等到超时（列表只有一行时光标读成 -1），新的 `move_result_cursor` 直接返回，接着按 A 带走。
- 带走列表移光标：旧的一直推到光标等于目标，新的用 `move_cursor` 一格一格确认。
- 弹出的菜单选「查看能力」：旧的按文字找，新的按位置（第 2 项）。

## 写测试

一个测试文件测一个操作、一个步骤或一个 class。测试不引用旧的 `lair`。假时钟、假设备、造 session 的夹具用前面任务已经有的。

替换的规矩：替换打在被调用的那个地方（操作里看画面是 `verify.xxx`，就替换 `max_lair.verify` 或 `swsh.verify` 这个包上的 `xxx`；步骤里调操作是 `actions.xxx`，就替换 `max_lair.actions` 这个包上的 `xxx`；重启替换 `control_switch.actions` 这个包上的 `restart`）；每个换上去的假函数都要断言它被调用过。

**重启不能真的跑**：在 `tests/games/swsh/max_lair/steps/conftest.py` 加一个自动生效的夹具，把 `sys.modules["control_switch.actions.restart"]` 这个模块里的 `restart_to_title`、`enter_game` 换成一调就 `pytest.fail("测试里真的跑了重启")` 的函数。这样万一步骤里的写法让替换没打中，测试会失败，不会去按 HOME。会重启的用例再断言：假的 `restart` 被调了一次，假设备上没有按过 `HOME`。

**`tests/games/swsh/max_lair/actions/`**（`verify` 换成读画面模型的假函数；同一个文件夹里的操作不换，目录用临时目录）：

- `test_open_summary.py`：按 A 到菜单出来、不再按键等到菜单画完、光标移到第 2 项、按 A 到菜单消失；菜单一直不出来、一直画不完、能力页一直进不去各抛 `TimeoutError`。
- `test_check_summaries.py`：4 只都不是闪光：返回 4 个（数值，`False`），翻了 4 次页，每只一条「不是闪光」的日志；有闪光：警告、等右边的宝可梦画出来才存图、图存进闪光目录、`send_everyone` 带那张图；只有 1 只不翻页；名字一直读不出、闪光时右边一直不画出来、翻页后名字一直不变各抛 `TimeoutError`。
- `test_back_to_result_list.py`：按 B 到列表的标题出来；一直不出来抛 `TimeoutError`。
- `test_save_result_picture.py`：闪光的存进 `shiny_dir`、文件名带 `shiny-`、按了一下 `CAPTURE`；不是的存进 `sw.log_folder("results")`（路径里有机器名）、不按键；`kind` 在文件名里；目录不存在会自己建；返回存下的路径；有「战果截图」的日志。
- `test_save_list_pictures.py`：没有闪光只存最后一只；闪光的每只都存、最后一只也存；每存一张之前等了左边的宝可梦画出来；光标一只一只往下移；只有 1 只时不移光标；左边一直不画出来抛 `TimeoutError`。
- `test_move_result_cursor.py`：目标在上面往上推、在下面往下推（方向和幅度）；已经在目标上不推；`count` 是 1 时不截图、不推；光标一直不动抛 `TimeoutError`。
- `test_decline_all.py`：按 B 到确认出来；光标在「是」上不按上；在「否」上按上到「是」；确认一直不出来、光标一直不到「是」各抛 `TimeoutError`。
- `test_send_report.py`：日志里有战报；通知的文字用三个反引号包着；附的是这一局开始以后存的图（两个目录都看、之前的不带、排好序）；目录不存在不报错。

**`tests/games/swsh/max_lair/clients/test_run_texts.py`** 加：

- `report`：赢、带走一只闪光；超回合输（还有命）；团灭、几只闪光、有倒下；没有路线和首发（都是 `?`）；一只都没抓到；要重启时「处理」后面有「，重启游戏保留路线」；极矿石没读到、球没读到、都没读到。期望的整份文字照旧 `test_select_pokemon.py` 781–950 行 `test_report_*` 的期望值写，去掉 ` / 阈值 10` 和 `（三关 …，首领 …）`。
- 报告里没有「阈值」两个字。
- `pad`：中文按 2 列算；已经够宽不补。

**`tests/games/swsh/max_lair/steps/test_select_pokemon.py`**：操作、`swsh_actions.press_until_black`、`common_actions.restart`、`verify.result_title_shown` 换成假的；`sw.planner`、`sw.texts.report`、`sw.notifier` 换成会记下调用的假对象。

- 一只都没抓到：不等列表、不调查闪光的操作；`record_result([])`；发了战报；不锁定时不重启、不按键；锁定时重启。
- 没有闪光、不锁定：`decline_all`，再按 A 到转场黑屏（`timeout` 是 `wait.timeout * 2`）。
- 没有闪光、锁定：重启，不调 `decline_all`、不按到黑屏。
- 一只闪光：`move_result_cursor(sw, 序号, num_caught)`、有「带走了第 N 只 …」的日志、按 A 到转场黑屏；不重启。
- 几只闪光：警告、`send_everyone`、抛 `SystemExit`；这时战报已经发了、已经存盘。
- 先后：`record_result` → `decide_lock`（那时 `view()` 里已经记了这一局）→ 写 `lock_path`、`path_results`、存盘 → `read_supplies` → `send_report` → 收尾的按键或重启。
- `decide_lock` 的参数：有闪光 `took_shiny` 是真；`minutes` 是从 `sw.started` 算的。
- 交给 `sw.texts.report` 的 `RunReport`：每个字段（`stages` 取的是路线中间三关、没有路线是空的；`starter` 没有是 `None`；`restart`、`lock_text` 来自 `decide_lock` 的结果；`ore`、`balls` 来自 `read_supplies`）。
- `check_summaries` 收到的名字是 `sw.caught` 按当前语言的名字；`save_list_pictures` 收到每只是不是闪光。
- 「不指定」：三种收尾（没抓到、不带走、带走）和重启之后都返回 `"done"`、有那条日志；指定了首领返回 `"join"`、没有那条日志。
- 列表一直不出来抛 `TimeoutError`；`press_until_black` 抛的 `TimeoutError` 往外抛。
- 步骤文件的源码里没有 `has_memory`、`color_ratio`、`read_text`、`has_text`、`sw.stick`，也没有 `from control_switch.actions import`。
- `tests/games/swsh/max_lair/test_package.py`：`STEPS` 是 `initialize`、`join`、`path`、`battle`、`catch`、`select_pokemon` 这 6 个。

旧测试里的这些情况，上面要一样覆盖到：整步 13 条（没抓到、不带走、光标移到「是」、锁定重启、带走、几只闪光、「不指定」的 5 条、指定时返回 `join`）、超时 11 条、收尾 2 条、移列表光标 2 条、战报 7 条、战报附截图 1 条。`test_report_for_overtime_loss_shows_stage_score_in_brackets` 改成核对没有那个括号。`test_report_without_memory_*`、`test_report_with_memory_does_not_log_missing_ore_sample_*` 3 条是任务 15、21 的（读极矿石、采样），不在这里。锁不锁怎么算是任务 05 `Planner.decide_lock` 的。

## 实现

不能改 `tests/`。

1. 按「约定」建 8 个操作和 `steps/select_pokemon.py`，`types.py` 加 `RunReport`，`RunTexts` 加 `report`、`pad`。
2. `STEPS` 加 `select_pokemon`。
3. 旧的 `lair` 一行不动。

## 测试

1. `make test` 全过。
2. `make typecheck` 0 报错。
3. `make lint` 没有新增。

## 要在真机上确认的

机器 living，真机命令由主会话跑。游戏停在科学家面前开始，`make start script=swsh/max-lair switch=living`。这个任务做完整个循环接上了：打完一局回到 `join` 接着打下一局，不会自己停，跑满 3 局后由主会话停掉。3 局里要有：一局不锁定（不带走、回到科学家面前），一局锁定（重启游戏）；输的一局遇到了也看。

- 对照日志：每只「第 N 只「…」不是闪光」和画面上的名字一样；战报每一行和画面、和这一局前面的日志一致（胜负、倒下、路线、逐关、处理、锁定、剩余）；战报的格式和旧脚本的（`runs/logs/swsh-lair/` 里找一份）逐行比，只差「阈值」那一处。
- 对照截图：`runs/logs/swsh-max-lair/results/living/` 里有最后一只在列表上的图，左边的宝可梦画出来了；不带走时按 A 之前光标在「是」上；重启之后回到游戏里、下一局 `join` 接得上。
- Discord 收到战报和附图。
- 闪光的三条路（带走一只、几只闪光停下、只抓到 1 只且是闪光）真机上等不来，只靠测试；真出了闪光时把那一局的日志和截图留下核对。
- 顺手采（任务 13 里「等图」的），放进对应测试函数的文件夹（`tests/games/swsh/verify/<判断名>/<测试函数名>/`，大冒险那一层的放 `tests/games/swsh/max_lair/verify/<判断名>/<测试函数名>/`）：
  - 不是闪光的能力页：一张普通的，一张名字只有两个字的；
  - 能力页刚换到下一只、右边的宝可梦还没画出来的一张（推摇杆之后连着截几张挑）；
  - 弹出的「选择 / 查看能力 / 取消」：画完光标在「选择」上、光标在「查看能力」上、还半透明的各一张；
  - 带走列表上光标刚移到下一只、左边还没画出来的一张；
  - 「不带宝可梦回去了，你确定吗？」：光标在「是」上、在「否」上各一张（「否」的那张要手动按一下下，脚本不会走到）。
