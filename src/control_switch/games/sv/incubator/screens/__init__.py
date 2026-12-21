"""孵蛋刷闪自己用的画面，一个文件一个画面类。区域是比例坐标，720p 和 1080p 通用。"""

from .bag import BagItemChanged, BagPocket, ItemGiven, ItemGivenGone
from .basket_quiet import BasketQuiet
from .box import (
    Box,
    BoxChanged,
    BoxCursorAt,
    BoxCursorMoved,
    BoxSelecting,
    BoxSelectingGone,
    BoxTabSelected,
)
from .egg_hatching import EggHatching
from .operation_menu import OperationMenu, OperationMenuRowSelected
from .panel import Panel, PanelAbility, PanelEgg, PanelNature
from .picnic_chat_hint_gone import PicnicChatHintGone
from .release import ReleaseMessage, ReleaseYesSelected

__all__ = [
    "BagItemChanged",
    "BagPocket",
    "BasketQuiet",
    "Box",
    "BoxChanged",
    "BoxCursorAt",
    "BoxCursorMoved",
    "BoxSelecting",
    "BoxSelectingGone",
    "BoxTabSelected",
    "EggHatching",
    "ItemGiven",
    "ItemGivenGone",
    "OperationMenu",
    "OperationMenuRowSelected",
    "Panel",
    "PanelAbility",
    "PanelEgg",
    "PanelNature",
    "PicnicChatHintGone",
    "ReleaseMessage",
    "ReleaseYesSelected",
]
