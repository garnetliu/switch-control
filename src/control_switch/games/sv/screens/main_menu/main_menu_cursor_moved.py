"""MainMenuCursorMoved：主菜单的光标出现在别的地方了。"""

from control_switch.clients import Screenshot

from ...types import MainMenuCursor
from .main_menu import MainMenu


class MainMenuCursorMoved(MainMenu):
    """主菜单，光标不在 last 上，只看一张图（连看几张会赶上补按，多走一格）。"""

    description = "主菜单的光标移动"
    stable_for = 0.0
    # 按一下十字键之后多看一会儿再补按：截图慢一拍时补按会多走一格
    interval = 0.6

    def __init__(self, last: MainMenuCursor):
        super().__init__()
        self._last = last

    def _check(self, screenshot: Screenshot) -> bool:
        return super()._check(screenshot) and self._cursor(screenshot) != self._last
