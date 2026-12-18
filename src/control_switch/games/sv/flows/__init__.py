"""朱紫几个脚本共用的流程，一个文件一个类。"""

from .back_to_main_menu import BackToMainMenu
from .back_to_overworld import BackToOverworld
from .close_main_menu import CloseMainMenu
from .close_picnic import ClosePicnic
from .make_sandwich import MakeSandwich
from .open_main_menu import OpenMainMenu
from .open_map import OpenMap
from .open_picnic import OpenPicnic
from .save_game import SaveGame

__all__ = [
    "BackToMainMenu",
    "BackToOverworld",
    "CloseMainMenu",
    "ClosePicnic",
    "MakeSandwich",
    "OpenMainMenu",
    "OpenMap",
    "OpenPicnic",
    "SaveGame",
]
