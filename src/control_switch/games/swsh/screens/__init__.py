"""剑盾几个脚本共用的画面。区域是比例坐标，720p 和 1080p 通用。"""

from .dialog_black_all import DialogBlackAll
from .dialog_menu import DialogMenu
from .dialog_white import DialogWhite, DialogWhiteGone

__all__ = ["DialogBlackAll", "DialogMenu", "DialogWhite", "DialogWhiteGone"]
