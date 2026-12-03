"""剑盾测试共用的 fixture：读一次 src/control_switch/games/swsh/data/ 的真实数据，每次取宝可梦都给一份复制。"""

from collections.abc import Callable
from dataclasses import replace
from typing import Any

import pytest

from control_switch.clients import PokemonRecord
from control_switch.games.swsh.lair.game_config import GameConfig
from control_switch.games.swsh.lair.game_data import GameData
from control_switch.games.swsh.pokemon import Pokemon


@pytest.fixture(scope="session")
def data() -> GameData:
    """用默认配置读 src/control_switch/games/swsh/data/ 的数据，整个测试过程只读一次，测试里不要改它。"""
    return GameData(GameConfig())


@pytest.fixture
def mon(data: GameData) -> Callable[[str], Pokemon]:
    """按 name_id 取一只宝可梦的复制，测试里可以随便改（极巨化、PP、血量）。"""

    def factory(name_id: str) -> Pokemon:
        return replace(data.pokemon_object(name_id))

    return factory


@pytest.fixture
def make_record() -> Callable[..., PokemonRecord]:
    """返回一个函数：造一条假的 PokemonRecord，没给的字段是默认值（校验和正确），给了的覆盖默认值。"""

    def factory(**fields: Any) -> PokemonRecord:
        values: dict[str, Any] = {
            "species": 1,
            "name": "",
            "form": 0,
            "shiny": False,
            "ec": 0,
            "level": 50,
            "gender": 0,
            "nature": "",
            "nature_id": 0,
            "ability_number": 1,
            "ability_name": "",
            "item": 0,
            "item_name": "",
            "ball": "",
            "moves": (0, 0, 0, 0),
            "pp": (0, 0, 0, 0),
            "hp": 0,
            "max_hp": 0,
            "ivs": (0,) * 6,
            "evs": (0,) * 6,
            "ribbons": "",
            "affixed_ribbon": "",
            "scale": None,
            "checksum_valid": True,
        }
        values.update(fields)
        return PokemonRecord(**values)

    return factory
