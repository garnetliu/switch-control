# 任务 18：步骤 battle

## 目标

新脚本 `swsh/max-lair` 加上第四步 `battle`：打一场极巨大冒险的对战。打到出现要不要抓的界面返回 `"catch"`；命数扣到 0 或者认到战败返回 `"select_pokemon"`。

旧的 `lair/steps/battle.py`（421 行）把按键、看画面、建场上状态、选招写在一起。新的拆开：

- 出招、选目标、极巨化、助威、移招式光标是 `games/swsh/actions/` 里一个文件一个操作（极巨团体战也是这套界面）；
- 看画面调任务 10 的 `verify`；
- `steps/battle.py` 只组合：读队伍和对手调 `sw.reader`，选招调 `War`，结果写进 session。

行为和旧脚本一样。旧脚本不动。

## 开始前的状态

任务 00～17 已完成。这个任务用得到的（路径都在 `src/control_switch/` 下）：

**通用的**：`control_switch.actions` 的 `capture(sw, what) -> ImageChecker`、`press_until(sw, action, condition, what, interval=0.3, timeout=60) -> ImageChecker`、`wait_until(sw, condition, what, interval=0.0, timeout=60) -> ImageChecker`。

**游戏这一层（`games/swsh/`）**：

- `session.SwshSession`：`sw.click(键, 0)`、`sw.stick("LEFT", x, y, sw.config.wait.stick_tick)`、`sw.controller.STICK_MAX`、`sw.config.wait.interval`。
- `actions`（任务 14）：
  - `move_cursor(sw, read: Callable[[ImageChecker], int], target: int, press: Callable[[], None], what: str, *, max_presses: int = 4) -> None`：先等 `read` 读到不是 -1，再一下一下按到等于 `target`，按了 `max_presses` 下还没到抛 `RuntimeError`；
  - `open_move_list(sw) -> ImageChecker`：在战斗菜单上按 A 到招式列表出来，返回那张截图，超时抛 `TimeoutError`。
- `clients`：`Field`（`Field.change(text)`：这句话是天气、场地变化的提示就返回变成了什么，不是返回 `None`）；`MessageLog(label)`，`read(lines: tuple[str, str]) -> None`。
- `verify`（任务 10，都只收截图）：
  - `fight_menu_shown(image) -> bool`：战斗菜单在，第一项是「战斗」；`cheer_menu_shown(image) -> bool`：第一项是「助威」；
  - `move_list_shown(image) -> bool`：招式列表在；`move_cursor(image) -> int`：招式光标在第几行，认不出 -1；
  - `dynamax_available(image) -> bool`、`dynamax_cursor_shown(image) -> bool`；
  - `target_cursors(image) -> list[int]`：选目标界面上哪些卡片带光标，0 是对手，1～4 是我方四张；`target_selectable(image, index) -> bool`；
  - `battle_text_lines(image) -> tuple[str, str]`：底部黑色面板的两行字；
  - `move_used(image) -> bool`（第一行有「使出了」）、`move_blocked(image) -> bool`（第二行有「无法使出」）、`pokemon_fainted(image) -> bool`（第一行有「倒下了」）。
  - `move_cursor`、`target_cursors` 只在自己的画面上准：选目标界面上我方卡片的名牌正好落在招式列表第一行的光标框里。招式列表在不在只能用 `move_list_shown` 看。

**大冒险这一层（`games/swsh/max_lair/`）**：

