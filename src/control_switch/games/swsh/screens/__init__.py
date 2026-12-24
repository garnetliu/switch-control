"""剑盾几个脚本共用的画面。区域是比例坐标，720p 和 1080p 通用。"""

from .dialog_black import DialogBlack, NarrowDialogBlack
from .dialog_black_all import DialogBlackAll
from .dialog_menu import DialogMenu, LargeDialogMenu
from .dialog_white import DialogWhite, DialogWhiteGone

__all__ = [
    "DialogBlack",
    "DialogBlackAll",
    "DialogMenu",
    "DialogWhite",
    "DialogWhiteGone",
    "LargeDialogMenu",
    "NarrowDialogBlack",
]
