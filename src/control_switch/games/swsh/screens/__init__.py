"""剑盾几个脚本共用的画面。区域是比例坐标，720p 和 1080p 通用。"""

from .dialog import Dialog, DialogBlack, DialogBlackAll, DialogBlackAllGone, DialogBlackNarrow
from .dialog_menu import DialogMenu, LargeDialogMenu
from .dialog_white import DialogWhite, DialogWhiteGone

__all__ = [
    "Dialog",
    "DialogBlack",
    "DialogBlackAll",
    "DialogBlackAllGone",
    "DialogBlackNarrow",
    "DialogMenu",
    "DialogWhite",
    "DialogWhiteGone",
    "LargeDialogMenu",
]