- `types`：`TeamStatus`（`team: list[tuple[str, float]]`、`own_pp: list[int]`）、`MapNode`（字典：`col`、`type`、`encounter`）、`Choice`。
- `session.MaxLairSession`，步骤里叫 `sw`：
  - 状态 `boss`、`team`、`num_caught`、`faints`、`expected_team`、`planned`；属性 `lives`（4 减去 `faints` 的和）、`in_boss_battle`；`current_node() -> MapNode | None`（路线上现在这一关的节点，没有路线图是 `None`）；`view()`、`save()`。
  - `sw.data.pokemon_object(name_id)`（有 `name_id`、`hp`、`pp`、`moves`、`max_moves`、`dynamax`，招式有 `name()`）、`sw.data.max_move_rate(name_id)`。
  - `sw.reader.read_team(previous) -> TeamStatus`、`sw.reader.read_opponent(boss: str | None, stage_type: str | None) -> str`（首领战传 `sw.boss`，不是首领战传 `None`）、`sw.reader.log_battle_data(names) -> None`。
  - `sw.samples.battle_team(status, num_caught, boss)`、`sw.samples.battle_opponent(name_id)`。
  - `sw.planner.replan_from_team(view) -> list[Choice] | None`：队伍和预期的不一样时按实际队伍重算后面的选择；推不出是 `None`。两条日志（「队伍和预期的不一样，按实际队伍从下一次抓到起重算后面的选择」「按实际队伍推不出后面的选择，不重算」）它自己写。
- `clients.War(own, teammates, opponent, max_move_rate)`：`own`、`opponent`、`faints`；`start_turn()`、`best_move(can_dynamax: bool, blocked: set[int]) -> tuple[int, float, bool]`（第几个招式、得分、要不要极巨化）、`dynamax()`、`faint()`、`use_move(index)`、`update(text)`。
- `verify.battle_ended(image) -> str | None`：第二行有「使用精灵球的好机会」是 `"catch"`，有「巢穴外」是 `"loss"`，都没有 `None`。
- `steps/path.py` 返回 `"battle"`；`STEPS` 现在有 `initialize`、`join`、`path`。

**旧代码**：`games/swsh/lair/steps/battle.py`。

**旧测试**：`tests/games/swsh/lair/steps/test_battle.py`、`test_battle_screen.py`。

## 约定

### 每个任务都要照做的

- `AGENTS.md`「代码要求」逐条照做，reviewer 逐条查。
- `verify/`（swsh 层和 `max_lair` 里的都一样）的文件只能引用 `ImageChecker`、`control_switch.types`、`control_switch.verify.text` 和同一层的判断；`max_lair/verify/` 可以引用 `swsh/verify/`，反过来不行。要图标库、名字表的由调用方传进来。
- `steps/` 里不出现坐标、颜色、`has_memory` 判断、算分。
- 只被一个函数用的常数写成那个函数的局部变量；`config.py` 里不放坐标、阈值、内存地址；运行时不往 config 里写。
- 行为和旧脚本一样：每个新函数照下面写明的旧代码哪个函数哪几行搬。
- 不改 `games/swsh/lair/`、`tests/games/swsh/lair/`，也不改 `games/swsh/` 下旧的 `field.py`、`pokemon.py`、`scoring.py`、`pk8.py` 和它们的测试；新代码不引用这些旧文件。

### 这个任务的

- 一个文件一个操作，文件名和函数名一样。这个任务的 5 个操作都放 `games/swsh/actions/`，第一个参数是 `sw: SwshSession`：招式列表、选目标界面、极巨化按钮、助威菜单在极巨团体战里一样（任务 10 的判断也因此放在 `swsh/verify/`）。它们照任务 14 给这一层定的规矩：只引用 `control_switch.actions`、`control_switch.verify`、`control_switch.games.swsh.session`、`control_switch.games.swsh.verify`、同一个文件夹里的别的操作；看画面写成 `verify.xxx(image)`（文件开头 `from control_switch.games.swsh import verify`）；调同一个文件夹里的操作写 `from .xxx import xxx`。`swsh/actions/__init__.py` 加这 5 个的导出，按字母顺序。
- `steps/battle.py` 只组合，不判断机器能不能读内存。调用的写法（测试靠它替换）：`from .. import verify`，`from control_switch.games.swsh import actions as swsh_actions, verify as swsh_verify`，用 `swsh_actions.xxx(sw)`、`swsh_verify.xxx(image)`、`verify.battle_ended(image)`。
- 日志的文字照旧代码，一个字不改。

### 新文件

