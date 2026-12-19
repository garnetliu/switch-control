"""BoxCursorAt：盒子的光标停在指定的位置。"""

from control_switch.clients import Screenshot

from ...types import Cursor
from .box_cursor import BoxCursor


class BoxCursorAt(BoxCursor):
    """光标在 target 上，只看一张图。"""

    SAME_FRAMES = 1

    def __init__(self, target: Cursor):
        super().__init__()
        self._target = target
        self.description = f"盒子的光标在 {target}"

    def _read(self, screenshot: Screenshot) -> Cursor | None:
        cursor = self._locate(screenshot)
        return cursor if cursor == self._target else None
