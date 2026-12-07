# 任务 16：步骤 join

## 目标

新脚本 `swsh/max-lair` 加上第二步 `join`：从科学家面前开始，过对话、读极矿石和球、选首领、进大厅、读 seed 把整局算好、选首发、扫开场镜头选路线，返回 `"path"`。

旧的 `lair/steps/join.py` 把按键、读画面、读数据、算分混在一起。新的拆成三层：

- `actions/`：一个文件一个操作（按键加确认）；
- 画面判断只调任务 08～10 写好的 `verify`；
- `steps/join.py` 只组合：调操作、调 `sw.reader` 读数据、调 `sw.planner` 定怎么选、把结果写进 session、存盘、写日志。破解和没破解的机器走同一段代码。

行为和旧脚本一样。旧脚本不动。

## 开始前的状态

任务 00～15 已完成。这个任务用得到的（路径都在 `src/control_switch/` 下）：

**通用的（`control_switch.actions`）**：`capture(sw, what) -> ImageChecker`、`press_until(sw, action, condition, what, interval=0.3, timeout=60) -> ImageChecker`、`wait_until(sw, condition, what, interval=0.0, timeout=60) -> ImageChecker`。`control_switch.log.new_log(sw, "start")`。`control_switch.verify.text.levenshtein(a, b)`。

**游戏这一层（`games/swsh/`）**：

- `session.SwshSession`。
- `actions/press_until_black.py`：`press_until_black(sw, button: str, what: str, *, timeout: float | None = None) -> None`，一直按 `button` 到画面全黑。
- `actions/move_cursor.py`：`move_cursor(sw, read: Callable[[ImageChecker], int], target: int, press: Callable[[], None], what: str, *, max_presses: int = 4) -> None`，先等 `read` 读到不是 -1，再一下一下按到等于 `target`。
- `verify/white_dialog_line.py`：`white_dialog_line(image) -> str`，白色对话框第一行的字。

**大冒险这一层（`games/swsh/max_lair/`）**：

- `config.MaxLairConfig`：`boss`（`str | None`）、`base_ball`、`legendary_ball`、`log_dir`、`language`、`wait.timeout`。
- `types`：`Maps`（字典：`type`、`layout`、`rows`、`route`、`current_index`）、`ScreenMap`（`type`、`types`、`boss`）、`Legends`（`other_version`、`caught`、`ultra_beasts_unlocked`、`error`）、`Boss`（`name`、`id_num`）、`RunPlan`、`MapPlan`、`StarterPick`、`CandidateCheck`、`RoutePick`。
- `session.MaxLairSession`，步骤里叫 `sw`：
  - 状态：`boss`、`seed`、`rental_pool`、`candidates`、`maps`、`lock_pokemon_index`、`planned`、`route_score`、`team`、`lock_path`、`unspecified`、`balls_seen`、`dynite_ore`（属性）、`other_version`、`caught_legends`、`ultra_beasts_unlocked`。
  - 方法：`clear_run_readings()`、`start_run()`、`switch_boss(boss)`、`forget_map(boss, seed)`、`view() -> RunView`、`save()`。
  - `sw.data`（`GameData`）：`boss_pokemon() -> dict[str, Boss]`、`boss_by_species() -> dict[int, str]`、`pokemon_object(name_id)`（有 `name(language)`）、`lair_legends(other_version, caught, ultra_beasts_unlocked) -> list[str]`。
  - `sw.reader`（`Reader`，能读内存的机器是 `MemoryReader`，不能的是 `ScreenReader`，步骤不用管是哪个）：`start_run()`、`note_ore(image)`、`read_ore() -> int | None`、`read_balls(seen) -> dict[str, int]`、`read_legends() -> Legends | None`、`read_lair_notes() -> list[int] | None`、`read_seed() -> int | None`、`read_rentals() -> list[str]`。这台机器读不到的返回 `None`。
  - `sw.samples`（`Samples`，平时是什么都不做的 `NoSamples`）：`note_ore(image)`、`rentals(name_ids)`、`ore(count)`、`route_frame(image)`、`route_scan_done(maps, boss)`。
  - `sw.planner`（`Planner`）：`plan_run(view, seed, boss) -> RunPlan`、`plan_starter(view, shown) -> StarterPick | None`、`check_candidates(view, shown) -> CandidateCheck`、`select_route(view, seen) -> RoutePick | None`。