| 文件 | 签名 |
|---|---|
| `swsh/actions/select_move.py` | `select_move(sw: SwshSession, index: int) -> None` |
| `swsh/actions/pick_target.py` | `pick_target(sw: SwshSession) -> None` |
| `swsh/actions/use_move.py` | `use_move(sw: SwshSession) -> bool` |
| `swsh/actions/dynamax.py` | `dynamax(sw: SwshSession) -> ImageChecker` |
| `swsh/actions/cheer.py` | `cheer(sw: SwshSession) -> None` |
| `max_lair/steps/battle.py` | `battle(sw: MaxLairSession) -> str` |

另外：`max_lair/__init__.py` 的 `STEPS` 加 `"battle": battle`；`max_lair/steps/__init__.py` 导出 `battle`。

### 旧代码每一段去哪

| 旧代码（`lair/steps/battle.py`） | 新的去处 |
|---|---|
| `battle` 18–48 | `steps/battle.py` 的 `battle` |
| `Messages` 51–70 | `MessageLog`（任务 14 已经写了），步骤建 `MessageLog("战斗文字")` |
| `_create_war` 73–85 | 步骤的私有函数 `_create_war` |
| `_note_opponent` 88–104 | 步骤的私有函数 `_note_opponent`，取节点用 `sw.current_node()` |
| `_read_team` 107–109、`_apply_team` 112–120、`_check_expected_team` 123–131 | 步骤的私有函数 `_read_team` |
| `_replan_from_actual_team` 134–141 | 步骤调 `sw.planner.replan_from_team(sw.view())`（任务 05） |
| `_choose_move` 144–182 | 步骤的私有函数 `_choose_move` |
| `_choose_move` 150–156（打开招式列表） | `swsh_actions.open_move_list`（任务 14） |
| `_log_turn` 185–188 | 步骤：`sw.reader.log_battle_data(...)` |
| `_move_blocked` 191–193 | `swsh_verify.move_blocked`（任务 10） |
| `_use_move` 196–240 | `swsh/actions/use_move` |
| `_target_cursors` 243–249、`_target_selectable` 258–265 | `swsh_verify.target_cursors`、`target_selectable`（任务 10） |
| `_target_cursor` 252–255 | `swsh/actions/pick_target.py` 里的私有函数，从 `verify.target_cursors` 得出 |
| `_target_blocked` 268–279、`_move_target_cursor` 282–294 | `swsh/actions/pick_target` |
| `_dynamax` 297–319 | `swsh/actions/dynamax` |
| `_dynamax_available` 322–331 | `swsh_verify.dynamax_available`（任务 10） |
| `_move_cursor_to` 334–346 | `swsh/actions/select_move` |
| `_storm` 349–362 | 步骤的私有函数 `_storm` |
| `_loss` 365–373、`_record_faints` 376–379 | 步骤的私有函数 |
| `_cheer` 382–389 | `swsh/actions/cheer` |
| `_marker_shown` 392–396 | `swsh_verify.menu_marker_shown`（任务 10），这个任务不直接用 |
| `_battle_state` 399–415 | 步骤的私有函数 `_battle_state`：把画面归成哪个状态是这一步流程的分法 |
| `_move_cursor` 418–421 | `swsh_verify.move_cursor`（任务 10） |

### 每个操作

**`select_move(sw, index)`**：照旧 334–346 行。`move_cursor(sw, verify.move_cursor, index, lambda: sw.stick("LEFT", 0, -sw.controller.STICK_MAX, sw.config.wait.stick_tick), "招式光标")`。光标会记住上回合的位置，到底会绕回第一行。要在招式列表上调。

**`pick_target(sw)`**：照旧 268–294 行。选目标界面上，光标所在的卡片不能选时把它移到第一张能选的卡片上。

