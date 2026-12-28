# 宝可梦小图

`PokemonSprites.png`、`PokemonSprites.json`：来自 PokemonAutomation 的 Packages 仓库
（https://github.com/PokemonAutomation/Packages ，`Resources/PokemonSwSh/`），取自 2026-12-05，
该文件在仓库里最近一次改动是 commit `d53aa0f0d9b2ea7f3a2e5093c6844659fce6ed3e`（2025-10-05）。
大图是 2448x2016，有 1264 个 68x56 的小图（透明底）；json 的 `spriteLocations` 记着每个 slug 的 `top`、`left`。
整张图原样放着，用的时候按坐标切（`max_lair/clients/pokemon_data.py`），以后上游更新直接替换这两个文件。

版权：上游仓库没有 LICENSE 文件，图是 Nintendo / Game Freak 的游戏素材，只在这个项目里自己用，
不要拿去别处公开分发。

`slug_aliases.json`：我们的 name_id 和上游 slug 不一样的对照（其余的 name_id 就是 slug）：
除了名字写法不同的（比如 lycanroc-midday 在上游是 lycanroc），还有上游默认图和数据文件里不是同一种样子的：
gastrodon 在数据文件里是东海（上游的 gastrodon 是西海，东海是 gastrodon-east）。
unfezant、jellicent 上游分公母两张图，现在都用公的，还没在真机截图上核对过母的。
