"""朱紫几个脚本共用的画面，一个文件一个画面类。区域是比例坐标，720p 和 1080p 通用。"""

from .dialog import Dialog, DialogGone, DialogNextPage, DialogPrompt
from .free_mode import (
    FreeMode,
    FreeModeChosen,
    FreeModeCondiments,
    FreeModeFillings,
    FreeModePicks,
    FreeModeSelected,
)
from .main_menu import (
    MainMenu,
    MainMenuBoxSelected,
    MainMenuPicnicSelected,
    MainMenuRightColumn,
)
from .map import Map, MapMaxZoom
from .overworld import Overworld
from .picnic import Picnic
from .picnic_table_menu import PicnicTableMenu
from .recipe_list import RecipeList
from .sandwich_bread_hint import SandwichBreadHint
from .sandwich_hand import SandwichHand
from .sandwich_pick_hint import SandwichPickHint
from .sandwich_result import SandwichResult

__all__ = [
    "Dialog",
    "DialogGone",
    "DialogNextPage",
    "DialogPrompt",
    "FreeMode",
    "FreeModeChosen",
    "FreeModeCondiments",
    "FreeModeFillings",
    "FreeModePicks",
    "FreeModeSelected",
    "MainMenu",
    "MainMenuBoxSelected",
    "MainMenuPicnicSelected",
    "MainMenuRightColumn",
    "Map",
    "MapMaxZoom",
    "Overworld",
    "Picnic",
    "PicnicTableMenu",
    "RecipeList",
    "SandwichBreadHint",
    "SandwichHand",
    "SandwichPickHint",
    "SandwichResult",
]
