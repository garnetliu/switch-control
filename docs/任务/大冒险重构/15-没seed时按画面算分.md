# 任务 15：没有 seed 时按画面上看到的算分，没破解的机器打一整局

## 目标

读不了内存、没有 seed 时，每一步按画面上能看到的实际情况算分来选：首发、路线、抓到后换不换、研究员那里换不换。
选「不指定」时首领不知道是谁，算分时当成水君（suicune）。
`lair/__init__.py` 的 `REQUIRES` 去掉 `memory`，在没破解的机器上打完一整局。

能读内存时的做法不变（开局按 seed 算好整局，见任务 11）。

## 开始前的状态

- 任务 12～14 已完成：租借的三只、队伍和血量和 PP、对手、极矿石、球，没破解时都能看画面拿到。
- 现在每一步都靠 seed：
  - `run_plan.plan_run`：不能读内存时只记一行「读不了内存，开局不算整局」，`game.maps`、`game.planned` 都是空的。
  - `steps/join.py` 的 `_select_starter`：任务 12 临时改成不能读内存时选第一只。`_check_map_type` 用 `MapTypeReader` 读地图类型，`MapTypeReader` 靠 seed 算出的每层属性判断标签属于第几层。
  - `steps/path.py` 的 `_handle_fork`：照 `game.maps["route"]` 移光标。`_handle_scientist`：按 seed 推研究员给哪只（`run_plan.walker_by_seed`）。
  - `steps/catch.py` 的 `catch`：在「捕捉 / 不捕捉」界面先 `_update_hps`（`readers.read_hps_after_battle`，读内存）、再 `_decide` 定换不换，然后才抓、才到换不换界面（`_swap_pokemon`）。`_decide` 按 seed 推（`run_plan.walker_now`）；抓到的是哪只取自 `game.maps` 里记的这一关（`_swap_pokemon` 也是）。
- 打分：`upstream.py` 的 `Scorer`（`starter_score`、`route_score`、`team_score`、`average_matchup`）只要首领和名字，不要 seed；`decide_catch`、`decide_scientist`、`best_path` 要 `Walker`（按 seed 推的后面整局）。
- 没破解的机器：lite（采集卡取图、单片机按键，`memory = "none"`）。

## 上游怎么做

只作参考：我们已有的、更快更准的做法（比如读地图类型的 `MapTypeReader`）照我们的来，上游的做法只在我们没有现成做法时借鉴。

PokemonAutomation（`SerialPrograms/Source/VideoGames/PokemonSwSh/MaxLair/`，坐标是 0～1 的比例：x、y、宽、高）：

- 选首发（`AI/PokemonSwSh_MaxLair_AI_SelectStarter.cpp`）：三只按对首领的打分选；读不出的跳过，三只都读不出选第一只。
- 路线（`Inference/PokemonSwSh_MaxLair_Detect_PathMap.cpp` 的 `read_path`，`AI/PokemonSwSh_MaxLair_AI_PathMatchup.cpp`）：
  - 第一次选路时滚动地图逐层读属性图标：第 1 层 2 个，右摇杆往上推 560 毫秒读第 2 层 4 个，再推 640 毫秒读第 3 层 4 个，再推 1000 毫秒读首领的属性。框 `(0.150, 0.020, 0.800, 0.780)`。按第 2 层四个图标的高低判断地图形状。
  - 只认属性，不认是哪只。按每条路线上的属性对首领的克制算分（`path_tree.json` 的 `type_vs_boss`），首领未知时对所有有这个属性的首领取平均。
  - 之后每个岔路口只看白色箭头在左边还是右边，决定按几下右键。
  - 读失败选最左边那条。
- 抓到后换不换（`Inference/PokemonSwSh_MaxLair_Detect_PokemonSwapMenu.cpp`，`AI/PokemonSwSh_MaxLair_AI_SwapCatch.cpp`）：换不换界面第二个选项是刚抓到的（名字 `(0.485, 0.593, 0.180, 0.045)`、图标 `(0.481, 0.493, 0.071, 0.103)`），同时读四只的血量和自己的 PP。给五种队伍打分（谁都不换、四个人里某一个换成刚抓到的），最高的是自己换才换。读不出刚抓到的是谁时，自己血最少就换。
- 研究员（`AI/PokemonSwSh_MaxLair_AI_SwapProfessor.cpp`）：画面上不显示给的是哪只。在还没见过的租借宝可梦里取对首领打分排在中间的那只当作研究员会给的，按它算换不换。
- 队伍变了没有：换完回到路线画面，用左边四个图标重认队伍。

## 约定

### 首领

- 指定了首领：就是配置里的那只。
- 选「不指定」：算分时当成水君；第 4 场读到对手（任务 13）后，把读到的首领记进 `game`，战报照常写。

### 首发（`_select_starter`）

- 去掉任务 12 的临时做法。不能读内存时：用 `readers.read_rentals` 读到的三只，按 `Scorer.starter_score` 选最高的；读不出的那格跳过，三只都读不出选第一只。日志写三只的分数。
- 能读内存时照旧。

### 路线

- 新增看画面读整张路线图：不照上游推右摇杆滚动地图，在 `MapTypeReader` 的基础上扩展，和 `_check_map_type` 一样在开场镜头自己往上移动时读。
  - 地图类型照旧由 `MapTypeReader` 按第 2 层四个标签的纵向间距判断。
  - `MapTypeReader` 现在靠 seed 算出的每层属性判断标签是第几层。没有 seed 时，每读到一个属性标签（图标加文字，`data/type_icons` 已经有图标）都把它在画面上的坐标存下来，按坐标分层：
    同一高度的一排标签，横向（x 轴）的间距在每种地图类型里第 2 层和第 3 层不一样（比如 2x2 的图），按这一排的 x 间距认出它是第 2 层还是第 3 层。
    每种地图类型每层的 x 间距，从真机录的开场镜头截图里量出来，写进配置。
  - 读全每层每个节点的属性和首领的属性。
  - 得出地图类型、每层每个节点的属性、首领的属性，写进 `game.maps`，节点的 `encounter` 为空，记属性。
  - 开场镜头没扫到的（比如首领那一层）要先在真机上确认；确实扫不到，再退回上游的滚动读那一层，写进报告。
