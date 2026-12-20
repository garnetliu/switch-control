"""BoxCursorAt：盒子的光标停在指定的位置。"""

from control_switch.clients import Screenshot

from ...types import Cursor
from .box import Box


class BoxCursorAt(Box):
    """盒子画面上光标在 target 上，只看一张图。"""

    stable_for = 0.0

    def __init__(self, target: Cursor):
        super().__init__()
        self._target = target
        self.description = f"盒子的光标在 {target}"

    def _check(self, screenshot: Screenshot) -> bool:
        return super()._check(screenshot) and self._cursor(screenshot) == self._target
