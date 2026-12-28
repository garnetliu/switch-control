"""TargetCursorMoved：选对象的光标移到了别的卡片上。"""

from control_switch.clients import Screenshot

from .target_menu import TargetMenu


class TargetCursorMoved(TargetMenu):
    """还在选对象，光标不在第 last 张卡片上。"""

    description = "选对象的光标移动"
    interval = 1.0

    def __init__(self, last: int):
        super().__init__()
        self._last = last

    def _check(self, screenshot: Screenshot) -> bool:
        return super()._check(screenshot) and self._cursors(screenshot) != (self._last,)