- 选路线：按属性算分。新函数放进 `upstream.py`（比如 `type_route_score(types_per_node, boss)`），做法：每个节点按「这个属性组合的租借宝可梦对首领的平均分」算，再照 `route_score` 的办法合起来。和上游 `type_vs_boss` 的差别写进函数说明。
- `_handle_fork` 照 `game.maps["route"]` 走，不用改；第一次选路之前要先读完路线图。
- 能读内存时照旧用 seed 和 `MapTypeReader`。

### 抓到后换不换（`catch.py`）

读数据和算换不换分开：读的地方可以有几处，算和判定只有一处。

- 读（只读、记进 `game`，不算分）：两个界面的读都调，函数里按机器配置决定读不读。
  - 「捕捉 / 不捕捉」界面：读打完的血量（`readers.read_hps_after_battle`）。能读内存时读；不能读内存时什么都不做。
  - 换不换界面：读刚抓到的那一只（名字加属性，认法同任务 12 的卡片）和四只的血量（`_swap_pokemon` 现在读的那段）。不能读内存时读；能读内存时不读画面，刚抓到的那只取 `game.maps` 里记的这一关。
- 算和判定：两种机器都在换不换界面做，一个函数，用 `game` 里记下的数据。现在 `_decide` 在「捕捉 / 不捕捉」界面定、抓之前就定好，要挪到换不换界面。
  - 有 seed：照旧按开局算好的做（`run_plan.decide_step`），血量不满或命数少了重算。
  - 没 seed：比较「不换」和「自己换成刚抓到的」两种队伍的 `Scorer.team_score`，高的那种。新函数放进 `upstream.py`（比如 `decide_catch_now(scorer, team, hps, lives, caught)`），不要 `Walker`。
  - 读不出刚抓到的是谁：自己血最少就换（照上游）。
- 这条原则也适用于这次改到的其他步骤（首发、路线、研究员）：读的函数按机器配置决定读不读、只记数据，算和判定一件事只有一个函数。

### 研究员（`path.py` 的 `_handle_scientist`）

- 不能读内存时：照上游，在这一局还没见过的租借宝可梦里取对首领打分排中间的那只当作给的，用 `team_score` 比换和不换。新函数放进 `upstream.py`（比如 `decide_scientist_now(...)`）。
- 换了以后自己是谁：等下一场战斗 `read_team` 读（任务 13）；这之前 `game.team[0]` 记成「不知道」，日志写明。

### 队友换没换

- 不另外读：下一场战斗开头 `read_team`（任务 13）认出来的队伍为准，覆盖 `game.team`。
- 路线画面左边的四个图标比战斗里的大，任务 13 的图标库用不上；要像上游那样换完就重认，得另采一套图标，这次不做，在 `README.md` 里记一句。

### 每一步怎么分破解和没破解

步骤里不写「破解了怎么做、没破解怎么做」的分支：`catch._decide`、`path._handle_scientist`、`join._select_starter`、选路线都调一个函数（放在 `run_plan.py` 或新文件，开工时定），由它看 `sw.has_memory` 和有没有 seed 决定按 seed 还是按画面算。

### 入口

- `lair/__init__.py` 的 `REQUIRES` 去掉 `memory`。
- 入口的检查（`device/check.py`）：没有内存时不检查前台游戏的 Title ID（本来就是这样的话不用改，开工时确认）。

## 写测试

1. 选首发：三只的分数和选中的那只；读不出一格时跳过；三只都读不出选第一只。
2. 选路线：给定每层属性和首领，选出的路线和手算的一样（至少三张地图类型各一条）；首领未知时按水君算。
3. 读路线图：用真机录的开场镜头移动的连续截图（在 lite 或 living 上录，每种地图类型至少一组），读出的地图类型、每层属性和首领的属性和画面上的一样。
4. 抓到后换不换：不换分高时不换、换分高时换；读不出刚抓到的是谁时按血量。
5. 研究员：给定见过的宝可梦和首领，当作给的是哪只、换不换。
6. 分破解和没破解的那个函数：`has_memory` 是 `True` 时调按 seed 的做法，是 `False` 时调按画面的做法。
7. `REQUIRES` 里没有 `memory`。

## 实现

不能改 `tests/`。

1. 照「约定」改 `upstream.py`、`run_plan.py`、`steps/join.py`、`steps/path.py`、`steps/catch.py`、`__init__.py`，新的读路线图放进 `screen_readers.py`。
2. `lair/README.md`：没破解时每一步怎么选；路线画面的图标没做。

## 测试

1. `make test` 全过。
2. `make typecheck` 0 报错。
3. `make lint` 没有新增。

## 要在真机上确认的

- 先在 living 上用「不读内存」的配置测（`switches.toml` 加一台 `[switch.living-screen]`：和 living 一样连 USB，`memory = "none"`）：`make start script=swsh/lair switch=living-screen` 打完一局，日志里首发、路线、每次换不换、研究员都写着「按画面算」和分数，战报正常。
- 再在 lite 上打一局（lite 要换剑盾的卡带，用户说可以时再测）。
- 停的条件：日志里出现这一局的战报之后，又出现下一局的「极矿石」那一行。
