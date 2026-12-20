"""BoxCursorMoved：盒子的光标出现在别的地方了。"""

from control_switch.clients import Screenshot

from ...types import Cursor
from .box import Box


class BoxCursorMoved(Box):
    """盒子画面上光标找得到，并且不在 last 上，只看一张图（连看几张会赶上补按，多走一格）。
    last 是 None 时找得到就算。"""

    description = "盒子的光标移动"
    stable_for = 0.0

    def __init__(self, last: Cursor | None):
        super().__init__()
        self._last = last

    def _check(self, screenshot: Screenshot) -> bool:
        if not super()._check(screenshot):
            return False
        cursor = self._cursor(screenshot)
        return cursor is not None and cursor != self._last
