"""极巨大冒险的流程，一个文件一个类。每一步一个类，run() 返回下一步的名字。"""

from .battle import Battle
from .catch import Catch
from .initialize import Initialize
from .join import Join
from .path import Path
from .select_pokemon import SelectPokemon

__all__ = ["Battle", "Catch", "Initialize", "Join", "Path", "SelectPokemon"]
