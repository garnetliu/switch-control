"""BoxCursorMoved：盒子的光标出现在别的地方了。"""

from control_switch.clients import Screenshot

from ...types import Cursor
from .box import Box


class BoxCursorMoved(Box):
    """盒子画面（光标找得到才算），并且光标不在 last 上，只看一张图（连看几张会赶上补按，多走一格）。"""

    description = "盒子的光标移动"

    def __init__(self, last: Cursor):
        super().__init__()
        self._last = last

    def _check(self, screenshot: Screenshot) -> bool:
        return super()._check(screenshot) and self._cursor(screenshot) != self._last