- `clients`：`MapTypeReader(data, maps)`、`RouteMapReader(data)`，都是一帧一帧 `update(image)`，扫完 `result() -> ScreenMap`；`MapTypeReader.update` 读到类型时返回类型，没读到返回 `None`，一次都没读到时 `result()` 抛 `RuntimeError("没读到路线图类型")`。
- `verify`：
  - `dialog_menu(image) -> list[tuple[str, Rect]]`：对话框右边菜单的选项（文字，位置），没对话或没菜单是空列表；
  - `lobby_menu(image) -> list[tuple[str, Rect]]`：大厅菜单画完才返回三项，否则空列表；
  - `starter_hint_shown(image) -> bool`、`starter_cursor(image) -> int`（-1 是认不出）；
  - `path_panel_lines(image) -> tuple[str, str]`：底部中间黑色面板的两行字。
- `steps/initialize.py`：`initialize(sw)` 返回 `"join"`；`__init__.py` 的 `STEPS` 现在只有 `initialize`。

**旧代码**：`games/swsh/lair/steps/join.py`（405 行），`games/swsh/lair/run_plan.py` 316–350 行（开场镜头里用哪个读图的对象、存路线图的图片），`games/swsh/lair/readers.py`（读完内存把数据交给 `sw.samples` 的那几处），`control_switch/actions/menu.py` 的 `move_menu_option`（43–89 行）。

**旧测试**：`tests/games/swsh/lair/steps/test_join.py`（1586 行）、`test_join_screen.py`、`test_select_route.py`。

## 约定

### 每个任务都要照做的

- `AGENTS.md`「代码要求」逐条照做，reviewer 逐条查。
- `verify/`（swsh 层和 `max_lair` 里的都一样）的文件只能引用 `ImageChecker`、`control_switch.types`、`control_switch.verify.text` 和同一层的判断；`max_lair/verify/` 可以引用 `swsh/verify/`，反过来不行。要图标库、名字表的由调用方传进来。
- `steps/` 里不出现坐标、颜色、`has_memory` 判断、算分。
- 只被一个函数用的常数写成那个函数的局部变量；`config.py` 里不放坐标、阈值、内存地址；运行时不往 config 里写。
- 行为和旧脚本一样：每个新函数照下面写明的旧代码哪个函数哪几行搬。
- 不改 `games/swsh/lair/`、`tests/games/swsh/lair/`，也不改 `games/swsh/` 下旧的 `field.py`、`pokemon.py`、`scoring.py`、`pk8.py` 和它们的测试；新代码不引用这些旧文件。

### 这个任务的

- 一个文件一个操作，文件名和函数名一样，第一个参数是 `sw`。游戏里别处也会出现的操作放 `games/swsh/actions/`（`sw` 的类型是 `SwshSession`），只在大冒险里出现的放 `games/swsh/max_lair/actions/`（`sw` 的类型是 `MaxLairSession`）。两个 `actions/__init__.py` 照 `games/sv/incubator/actions/__init__.py` 的写法导出，只加自己的几行。
- 操作里不写坐标、颜色：看画面一律调 `verify` 的函数。
- `steps/join.py` 只组合。里面直接的 `sw.click` 只有「光标到位以后按一下 A」这种单独的一下。
- 步骤里不判断机器能不能读内存。读数据在旧代码每个读的位置都调 `sw.reader.xxx`；怎么选都调 `sw.planner.xxx(sw.view(), ...)`。
- 调用的写法（测试靠它替换）：
  - 步骤里写 `from .. import actions, verify`，用 `actions.xxx(sw)`、`verify.xxx(image)`；游戏那一层写 `from control_switch.games.swsh import actions as swsh_actions, verify as swsh_verify`，用 `swsh_actions.xxx(sw)`、`swsh_verify.xxx(image)`。
  - 操作里看画面同样写 `verify.xxx(image)`、`swsh_verify.xxx(image)`，不写 `from ..verify import xxx`。
- 日志的文字照旧代码，一个字不改（下面标明改了的除外）。

### 新文件