- 私有函数「光标在哪张卡片上」：`cursors = verify.target_cursors(image)`，正好一个返回它，否则 -1。
- 私有函数「光标停在不能选的卡片上」（旧 `_target_blocked`）：连着看 3 张截图（`capture(sw, "选目标的光标能不能选")`，每张之间 `time.sleep(sw.config.wait.interval)`）：有一张光标是 -1 或者 `verify.target_selectable(image, 光标)` 是真，就返回假；3 张都不能选返回真。3 写成局部变量。
- 依次试 `("DDOWN", "DRIGHT", "DRIGHT", "DRIGHT")`：每按一个键之前先看「停在不能选的卡片上」，不是就写日志 `选目标的光标在能选的卡片上`、返回；是就 `capture(sw, "选目标的光标")` 读现在的位置，`press_until` 按这个键到光标不是原来的位置也不是 -1，`what` 是 `选目标的光标移动`。四个键按完不再看，直接返回（和旧代码一样）。

**`use_move(sw) -> bool`**：照旧 196–240 行。光标已经在要用的招式上。出了招返回 `True`，招式被封住返回 `False`。

1. `press_until` 按 `A` 到 `not verify.move_list_shown(screen)`，`what` 是 `招式列表消失`。
2. `wait_until` 等 `verify.move_blocked(screen) or verify.target_cursors(screen) or verify.move_used(screen)`（结果转成 `bool`），`what` 是 `无法使出、选目标的界面或者出招`。
3. `verify.move_blocked(image)`：返回 `False`。先看「无法使出」再看「使出了」，两句都带「使出」。
4. `len(verify.target_cursors(image)) > 1`：写日志 `选目标界面上有好几个光标，对象是固定的，不用移`；否则 `pick_target(sw)`。
5. `press_until` 按 `A` 到 `verify.move_used`，`what` 是 `出招`；返回 `True`。

旧 207–208 行的注释（为什么看「招式说明」不看光标）搬过来。

**`dynamax(sw) -> ImageChecker`**：照旧 297–319 行。

1. `sw.stick("LEFT", -sw.controller.STICK_MAX, 0, sw.config.wait.stick_tick)`，`wait_until` 等 `verify.dynamax_cursor_shown`，`what` 是 `光标移到极巨化按钮上`。
2. `press_until` 按 `A` 到 `not verify.dynamax_cursor_shown(screen)`，`what` 是 `光标离开极巨化按钮`。旧 305–306 行的注释搬过来。
3. `wait_until` 等 `verify.move_cursor(screen) >= 0`，`what` 是 `换成极巨招式`；写日志 `极巨化`；返回这张截图。

**`cheer(sw)`**：照旧 382–389 行。`press_until` 按 `A` 到 `not verify.cheer_menu_shown(screen)`，`what` 是 `助威菜单消失`。

### 步骤 `battle(sw)`

照旧 `battle`（18–48）：

1. `war = _create_war(sw)`；`messages = MessageLog("战斗文字")`。
2. 循环：`image = capture(sw, "战斗")`；`lines = swsh_verify.battle_text_lines(image)`；`messages.read(lines)`；`state = _battle_state(image)`：
   - `"fight"`：`_choose_move(sw, war)`；
   - `"cheer"`：`war.faint()`，`swsh_actions.cheer(sw)`；
   - `"field"`：`war.update(lines[0])`；
   - `"storm"`：`_storm(sw, war)` 返回真就记倒下次数、返回 `"select_pokemon"`；
   - `"catch"`：记倒下次数，返回 `"catch"`；
   - `"loss"`：写战败的日志、记倒下次数，返回 `"select_pokemon"`；
   - 别的（出招动画、战斗文字）：`time.sleep(sw.config.wait.interval)`。
3. 记倒下次数（旧 `_record_faints`）：`sw.faints.append(war.faints)`，`sw.save()`。

**`_battle_state(image) -> str`**（旧 399–415，先后不能变）：`swsh_verify.fight_menu_shown` → `"fight"`；`swsh_verify.cheer_menu_shown` → `"cheer"`；`verify.battle_ended(image)` 不是 `None` 就返回它（`"catch"` 或 `"loss"`）；`swsh_verify.pokemon_fainted` → `"storm"`；`Field.change(swsh_verify.battle_text_lines(image)[0]) is not None` → `"field"`；都不是 `"none"`。

**`_create_war(sw) -> War`**（旧 73–85）：

