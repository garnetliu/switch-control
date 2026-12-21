"""Switch 系统画面：和游戏无关。区域是比例坐标，720p 和 1080p 通用。

一个文件一个画面类；同一个画面有几种状态时放一个文件夹，每种状态一个类。
"""

from .black_screen import BlackScreen
from .close_software_dialog import (
    CloseSoftwareDialog,
    CloseSoftwareDialogCloseSelected,
    CloseSoftwareDialogGone,
)
from .game_opening import GameOpening
from .home_menu import HomeMenu, HomeMenuGameRunning, HomeMenuGone
from .menu import Menu, MenuCursorMoved
from .screen import Screen
from .user_picker import UserPicker

__all__ = [
    "BlackScreen",
    "CloseSoftwareDialog",
    "CloseSoftwareDialogCloseSelected",
    "CloseSoftwareDialogGone",
    "GameOpening",
    "HomeMenu",
    "HomeMenuGameRunning",
    "HomeMenuGone",
    "Menu",
    "MenuCursorMoved",
    "Screen",
    "UserPicker",
]