| 文件 | 层和理由 | 签名 |
|---|---|---|
| `games/swsh/actions/move_menu_cursor.py` | swsh：游戏里的菜单都是按方向键下移光标、选中的那一项底色变黑 | `move_menu_cursor(sw: SwshSession, image: ImageChecker, options: Sequence[tuple[str, Rect]], target: int \| str, what: str) -> int` |
| `max_lair/actions/skip_scientist_dialog.py` | 大冒险：科学家的开场白 | `skip_scientist_dialog(sw, on_frame: Callable[[ImageChecker], None]) -> None` |
| `max_lair/actions/read_supplies.py` | 大冒险：极矿石只有大冒险用 | `read_supplies(sw) -> tuple[int \| None, dict[str, int]]` |
| `max_lair/actions/select_boss.py` | 大冒险：传说菜单 | `select_boss(sw, notes: list[int] \| None) -> str \| None` |
| `max_lair/actions/open_lobby.py` | 大冒险：大厅 | `open_lobby(sw) -> ImageChecker` |
| `max_lair/actions/start_solo.py` | 大冒险：大厅菜单 | `start_solo(sw, image: ImageChecker) -> None` |
| `max_lair/actions/choose_starter.py` | 大冒险：选租借宝可梦的界面 | `choose_starter(sw, index: int) -> None` |
| `max_lair/actions/read_route_map.py` | 大冒险：开场镜头 | `read_route_map(sw) -> tuple[ScreenMap, ImageChecker]` |
| `max_lair/actions/save_map_picture.py` | 大冒险：路线图 | `save_map_picture(sw, image: ImageChecker, map_type: str, layout: int \| None, index: int \| None = None) -> None` |
| `max_lair/clients/run_texts.py` | — | `RunTexts`，见下 |
| `max_lair/steps/join.py` | — | `join(sw: MaxLairSession) -> str` |

另外改三处：`max_lair/__init__.py` 的 `STEPS` 加 `"join": join`；`max_lair/steps/__init__.py` 导出 `join`；`max_lair/session.py` 的 `MaxLairSession.__init__` 加一行 `self.texts = RunTexts(self.data, self.config.language)`，`clients/__init__.py` 导出 `RunTexts`。

### 旧代码每一段去哪

| 旧代码（`lair/steps/join.py`） | 新的去处 |
|---|---|
| `join` 23–33 | `steps/join.py` 的 `join`，顺序不变 |
| `_prepare_run` 44–48（开新日志、清截图、清读数） | 步骤：`new_log(sw, "start")`、`sw.frames.clear()`、`sw.clear_run_readings()`、`sw.reader.start_run()` |
| `_prepare_run` 50–64（按 A 到开场白菜单，按 B 到对话框消失，每张截图记极矿石） | `actions.skip_scientist_dialog(sw, on_frame)`；`on_frame` 由步骤给，里面是 `sw.reader.note_ore(image)` 和 `sw.samples.note_ore(image)` |
| `_prepare_run` 66–80（读极矿石和球、写日志） | `actions.read_supplies(sw)` 读；步骤写日志、`sw.dynite_ore = ore`、`sw.save()` |
| `join` 26 `start_run` | 步骤：`sw.start_run()` |
| `_read_legends` 83–110 | 步骤里的私有函数：`sw.reader.read_legends()`，结果写进 `sw.other_version`、`sw.caught_legends`、`sw.ultra_beasts_unlocked` |
| `_select_boss` 381–405 里读 Lair note 的一句 | 步骤：`notes = sw.reader.read_lair_notes()` |
| `_select_boss` 其余、`_find_boss_on_menu` 356–378、`_select_target` 125–164 | `actions.select_boss(sw, notes)` |
| `_select_target` 165–179、`_lobby_menu_drawn` 194–203 | `actions.open_lobby(sw)`；菜单画没画完是 `verify.lobby_menu` |
| `_select_target` 181 `run_plan.plan_run` | 步骤：`sw.reader.read_seed()`、`sw.planner.plan_run(...)`，照下面「步骤里怎么写结果」 |
| `_select_target` 182–190 | `actions.start_solo(sw, image)` |
| `join` 29–30 | 步骤：`sw.unspecified = boss is None`、`sw.save()` |
| `_select_starter` 215–219 | 步骤：`wait_until(sw, verify.starter_hint_shown, "选宝可梦的界面")` |
| `_select_starter` 221–225 | 步骤：`sw.reader.read_rentals()`、`sw.samples.rentals(shown)`、`sw.planner.plan_starter`、`sw.planner.check_candidates` |
| `_select_starter` 226–227、`_move_starter_cursor` 332–353 | `actions.choose_starter(sw, sw.lock_pokemon_index)` |
| `_select_path` 231–241 | 步骤 |
| `_scan_opening_shot` 244–264，`run_plan.py` 323–343（用哪个读图的对象） | `actions.read_route_map(sw)` |
| `run_plan.py` 346–350（存路线图的图片） | `actions.save_map_picture`，步骤调 |
| `run_plan.py` 351–364、367–394 | `sw.planner.select_route`（任务 05 已经做了），步骤写结果 |
| `_log_map` 267–275、`_path_diagram` 278–314、`_name` 317–324、`_display_width` 327–329 | `RunTexts` 的方法；写日志的两句留在步骤 |

