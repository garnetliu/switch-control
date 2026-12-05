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

没破解的机器在选宝可梦界面看画面认三只租借宝可梦（`screen_readers.py`）。`GameConfig.collect_samples` 是采样本的开关：开着时，能读内存的机器在选宝可梦界面把截图和内存读到的三只存到 `runs/samples/swsh-lair/rentals/`，当看画面的标准答案（见 `samples.py`）。

没破解时战斗数据（队伍、血量、自己的 PP、对手）看画面读（`screen_battle.py`），队友和同名不同样子的对手靠上游的精灵小图认（`data/pokemon_sprites/`，`sprite_icons.py`）；`collect_samples` 开着时战斗里还会存 `battle`、`moves`、`opponent_list` 样本（`battle_samples.py`）。