1. `own_pp = _read_team(sw)`。
2. `node = sw.current_node()`；`name = sw.reader.read_opponent(sw.boss if sw.in_boss_battle else None, node["type"] if node else None)`；`sw.samples.battle_opponent(name)`；`_note_opponent(sw, name)`。
3. 用 `dataclasses.replace` 从 `sw.data.pokemon_object(...)` 造：自己带 `hp`、`pp=own_pp`，队友带 `hp`，对手原样复制一份；`max_move_rate=sw.data.max_move_rate(对手.name_id)`。

**`_read_team(sw) -> list[int]`**（旧 107–131）：

1. `status = sw.reader.read_team(sw.team)`；`sw.samples.battle_team(status, sw.num_caught, sw.boss)`。
2. 和预期的比：`expected = sw.expected_team`，`sw.expected_team = None`；`actual` 是 `status.team` 的名字。`expected` 不是 `None` 并且和 `actual` 不一样：写警告 `队伍和按 seed 预期的不一样，预期 {expected}，实际 {actual}，以实际为准`，记下「不一样」。
3. `sw.team = status.team`。
4. 不一样时：`planned = sw.planner.replan_from_team(sw.view())`，不是 `None` 就 `sw.planned = planned`。要在第 3 步之后调（`view()` 里得是实际的队伍）。
5. `sw.save()`；写日志 `队伍: {sw.team}，自己的 PP: {status.own_pp}`；返回 `status.own_pp`。

**`_note_opponent(sw, name)`**（旧 88–104）：首领战：`sw.boss` 是空的才写 `sw.boss = name`，并写日志 `首领是 {name}`；首领战不管写没写都到此为止。不是首领战：`node = sw.current_node()`，不是 `None` 并且 `node["encounter"]` 是空的才写 `node["encounter"] = name`。已经记着的不改。

**`_choose_move(sw, war)`**（旧 144–182）：

1. `war.start_turn()`；`image = swsh_actions.open_move_list(sw)`。
2. `sw.reader.log_battle_data([war.opponent.name_id, *(name for name, _ in sw.team)])`，一回合一次。
3. `blocked: set[int] = set()`，循环：
   - `best, score, dynamax = war.best_move(swsh_verify.dynamax_available(image), blocked)`；
   - `dynamax` 是真：`image = swsh_actions.dynamax(sw)`，`war.dynamax()`；
   - `move = own.max_moves[best] if own.dynamax else own.moves[best]`，写日志 `用第 {best + 1} 个招式 {move.name()}，得分 {score:.2f}`；
   - `swsh_actions.select_move(sw, best)`；`swsh_actions.use_move(sw)` 是真就跳出循环；
   - 否则 `blocked.add(best)`；`len(blocked) == len(own.moves)` 抛 `RuntimeError("四个招式都用不了")`；写日志 `{move.name()} 被封住了用不了，换一个招式`；`image = wait_until(sw, lambda screen: not swsh_verify.move_blocked(screen) and swsh_verify.move_list_shown(screen), "回到招式列表")`。
4. `war.use_move(best)`。

**`_storm(sw, war) -> bool`**（旧 349–362）：`war.faints += 1`；`lives = sw.lives - war.faints`；写日志 `有一只倒下了，这一场倒下 {war.faints} 次，还剩 {lives} 条命`；`wait_until` 等 `not swsh_verify.pokemon_fainted(screen)`，`what` 是 `「倒下了」消失`；返回 `lives <= 0`。

**战败的日志**（旧 365–372）：`lives = sw.lives - war.faints`；还有命是 `超回合：回合用完还没打倒对手`，没有是 `团灭`；写 `战败（{原因}），这一场倒下 {war.faints} 次，还剩 {lives} 条命`。

### 和旧脚本有意不一样的