### 每个操作

**`move_menu_cursor(sw, image, options, target, what)`**：照 `control_switch/actions/menu.py` 的 `move_menu_option` 51–89 行，区别是选项由调用方给（`verify.dialog_menu(image)` 这类判断的返回值），不自己找菜单；移一格固定按 `DDOWN`。

- `options` 是空的抛 `RuntimeError(f"{what}里找不到菜单")`。
- `target` 是文字：找编辑距离不超过 `len(target) / 3` 的第一项，找不到抛 `RuntimeError(f"{what}里找不到「{target}」，读到的选项: {texts}")`；`target` 是数字就是第几项。
- 光标在哪一项用 `image.selected(每项的位置)`。没到目标就 `press_until` 按一下 `DDOWN`，等光标到了别的项（不是原来那项也不是 -1），`interval=1.0`（选中的底色是慢慢换过去的，隔得短会多移一格）。最多移「选项个数」次，还没到抛 `RuntimeError(f"{what}的光标移了 {n} 次，还是没到第 {index + 1} 项")`。
- 到了：`target` 是文字时写日志 `{what}选中了「{那一项的文字}」`。返回下标。

**`skip_scientist_dialog(sw, on_frame)`**：照旧 50–64 行。

1. `press_until` 一直按 `A`，直到 `verify.dialog_menu(image)` 不是空的并且最后一项的文字是 `还是先算了`，`what` 是 `开场白的菜单`。
2. `press_until` 一直按 `B`，直到 `swsh_verify.white_dialog_line(image)` 是空的，`what` 是 `对话框消失`。
3. 两步里每看一张截图，先调一次 `on_frame(image)`，再判断。

**`read_supplies(sw)`**：旧代码读极矿石和球的两处（`join.py` 66、73 行，`select_pokemon.py` 236、238 行）收成这一个。`ore = sw.reader.read_ore()`；`ore` 不是 `None` 就 `sw.samples.ore(ore)`；`balls = sw.reader.read_balls(sw.balls_seen)`；返回 `(ore, balls)`。不写日志、不改 session。

**`select_boss(sw, notes)`**：照旧 `_select_boss`（381–405）、`_find_boss_on_menu`（356–378）和 `_select_target` 125–164 行。返回这一局刷的首领的 name_id，选的是「不指定」或者没有传说菜单返回 `None`。

- 先定要选哪一项（写成这个文件里的一个私有函数，只算不按键），`target = sw.config.boss`：
  - `notes` 是 `None`（读不到 Lair note）：首领是 `target`，在菜单里按文字找：`target` 是 `None` 找 `不指定`，否则找 `sw.data.boss_pokemon()[target].name`。
  - `notes` 是 `None`、`target` 不是 `None`，而菜单出来以后菜单的文字里没有 `target` 的名字（这台机器的 Lair note 里没记它）：改成选第 0 项，首领是第一项的字对上的那只（和按文字找一样的标准：编辑距离不超过名字长度的三分之一）；第一项对不上任何一只首领抛 `RuntimeError(f"传说菜单第一项「{第一项}」认不出是哪只首领，读到的选项: {texts}")`，菜单一项都没读到抛 `RuntimeError("传说菜单里一项都没读到")`。这一条要等菜单出来才能定，所以在按出菜单之后做（旧 `_find_boss_on_menu`）。
  - `notes` 不是 `None`：写 debug 日志 `Lair notes: {notes}`；菜单是 `notes` 里是首领的那几只（`sw.data.boss_by_species()`），顺序和 `notes` 一样。菜单是空的：没有传说菜单。`target` 是 `None`：选第 `len(菜单)` 项（「不指定」），首领是 `None`。`target` 在菜单里：选它的下标。不在：选第 0 项，首领是菜单第一只。
- 没有传说菜单：不按键。`sw.config.boss` 不是 `None` 时写旧 130–133 行的警告，否则写旧 135 行的日志。返回 `None`。
- 有：`press_until` 一直按 `A`，直到 `verify.dialog_menu(image)` 最后一项是 `不指定`，`what` 是 `传说菜单`，`interval=0.5`。首领和 `sw.config.boss` 不一样时写旧 151–153 行的警告。`chosen = swsh_actions.move_menu_cursor(sw, image, verify.dialog_menu(image), 第几项或文字, "选择传说Boss")`，写日志 `选择传说Boss选中了第 {chosen + 1} 项「{wanted}」`（`wanted` 是 `不指定` 或首领的名字）。不按 A 确认：后面 `open_lobby` 一直按 A 会确认。

