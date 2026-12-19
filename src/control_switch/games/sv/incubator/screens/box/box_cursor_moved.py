"""BoxCursorMoved：盒子的光标出现在别的地方了。"""

from control_switch.clients import Screenshot

from ...types import Cursor
from .box_cursor import BoxCursor


class BoxCursorMoved(BoxCursor):
    """光标找得到，并且不在 last 上，只看一张图（连看几张会赶上补按，多走一格）。last 是 None 时找得到就算。"""

    description = "盒子的光标移动"
    SAME_FRAMES = 1

    def __init__(self, last: Cursor | None):
        super().__init__()
        self._last = last

    def _read(self, screenshot: Screenshot) -> Cursor | None:
        cursor = self._locate(screenshot)
        return None if cursor == self._last else cursor
