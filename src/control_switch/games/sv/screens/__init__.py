"""朱紫几个脚本共用的画面，一个文件一个画面类。区域是比例坐标，720p 和 1080p 通用。"""

from .dialog import Dialog, DialogNextPage, DialogPrompt
from .main_menu import MainMenu
from .overworld import Overworld

__all__ = ["Dialog", "DialogNextPage", "DialogPrompt", "MainMenu", "Overworld"]