**`open_lobby(sw)`**：照旧 165–179 行。`swsh_actions.press_until_black(sw, "A", "保存时画面变黑")`；再 `wait_until` 等 `verify.lobby_menu(image)` 不是空的，`what` 是 `极巨大冒险的大厅`；返回这张截图。

**`start_solo(sw, image)`**：照旧 182–190 行。`swsh_actions.move_menu_cursor(sw, image, verify.lobby_menu(image), "发起单人挑战！", "大厅菜单")`，再 `sw.click("A", 0)`。

**`choose_starter(sw, index)`**：照旧 226–227、332–353 行。`swsh_actions.move_cursor(sw, verify.starter_cursor, index, lambda: sw.click("DDOWN", 0), "选宝可梦的光标", max_presses=3)`，再 `sw.click("A", 0)`。

**`read_route_map(sw)`**：照旧 `_scan_opening_shot`（244–264）和 `run_plan.py` 323–343 行。返回（读到的路线图，路线图出现时的那一帧）。

1. `sw.seed` 不是 `None`：`reader = MapTypeReader(sw.data, sw.maps)`，读到类型以后的帧不再交给它（旧 337–339 行）。`sw.seed` 是 `None`：`reader = RouteMapReader(sw.data)`，每一帧都交给它。
2. `wait_until` 等画面不是全黑（`not image.is_black()`），`what` 是 `开场黑屏结束`。
3. 一帧一帧 `capture(sw, "读地图类型")`：
   - `verify.path_panel_lines(image)` 第一行里有 `要走哪条路`（用 `control_switch.verify.text.contains`）：调 `sw.samples.route_scan_done(sw.maps, sw.boss)`，写日志 `开场镜头处理了 {帧数} 帧，用了 {秒:.1f} 秒`，返回 `(reader.result(), image)`。
   - 否则：`sw.samples.route_frame(image)`，再交给 `reader`，帧数加 1。
   - 从第 2 步结束起超过 `sw.config.wait.timeout` 秒，抛 `TimeoutError(f"等了 {timeout} 秒，路线图一直没有出现")`。
4. `reader.result()` 抛的 `RuntimeError`（没读到路线图类型）不吞。

**`save_map_picture(sw, image, map_type, layout, index=None)`**：旧代码存路线图图片的两处（`run_plan.py` 346–350 行、`path.py` 的 `_save_map` 83–87 行）收成这一个。文件是 `sw.log_folder("maps") / f"{map_type}-{layout}.jpg"`（`MaxLairSession.log_folder(name)` 是 `log_dir / name / 机器名`，任务 01 定的），`index` 不是 `None` 时是 `f"{map_type}-{layout}-{index}.jpg"`。文件已经在就不存；不在就建目录、`image.save(...)`。

### `clients/run_texts.py`：`RunTexts`

把这一局的数据写成给人看的文字。只拼文字，不写日志、不读画面。

```python
class RunTexts:
    def __init__(self, data: GameData, language: str) -> None: ...
    def name(self, name_id: str) -> str: ...
    def rentals_line(self, rental_pool: Sequence[str]) -> str: ...
    def path_diagram(self, maps: Maps, boss: str) -> list[str]: ...
    @staticmethod
    def display_width(text: str) -> int: ...
```

- `name`：照旧 `_name`（317–324）。
- `rentals_line`：照旧 271–274 行，返回 `租借的六只: 选宝可梦界面 …；后面补上的 …`。
- `path_diagram`：照旧 `_path_diagram`（278–314），`boss` 是首领的 name_id，首领的名字是 `data.boss_pokemon()[boss].name`。
- `display_width`：照旧 327–329 行。旧 `select_pokemon.py` 255–257 行有一份一样的，任务 20 用这一个。
- 不引用 `session`、`actions`、`steps`。

### 步骤里怎么写结果

`steps/join.py` 的 `join(sw)`，顺序照旧 `join`：

1. 准备：`new_log`、清截图、`sw.clear_run_readings()`、`sw.reader.start_run()`、`actions.skip_scientist_dialog`、`actions.read_supplies`。
   - 极矿石是 `None`：日志 `极矿石：没读到（只有锁定地图、重启游戏后交罚款的那段对话才显示）`；否则 `sw.dynite_ore = ore`、`sw.save()`、日志 `极矿石还有 {ore} 个`。
   - 球：是空的写 `球：没读到`；`sw.config.base_ball`、`sw.config.legendary_ball`（一样的只写一次）在结果里写 `抓宝可梦用的{ball}还有 {n} 个`，不在写警告 `不知道{ball}的道具编号，没读数量`。