- 打开招式列表：旧的按 A 到读得出招式光标、每 0.5 秒按一次；新的用任务 14 的 `open_move_list`（按到 `move_list_shown`、间隔是 `wait.press_interval`）。光标读得出由 `select_move` 里的 `move_cursor` 等。
- 招式被封住以后「回到招式列表」：旧的看招式光标读不读得出，新的看 `move_list_shown`（任务 10 写明招式列表在不在只能看它）。
- 招式光标移不到时，报错的文字是 `move_cursor` 的，不再是旧 346 行那句；每推一下的间隔是 `wait.press_interval`。

## 写测试

一个测试文件测一个操作或一个步骤。测试不引用旧的 `lair`。

替换的规矩：替换打在被调用的那个地方（操作里是 `verify.xxx`，就替换 `control_switch.games.swsh.verify` 这个包上的 `xxx`；步骤里是 `swsh_actions.xxx`，就替换 `control_switch.games.swsh.actions` 这个包上的 `xxx`）；每个换上去的假函数都要断言它被调用过。

**`tests/games/swsh/actions/`**：用任务 14 在 `tests/games/swsh/actions/conftest.py` 写的假 session、假时钟、画面模型。`verify` 的函数换成读画面模型的假函数；操作调的同一个文件夹里的操作（`move_cursor`、`pick_target`）不换，跟着一起跑。

- `test_select_move.py`：往下推左摇杆到光标在目标行（方向和幅度）；已经在目标行不推；推了 4 下没到抛 `RuntimeError`；光标一直不动抛 `TimeoutError`。
- `test_pick_target.py`：光标在能选的卡片上不按键，有那条日志；在不能选的卡片上先按下、再往右，停在第一张能选的；卡片在淡入（前两张截图不能选、第三张能选）算能选；不在选目标界面（没有光标）不按键；光标一直不动抛 `TimeoutError`。
- `test_use_move.py`：按 A 到招式列表消失、出招，返回 `True`；出现「无法使出」返回 `False`，不再按 A；几张卡片同时带光标时不移、有那条日志、直接按 A；光标在不能选的卡片上先移再按 A；光标在能选的卡片上不移；「无法使出」和「使出了」同时满足时算被封住；招式列表一直不消失、消失后什么都不出现、一直不出招各抛 `TimeoutError`。
- `test_dynamax.py`：往左推一下、等光标到按钮上、按 A；A 被吞了（光标还在按钮上）会再按；光标离开按钮以后不再按 A；返回的是换成极巨招式之后的截图；有 `极巨化` 的日志；光标一直不到按钮、一直不离开、招式光标一直读不出各抛 `TimeoutError`。
- `test_cheer.py`：按 A 到助威菜单消失；一直不消失抛 `TimeoutError`。
- `test_package.py` 加：`__all__` 里有这 5 个名字。

**`tests/games/swsh/max_lair/steps/test_battle.py`**：`swsh_actions` 的操作、`swsh_verify`、`verify.battle_ended` 换成假的；`sw.reader`、`sw.samples`、`sw.planner` 换成会记下调用的假对象；`War` 用真的还是假的由用例定（核对选招流程的用假的，换 `max_lair.steps.battle` 模块里的 `War`）。

