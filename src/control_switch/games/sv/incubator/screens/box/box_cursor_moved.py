"""BoxCursorMoved：盒子的光标出现在别的地方了。"""

from control_switch.clients import Screenshot

from ...types import Cursor
from .box import Box


class BoxCursorMoved(Box):
    """盒子画面（光标找得到才算），并且光标不在 last 上，只看一张图（连看几张会赶上补按，多走一格）。"""

    description = "盒子的光标移动"
    # 补按早了会多走一格：lite 上按键生效了，偶尔过 0.64 秒还认不出光标动了。
    # 间隔从松开按键开始算，约在按下后 0.94 秒补按
    interval = 0.8

    def __init__(self, last: Cursor):
        super().__init__()
        self._last = last

    def _check(self, screenshot: Screenshot) -> bool:
        return super()._check(screenshot) and self._cursor(screenshot) != self._last