2. `sw.start_run()`。
3. 读神兽：`legends = sw.reader.read_legends()`。
   - `None`：日志 `读不了内存，不读存档里的神兽（只有按 seed 算租借和首领要用）`，三项状态不动。
   - 否则 `sw.other_version = legends.other_version`。`legends.caught` 或 `legends.ultra_beasts_unlocked` 是 `None`：警告 `没读出抓过哪些神兽，用配置里写的 {sw.caught_legends}：{legends.error}`，另外两项不动。
   - 都读到了：和 `sw.caught_legends`、`sw.ultra_beasts_unlocked` 现在的值不一样时各写旧 101–107 行的日志，再写进 `sw.caught_legends`、`sw.ultra_beasts_unlocked`；最后写旧 110 行的 debug 日志，还能遇到几只是 `len(sw.data.lair_legends(sw.other_version, sw.caught_legends, sw.ultra_beasts_unlocked))`。
   - `sw.reader.read_legends()` 抛的 `RuntimeError`（不是剑也不是盾）不吞。
   - 不往 `sw.config` 里写。
4. 选首领：`boss = actions.select_boss(sw, sw.reader.read_lair_notes())`；`image = actions.open_lobby(sw)`。
5. 开局规划：`plan = sw.planner.plan_run(sw.view(), sw.reader.read_seed(), boss)`。
   - `plan.seed` 是 `None`：`sw.switch_boss(plan.boss)`、`sw.seed = None`，不存盘。
   - `plan.kept`：什么都不做。
   - 否则：`sw.forget_map(plan.boss, plan.seed)`，把 `plan.map` 的六项写进 `sw.rental_pool`、`sw.candidates`、`sw.maps`、`sw.lock_pokemon_index`（`map.starter`）、`sw.planned`、`sw.route_score`，`sw.save()`。
6. `actions.start_solo(sw, image)`；`sw.unspecified = boss is None`；`sw.save()`。
7. 选首发：等 `verify.starter_hint_shown`；`shown = sw.reader.read_rentals()`；`sw.samples.rentals(shown)`。
   - `pick = sw.planner.plan_starter(sw.view(), shown)`，不是 `None`：`sw.candidates = pick.candidates`、`sw.lock_pokemon_index = pick.index`、`sw.team = pick.team`、`sw.planned = []`、`sw.rental_pool = []`，不存盘。
   - 重新取 `sw.view()`，`check = sw.planner.check_candidates(view, shown)`。`check.map` 不是 `None`：六项写进 session（同第 5 步），`sw.lock_path = False`，`sw.save()`。
   - `check.kept` 是假：把租借和路线图写进日志（见第 9 步）。
   - `actions.choose_starter(sw, sw.lock_pokemon_index)`。
8. 选路线：
   - `check.kept` 是真并且 `sw.maps["route"]` 不是空的：日志 `沿用上一局的路线规划`，把租借和路线图写进日志，不扫开场镜头。
   - 否则：`seen, image = actions.read_route_map(sw)`；`sw.seed` 不是 `None` 时 `actions.save_map_picture(sw, image, seen.type, sw.maps.get("layout"))`；`pick = sw.planner.select_route(sw.view(), seen)`。`pick` 是 `None`（沿用）什么都不做；否则 `sw.maps = pick.maps`、`sw.route_score = pick.route_score`，`pick.planned` 不是 `None` 时 `sw.planned = pick.planned`，`sw.save()`，把租借和路线图写进日志。
9. 把租借和路线图写进日志（步骤里的一个私有函数）：`sw.rental_pool` 是空的不写；否则 `logging.info(sw.texts.rentals_line(sw.rental_pool))`，再 `logging.info("路线图（* 是选的路线）:\n" + "\n".join(sw.texts.path_diagram(sw.maps, sw.boss)))`。
10. 返回 `"path"`。

和旧代码不一样的地方（都是因为结构变了，行为不变）：

- 开场镜头里用哪个读图的对象，旧代码看 `sw.has_memory and seed is not None`，现在只看 `sw.seed is not None`：读不了内存的机器 `read_seed()` 返回 `None`，第 5 步已经把 `sw.seed` 写成 `None`。
- 把读到的数据交给 `sw.samples`，旧代码在 `readers.py` 里、只有能读内存时才做，现在由步骤和操作在读完后都调。采样只在能读内存的机器上开，是任务 21 管的，这里不判断。
- 选宝可梦的光标移不到时，报错的文字是 `move_cursor` 的，不再是旧 351–353 行那句。

