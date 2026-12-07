# 极巨大冒险刷闪 `swsh/lair`

游戏停在科学家面前开始。配置在 `game_config.py`。步骤要游戏里的数据都调 `readers.py`，破解和没破解怎么拿由它决定。

| 步骤 | 文件 | 做什么 |
|---|---|---|
| initialize | `steps/initialize.py` | 脚本开始时清日志 |
| join | `steps/join.py` | 过掉科学家的对话、读极矿石和球，选神兽，在大厅菜单读 seed，把整局算好（首发、路线、每次抓到后换不换、每个研究员那里换不换，见 `run_plan.py`），选初始租借宝可梦，读路线图核对 |
| path | `steps/path.py` | 处理路线上的岔路口、背包客、研究员、树果，直到进入战斗 |
| battle | `steps/battle.py` | 选招式、决定要不要极巨化、记录天气场地和倒下次数 |
| catch | `steps/catch.py` | 抓宝可梦，普通关决定换不换 |
| select_pokemon | `steps/select_pokemon.py` | 查闪光，有闪光就带走，没有就不带走或重启保留路线；这一局选的是「不指定」时只打这一局，打完停止 |

没破解的机器在选宝可梦界面看画面认三只租借宝可梦（`screen_readers.py`）。采样本用 `make start script=swsh/lair-samples switch=living` 启动（`swsh/lair` 不采）：能读内存的机器在选宝可梦界面把截图和内存读到的三只存到 `runs/samples/swsh-lair/rentals/`，当看画面的标准答案。采样本的逻辑都在 `sample_collector.py` 的 `SampleCollector`，流程只调 `sw.samples` 这个接口，不带采样启动时它是什么都不做的 `NoSamples`（`samples.py`）。

没破解时战斗数据（队伍、血量、自己的 PP、对手）看画面读（`screen_battle.py`），队友和对手靠上游的精灵小图认（`data/pokemon_sprites/`，`sprite_icons.py`）：对手按 Y 打开宝可梦列表比对手卡片上的图标，顶部的名字只读出来写进日志；用 `swsh/lair-samples` 启动时战斗里还会存 `battle`、`moves`、`opponent_list` 样本。

极矿石只在锁定地图、重启游戏后交罚款的那段科学家对话里显示（对话框第一行是「N个极矿石作为罚款。」），右上角有橙色底的数量。没破解时 `join` 过对话时记下那一张再读；第一次跟科学家说话、不锁定的局里不显示，读不到写「没读到」（`game.dynite_ore` 不改），不报错；战报用这一局记下的值。球只知道这一局在选球界面看到过的（`catch` 记进 `game.balls`）。用 `swsh/lair-samples` 启动时，能读内存的机器在显示极矿石的那一刻存 `ore` 样本，没出现这样的画面就不存。

## 没破解的机器怎么选

`REQUIRES` 里没有 `memory`：能读内存的机器开局按 seed 算整局（`run_plan.plan_run`），没破解的机器没有 seed，每一步按画面上读到、记进 `game` 的数据现算。读数据和算分开：读的函数（`readers.py`）在每个可能读的地方都调，里面按机器配置决定读不读，只记进 `game`；算和判定一件事一个函数（`run_plan.py`），两种机器在同一个位置做，有没有 seed 在函数里面分。

| 要选的 | 读（只记进 game） | 算（`run_plan.py` → `upstream.py`） | 没破解怎么算 |
|---|---|---|---|
| 首发 | 选宝可梦界面三只（`readers.read_rentals`） | `plan_starter` | `Scorer.starter_score` 最高的，读不出的跳过，三只都读不出选第一只；选完 `game.team` 只有选中的那只 |
| 路线 | 开场镜头往上移动时读整张路线图（`screen_readers.RouteMapReader`） | `plan_route_by_screen` | 按每个节点的属性算（`best_type_path`，`type_route_score`）：有这个属性的租借宝可梦对首领的平均分，没读到的节点按全部租借的平均 |
| 抓到后换不换 | 「捕捉 / 不捕捉」界面读打完的血量（`record_hps_after_battle`，能读内存才读）；换不换界面读四只血量和刚抓到的那只（`record_swap_screen`，没破解才读） | `decide_catch`（换不换界面） | `decide_catch_now`：「不换」和「自己换成刚抓到的」比 `Scorer.team_score`；读不出刚抓到的是谁，自己血最少才换 |
| 研究员 | 战斗开头读队伍 | `decide_scientist` | 取这一局没见过的租借宝可梦里对首领打分排中间的当作给的（`guess_scientist_offer`），再像抓到后一样比；换了以后自己是谁不知道，`game.team[0]` 记成「不知道」，下一场战斗开头读左下角的名字认 |

- 选「不指定」：首领不知道是谁，算分当成水君（`run_plan.ASSUMED_BOSS`），`game.boss` 是空字符串，第 4 场战斗读到对手后记进 `game.boss`。
- 读路线图（`RouteMapReader`，在 `screen_readers.py`）：镜头往上扫时每一帧先看左上角有没有红心（没有的是选宝可梦界面，卡片上的属性标签会被当成路线图的标签，整帧不算）。第 2、3 层：一帧里四列都找到的一排叫整排，第 2 层的整排按最高和最低标签的纵向间距定地图类型（`classify_map_type`，和能读内存时的 `MapTypeReader` 一样），再在这种类型的第 2 层里比相邻标签的横向间距（`GameConfig.path_row_gaps`，用 7 份真机样本量的）；第 3 层的纵向间距和第 2 层不一样（2x3 的第 3 层是 0.131，和 2x2 的第 2 层 0.132 撞上），只按横向间距认。类型取第 2 层各帧票数最多的，每一层取各帧里出现次数最多的那一排属性，第 3 层只取和这个类型一致的。第 1 层在两个固定位置里按票数找，首领的属性在画面中间偏上的位置按票数找（镜头扫到最上面才出现），首领属性记进 `game.maps['boss_type']`，算分用的首领不看它。认不出的节点属性是空，算分按平均；没读到地图类型抛错。用 7 份真机样本核对过：地图类型、第 1/2/3 层每个节点、首领的属性全对。
- 战斗里读到的对手记进路线图这一关的 `encounter`，战报、研究员猜给的是哪只都用它。
- 极矿石没读到过时 `game.ore_known` 是 `False`，不当成 0 个：锁定地图的判断不看它（只有锁定、重启游戏后交罚款的那段对话才显示，不锁定就永远读不到）。
- 同名不同样子的自己（研究员换来的）分不出，取第一只并记警告。
- 路线画面左边四个队友图标比战斗里的大，任务 13 的图标库用不上，所以换完不在路线画面重认队伍，下一场战斗开头 `read_team` 认出来的为准；要像上游那样换完就重认，得另采一套图标，这次没做。

`swsh/lair-samples` 还会在开场镜头往上移动时存 `route_map` 样本：`runs/samples/swsh-lair/route_map/{时间}/` 下每一帧一张 `001.png`……，共用一个 `answer.json`（地图类型、每层每个节点的属性、首领的属性）。
