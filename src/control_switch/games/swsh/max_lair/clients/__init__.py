"""极巨大冒险用到的外部东西：所有机器共用的数据、读一份数据的基类、宝可梦的数据文件。"""

from .pokemon_data import PokemonData
from .reader import Reader
from .shared_data import SharedData
from .shared_value import SharedValue

__all__ = ["PokemonData", "Reader", "SharedData", "SharedValue"]
