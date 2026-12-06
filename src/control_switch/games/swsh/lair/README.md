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

没破解时战斗数据（队伍、血量、自己的 PP、对手）看画面读（`screen_battle.py`），队友和同名不同样子的对手靠上游的精灵小图认（`data/pokemon_sprites/`，`sprite_icons.py`）；用 `swsh/lair-samples` 启动时战斗里还会存 `battle`、`moves`、`opponent_list` 样本。

极矿石只在锁定地图、重启游戏后交罚款的那段科学家对话里显示（对话框第一行是「N个极矿石作为罚款。」），右上角有橙色底的数量。没破解时 `join` 过对话时记下那一张再读；第一次跟科学家说话、不锁定的局里不显示，读不到写「没读到」（`game.dynite_ore` 不改），不报错；战报用这一局记下的值。球只知道这一局在选球界面看到过的（`catch` 记进 `game.balls`）。用 `swsh/lair-samples` 启动时，能读内存的机器在显示极矿石的那一刻存 `ore` 样本，没出现这样的画面就不存。