## 写测试

一个测试文件测一个操作、一个 class 或一个步骤。测试不引用旧的 `lair`。

假时钟、会记按键的假设备照 `tests/games/sv/conftest.py` 的 `stage` 夹具写：`tests/games/swsh/` 下已经有同样用途的夹具就用它，没有就加在 `tests/games/swsh/max_lair/conftest.py`。造 `MaxLairSession` 用任务 01 的夹具。`sw.reader`、`sw.planner`、`sw.samples` 换成会记下调用的假对象。

替换的规矩（防的是旧测试出过的问题：函数挪走以后替换不报错、真函数照跑）：

- 替换打在被调用的那个地方：操作里看画面是 `verify.xxx`，就替换 `max_lair.verify`（或 `swsh.verify`）这个包上的 `xxx`；步骤里调操作是 `actions.xxx`，就替换 `max_lair.actions`（或 `swsh.actions`）这个包上的 `xxx`。
- 每个换上去的假函数，测试里都要断言它被调用过。

**`tests/games/swsh/actions/test_move_menu_cursor.py`**：光标已经在目标上不按键；按序号往下移一格、两格；按文字找到（差一个字也找到）并写日志；选项是空的、文字找不到抛 `RuntimeError`；光标一直不动抛 `TimeoutError`；移了「选项个数」次还没到抛 `RuntimeError`；每次只按 `DDOWN`，两次之间隔 1 秒。

**`tests/games/swsh/max_lair/actions/`**：

- `test_skip_scientist_dialog.py`：先按 A 到菜单最后一项是「还是先算了」，再按 B 到对话框的字没了；菜单最后一项是别的字时接着按 A；每张截图都先交给 `on_frame`；菜单一直不出来、对话框一直不消失各抛 `TimeoutError`。
- `test_read_supplies.py`：返回 reader 给的两样；极矿石不是 `None` 时交给 `sw.samples.ore`，是 `None` 时不交；`read_balls` 收到的是 `sw.balls_seen`。
- `test_select_boss.py`：
  - 有 Lair note：目标在菜单里选它的下标；不在选第一项并写警告；目标是 `None` 选最后一项「不指定」、返回 `None`；Lair note 里一只首领都没有时不按键、返回 `None`，配置了首领写警告、没配置写日志；编号 718（基格尔德）算菜单里的一项。
  - 没有 Lair note：按文字在菜单里找配置的首领的名字；配置是 `None` 找「不指定」；配置的首领不在菜单的文字里时选第一项、不移光标、返回第一项那只首领、写警告；第一项认不出是哪只首领时抛 `RuntimeError`。
  - 传说菜单一直不出来抛 `TimeoutError`；选完没有按 A。
- `test_open_lobby.py`：按 A 到黑屏，再等大厅菜单画完，返回那张截图；一直不黑、大厅一直不出来各抛 `TimeoutError`；菜单没画完（`lobby_menu` 是空的）时接着等、不按键。
- `test_start_solo.py`：光标移到「发起单人挑战！」再按一下 A。
- `test_choose_starter.py`：光标已经在那只上只按 A；往下移到第 2、3 只再按 A；光标一直认不出、一直不动各抛 `TimeoutError`。
- `test_read_route_map.py`：
  - `sw.seed` 有值：用的是 `MapTypeReader`，读到类型后的帧不再交给它；一次都没读到抛 `RuntimeError`。
  - `sw.seed` 是 `None`：用的是 `RouteMapReader`，每一帧都交给它。
  - 「要走哪条路」出现的那一帧不交给读图的对象，返回的就是这一帧；日志有处理了几帧、用了几秒。
  - 每一帧交给 `sw.samples.route_frame`，结束时调一次 `sw.samples.route_scan_done(sw.maps, sw.boss)`。
  - 一直黑屏、路线图一直不出现各抛 `TimeoutError`。
- `test_save_map_picture.py`：没有 `index` 和有 `index` 的文件名；文件已经在不覆盖；目录不在会建。

**`tests/games/swsh/max_lair/clients/test_run_texts.py`**：`name` 给地区形态加括号（伽勒尔、阿罗拉、白昼、黑夜）；`rentals_line` 的文字；`path_diagram` 是 4 行、选的路线上的节点前有 `*`、三种地图类型的连线各不一样（期望值照 `tests/games/swsh/lair/steps/test_join.py` 1540–1582 行的用例，用旧代码跑出来）；`display_width` 中文和全角算 2 列。`test_session.py` 加一条：`MaxLairSession` 有 `texts`，是 `RunTexts`。

