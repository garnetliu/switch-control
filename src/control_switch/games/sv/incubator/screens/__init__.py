"""孵蛋刷闪自己用的画面，一个文件一个画面类。区域是比例坐标，720p 和 1080p 通用。"""

from .bag import BagItem, BagItemChanged, BagPocket, ItemGiven, ItemGivenGone
from .basket_quiet import BasketQuiet
from .box import (
    Box,
    BoxChanged,
    BoxCursor,
    BoxCursorAt,
    BoxCursorMoved,
    BoxEggs,
    BoxOccupied,
    BoxSelecting,
    BoxSelectingGone,
    BoxTabSelected,
)
from .egg_hatching import EggHatching
from .operation_menu import OperationMenuHasItem, OperationMenuRowSelected
from .panel import (
    PanelAbility,
    PanelJudgements,
    PanelJudgePage,
    PanelNature,
    PanelOccupied,
    PanelShiny,
    PanelSpecies,
    PanelStatsPage,
)
from .picnic_chat_hint_gone import PicnicChatHintGone
from .release import ReleaseMessage, ReleaseYesSelected

__all__ = [
    "BagItem",
    "BagItemChanged",
    "BagPocket",
    "BasketQuiet",
    "Box",
    "BoxChanged",
    "BoxCursor",
    "BoxCursorAt",
    "BoxCursorMoved",
    "BoxEggs",
    "BoxOccupied",
    "BoxSelecting",
    "BoxSelectingGone",
    "BoxTabSelected",
    "EggHatching",
    "ItemGiven",
    "ItemGivenGone",
    "OperationMenuHasItem",
    "OperationMenuRowSelected",
    "PanelAbility",
    "PanelJudgePage",
    "PanelJudgements",
    "PanelNature",
    "PanelOccupied",
    "PanelShiny",
    "PanelSpecies",
    "PanelStatsPage",
    "PicnicChatHintGone",
    "ReleaseMessage",
    "ReleaseYesSelected",
]