- 整步：选招、出招，出现要抓的界面返回 `"catch"`；战败返回 `"select_pokemon"` 并写超回合或团灭的日志（两条）；倒下以后还有命接着打；最后一条命没了返回 `"select_pokemon"`；自己倒下时 `war.faint()`、助威；天气场地的提示交给 `war.update`，不认得的画面只等一会儿；每种结束都往 `sw.faints` 加一项并存盘；「倒下了」一直不消失抛 `TimeoutError`。
- 状态的先后：战斗菜单和别的同时满足时是 `"fight"`；`battle_ended` 先于「倒下了」。
- 每张截图的两行字都交给了 `MessageLog`。
- 建场上状态：自己带读到的血量和 PP、队友带血量、对手是 `read_opponent` 返回的那只；`read_opponent` 的参数（首领战传 `sw.boss`，不是首领战传 `None`；这一关的属性，没有路线图是 `None`）。
- 记对手：不是首领战、这一关没记过才写进节点的 `encounter`；记过的不改；首领战 `sw.boss` 是空的才写并有日志；知道首领时不改。
- 读队伍：和预期一样时不警告、清掉预期、不调 `replan_from_team`；没有预期时一样；不一样时警告里有整个预期和实际的队伍、`sw.team` 是实际的、调了 `replan_from_team`（那时 `sw.view()` 里已经是实际的队伍）、返回的列表写进 `sw.planned`、返回 `None` 时 `sw.planned` 不动；存了盘；「队伍: …」的日志。
- 采样：`reader.read_team` → `samples.battle_team(status, num_caught, boss)` → `reader.read_opponent` → `samples.battle_opponent(name)`，先后和参数。
- 选招：`log_battle_data` 一回合调一次，名字是对手加四只；`best_move` 收到 `dynamax_available` 的结果和 `blocked`；要极巨化时调 `dynamax`、`war.dynamax()`，之后用极巨招式的名字写日志；`select_move` 收到 `best`；被封住换一个招式（第二次 `best_move` 的 `blocked` 里有第一个）、有那条日志、等回到招式列表；四个都被封住抛 `RuntimeError`；招式列表打不开（`open_move_list` 抛 `TimeoutError`）往外抛；「无法使出」一直不消失抛 `TimeoutError`；出了招 `war.use_move(best)`。
- 步骤文件的源码里没有 `has_memory`、`color_ratio`、`read_text`、`has_text`。
- `tests/games/swsh/max_lair/test_package.py`：`STEPS` 里有 `battle`。

旧测试里的这些情况，上面要一样覆盖到：`test_battle.py` 的整步（9 条）、建场上状态（2 条）、读队伍和预期的比（7 条）、每回合记战斗数据（1 条）、战败的两条日志、选招（5 条）、出招（9 条）、移招式光标（4 条）、极巨化（4 条）；`test_battle_screen.py` 的记对手（4 条）。旧 `test_messages_*` 3 条是任务 14 `MessageLog` 的；按实际队伍重算出什么是任务 05 `Planner.replan_from_team` 的，这里只测调没调、结果写没写。

## 实现

不能改 `tests/`。

1. 按「约定」建 5 个操作和 `steps/battle.py`。
2. `swsh/actions/__init__.py` 加导出；`STEPS` 加 `battle`。
3. 旧的 `lair` 一行不动。

## 测试

1. `make test` 全过。
2. `make typecheck` 0 报错。
3. `make lint` 没有新增。

## 要在真机上确认的

机器 living，真机命令由主会话跑。游戏停在科学家面前开始，`make start script=swsh/max-lair switch=living`。这个任务做完 `STEPS` 里没有 `catch`：第一场打赢，`battle` 返回 `"catch"`，脚本自己结束，游戏停在「捕捉 / 不捕捉」。输了返回 `"select_pokemon"`，也是自己结束。至少跑 3 次，要有一次极巨化。

- 对照日志：「队伍: …」和画面一样；每回合有「用第 … 个招式 …，得分 …」；「战斗文字: …」有内容；极巨化那回合有「极巨化」。
- 对照截图：出招前招式光标在日志写的那一行；选目标界面上按 A 之前光标在能选的卡片上。
- 顺手采（任务 10 里「等图」的），放进 `tests/games/swsh/verify/<判断名>/<测试函数名>/`，同一个文件夹里放 `期望.md` 写肉眼看到的结果：
  - 助威菜单（自己倒下以后）；
  - 招式光标在第 2、3、4 行各一张；
  - 光标在极巨化按钮上；
  - 选目标界面：光标在对手上、在我方某一张上、几张卡片同时带光标（有广域防守这类招式时）、有不能选的灰底卡片（有花瓣舞这类招式时）；
  - 黑色面板上只有一行字、有「使出了」、有「无法使出」、有「倒下了」的各一张；
  - 「使用精灵球的好机会」、「被风刮到巢穴外了」（放 `tests/games/swsh/max_lair/verify/battle_ended/` 下）。
- 任务 11 里「等图」的队友倒下的画面，遇到了也采。
- 有些画面（招式被封住、广域防守、战败）不一定遇得到，没遇到的在报告里写明还缺哪几张。