**`tests/games/swsh/max_lair/steps/test_join.py`**：操作都换成假的（记下调用顺序和参数，返回定好的值）。

- 顺序：开新日志、清截图、清读数、`reader.start_run`、过对话、读极矿石和球、`start_run`、读神兽、选首领、进大厅、读 seed、`plan_run`、选单人、读三只、`plan_starter`、`check_candidates`、选首发、读路线图、`select_route`；返回 `"path"`。`plan_run` 在 `open_lobby` 之后、`start_solo` 之前。
- 过对话时给的 `on_frame` 会把截图交给 `sw.reader.note_ore` 和 `sw.samples.note_ore`。
- 极矿石：读到了写进 `sw.dynite_ore` 并存盘、有日志；`None` 时不改 `sw.dynite_ore`、日志是「没读到」。球：空的、有、配置的球不在结果里三种日志。
- 读神兽：`None`；只读到另一版本的神兽；都读到并且和现在的不一样（两条日志）；都读到并且一样（没有那两条日志）；`RuntimeError` 不吞；`sw.config` 的 `lair_caught`、`lair_ultra_beasts_unlocked` 前后没变。
- `plan_run` 的三种结果各写了什么：没有 seed（`switch_boss`、`sw.seed is None`、没存盘）；沿用（什么都没改）；新算的（`forget_map` 被调、六项写进去、存了盘）。
- `sw.unspecified`：选的是不指定（`select_boss` 返回 `None`）是真，否则是假，存了盘。
- 选首发：`plan_starter` 不是 `None` 时写了五项、`check_candidates` 收到的是写完以后的 `view`；`check.map` 不是 `None` 时写六项、`lock_path` 是假、存盘；`sw.samples.rentals` 收到读到的三只；`choose_starter` 收到 `sw.lock_pokemon_index`。
- 选路线：沿用并且有路线时不调 `read_route_map`、有「沿用上一局的路线规划」；有 seed 时存路线图图片（`save_map_picture` 的参数）、没有 seed 时不存；`select_route` 返回 `None` 时什么都不改；返回 `RoutePick` 时写 `maps`、`route_score`，`planned` 是 `None` 时不动 `sw.planned`，存盘。
- 把租借和路线图写进日志：有租借池时两条日志，没有时不写。
- 步骤文件的源码里没有 `has_memory`、`sw.config.` 后面跟着等号的赋值、`color_ratio`、`read_text`。
- `tests/games/swsh/max_lair/test_package.py`：`STEPS` 里有 `join`。

旧测试里的这些情况，上面要一样覆盖到：`test_join.py` 的过对话（278–579）、选首领和大厅（599–891、1013–1049）、读神兽（916–992）、选首发（1061–1344）、选路线（1362–1492）、路线图文字（1540–1586）；`test_join_screen.py` 的三条（没破解时读整张路线图、按文字找首领、不读存档里的神兽）。`matching_lair` 的三条（1505–1528）和按 seed、按画面怎么选的用例是任务 05 的，不在这里。

## 实现

不能改 `tests/`。

1. 按「约定」建操作、`RunTexts`、`steps/join.py`。
2. `STEPS` 加 `join`，`session.py` 加 `self.texts`。
3. 旧的 `lair` 一行不动。

## 测试

1. `make test` 全过。
2. `make typecheck` 0 报错。
3. `make lint` 没有新增。

## 要在真机上确认的

机器 living，真机命令由主会话跑。游戏停在科学家面前开始，`make start script=swsh/max-lair switch=living`。这个任务做完 `STEPS` 里没有 `path`，`join` 返回后脚本自己结束，游戏停在第一个岔路口。

- 对照日志：极矿石和球的数量、选的首领、seed、租借的六只、路线图、首发、「开场镜头处理了 … 帧」。同一个存档用旧脚本 `swsh/lair` 跑到同一个地方（先重启游戏），首发、路线、路线图要一样。
- 对照截图：选宝可梦界面上光标停在算出来的那只上；岔路口的画面出来了。
- 换成 `switch=living-no-memory` 再跑一次：没有 seed，首发和路线按画面选，日志有三只的分和路线分。
- 顺手采下面这些画面（任务 08 里还缺图的），1280x720，放进 `tests/games/swsh/max_lair/verify/` 下对应测试函数的文件夹：开场白的菜单、传说菜单、大厅菜单画完的一张和还在滑进来的一张、选宝可梦界面光标在第 2 张和第 3 张卡片上各一张。
