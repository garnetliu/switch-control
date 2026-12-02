"""朱紫几个脚本都会用到的操作：存档、开野餐、收野餐、开盒子、从主菜单进某一项、退回野外，一个操作一个文件（做三明治是一组操作，放在 sandwich/ 子目录里）。

每一步按完都看画面，认到了才走下一步，没反应就再按（照 PokemonAutomation 的 save_game_from_overworld、
picnic_from_overworld、leave_picnic）。每一步等完都截一张图记在内存里，出错时会写进日志目录。
"""

from .close_picnic import close_picnic
from .exit_to_overworld import exit_to_overworld
from .main_menu_move import main_menu_move
from .main_menu_open import main_menu_open
from .main_menu_to_row import main_menu_to_row
from .menu_to_option import menu_to_option
from .open_box import open_box
from .open_picnic import open_picnic
from .save_game import save_game

__all__ = [
    "close_picnic",
    "exit_to_overworld",
    "main_menu_move",
    "main_menu_open",
    "main_menu_to_row",
    "menu_to_option",
    "open_box",
    "open_picnic",
    "save_game",
]
